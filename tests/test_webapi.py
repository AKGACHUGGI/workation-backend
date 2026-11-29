"""웹 화면 계약 API (/api/...). 계약: workation-web src/features/*/types.ts"""

from django.db import connection

from search import engine
from tests.test_api import data, photos  # noqa: F401 (픽스처 재사용)


def test_tier_sigungu_contract(client, data):  # noqa: F811
    body = client.get("/api/tier?month=2025-10&scope=sigungu").json()
    assert body["month"] == "2025-10" and body["scope"] == "sigungu"
    item = next(i for i in body["items"] if i["id"] == "51820")
    assert item["scores"] == {"quiet": 80, "crowd": 90, "peer": 40, "overnight": 82, "vibe": 30}
    assert item["province"] == "강원특별자치도"
    assert item["inherited"] == [] and item["terrain"] == ["coast"]
    assert item["placeTags"] == ["beach"]  # 지형(coast)은 빼고 장소 태그만


def test_tier_dong_inherits_region_metrics(client, data):  # noqa: F811
    body = client.get("/api/tier?month=2025-10&scope=dong").json()
    ids = [i["id"] for i in body["items"]]
    assert "5182025300" in ids and len(ids) == 2  # 수동면(집계 제외)은 빠짐
    item = next(i for i in body["items"] if i["id"] == "5182025300")
    assert item["sigungu"] == {"id": "51820", "name": "고성군"}
    assert item["scores"]["crowd"] == 90 and item["scores"]["quiet"] == 95
    assert item["inherited"] == ["crowd", "overnight"]


def test_month_param_rejected(client, data):  # noqa: F811
    assert client.get("/api/tier?month=10&scope=sigungu").status_code == 400


def test_popular_contract(client, data):  # noqa: F811
    body = client.get("/api/regions/popular?month=annual").json()
    assert body["month"] == "annual" and len(body["items"]) == 2
    assert {"favoriteCount", "viewCount", "tags", "terrain", "placeTags", "scores"} <= set(
        body["items"][0]
    )
    by_id = {i["id"]: i for i in body["items"]}
    assert by_id["51820"]["terrain"] == ["coast"] and by_id["51820"]["placeTags"] == ["beach"]


def test_region_detail_contract(client, photos):  # noqa: F811
    body = client.get("/api/regions/51820?month=2025-10").json()
    assert body["stats"]["crowdIndex"] == 67 and body["stats"]["overnightCoef"] == 0.91
    assert body["bestMonths"] == [2, 3] and body["avoidMonths"] == [7, 8]
    assert len(body["months"]) == 12 and body["seasonType"] in {
        "summer_beach",
        "spring_autumn",
        "second_half_rise",
        "flat",
    }
    assert body["excludedDongs"] == [{"name": "수동면", "reason": "special_facility"}]
    assert body["photos"][0]["url"].startswith("https://r2.example/")
    assert [d["id"] for d in body["dongs"]] == ["5182025300"]


def test_dong_detail_contract(client, photos):  # noqa: F811
    body = client.get("/api/dongs/5182025300?month=2025-10").json()
    assert body["sigungu"] == {"id": "51820", "name": "고성군"}
    assert len(body["hourly"]["weekday"]) == 24
    assert body["peaks"]["weekday"]["peakHour"] == 17
    assert sum(body["activityMix"].values()) == 100
    assert body["stats"]["localLife"] == 80
    assert body["quieterTwins"] == []  # 테스트 DB 에는 dong_feature 가 없다
    assert body["kind"] == "living"
    assert len(body["stayHourly"]["weekday"]) == len(body["stayHourly"]["weekend"]) == 24


def test_dong_detail_stay_hourly(client, photos):  # noqa: F811
    """요일그룹 안 요일 평균 · 선택 월만 · 데이터 연도만. 연간은 달까지 평균."""
    rows = [
        (2025, 10, 0, "weekday", 100.0),
        (2025, 10, 1, "weekday", 201.0),
        (2025, 10, 5, "weekend", 50.0),
        (2025, 9, 0, "weekday", 1000.0),
        (2024, 10, 2, "weekday", 99999.0),  # 데이터 연도가 아님
    ]
    with connection.cursor() as cur:
        cur.executemany(
            "INSERT INTO population_hourly (dong_id, year, month, dow, hour, day_group,"
            " time_band, weekday_count, stay_avg)"
            " VALUES (101, %s, %s, %s, 9, %s, 'morning', 4, %s)",
            rows,
        )
    oct_ = client.get("/api/dongs/5182025300?month=2025-10").json()["stayHourly"]
    assert oct_["weekday"][9] == 150 and oct_["weekend"][9] == 50
    assert oct_["weekday"][8] == 0
    annual = client.get("/api/dongs/5182025300?month=annual").json()["stayHourly"]
    assert annual["weekday"][9] == 434  # (100 + 201 + 1000) / 3


def test_dong_detail_scores_match_tier(client, photos):  # noqa: F811
    """모바일 M-04: 동 상세 scores 는 /api/tier?scope=dong 의 같은 동 값과 같다."""
    body = client.get("/api/dongs/5182025300?month=2025-10").json()
    tier = client.get("/api/tier?month=2025-10&scope=dong").json()
    item = next(i for i in tier["items"] if i["id"] == "5182025300")
    assert body["scores"] == item["scores"]
    assert body["scores"]["quiet"] == 95 and body["scores"]["crowd"] == 90  # crowd 는 시군구 값
    assert body["dongCount"] == len(tier["items"]) == 2  # 수동면(집계 제외)은 빠짐
    assert "special" not in body


def test_notes_poll_view_and_auth(client, data):  # noqa: F811
    assert client.get("/api/regions/51820/notes?sort=helpful").json() == {"total": 0, "items": []}
    assert client.get("/api/dongs/5182025300/poll?month=2025-10").json()["total"] == 0
    assert client.post("/api/regions/51820/view").status_code == 204
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/me/favorites/ids").status_code == 401


def test_search_parse_maps_conditions(client, monkeypatch):
    cond = engine.Conditions(month=10, tags=["beach", "long_stay"], metrics=[("quiet", 1)])
    monkeypatch.setattr(engine, "understand", lambda q: cond)
    body = client.post(
        "/api/search/parse", {"text": "10월 바닷가 조용한 곳"}, content_type="application/json"
    ).json()
    assert body["month"] == "2025-10" and body["preset"] == "quiet"
    assert body["terrain"] == ["coast"] and body["stay"] == "month"
    assert [t["axis"] for t in body["tags"]] == ["month", "preset", "terrain", "stay"]


def test_search_parse_place_tags(client, monkeypatch):
    """장소 태그는 place 축으로. 섬·서핑은 해안 전체가 아니라 장소로 좁힌다"""
    cond = engine.Conditions(month=11, tags=["cafe", "library", "surf", "island"], metrics=[])
    monkeypatch.setattr(engine, "understand", lambda q: cond)
    body = client.post(
        "/api/search/parse", {"text": "11월에 카페가 많은 곳"}, content_type="application/json"
    ).json()
    assert body["month"] == "2025-11"
    assert body["place"] == ["island", "surf", "cafe", "library"]  # TAG_ORDER 순
    assert "terrain" not in body
    assert [t["label"] for t in body["tags"] if t["axis"] == "place"] == [
        "섬",
        "서핑",
        "카페 많음",
        "도서관",
    ]


def test_search_parse_drops_mountain_city(client, monkeypatch):
    """산간·도시 카테고리는 없앴다 (해당 시군구 0곳)"""
    cond = engine.Conditions(month=None, tags=["mountain", "city", "coast"], metrics=[])
    monkeypatch.setattr(engine, "understand", lambda q: cond)
    body = client.post(
        "/api/search/parse", {"text": "산과 도시"}, content_type="application/json"
    ).json()
    assert body["terrain"] == ["coast"] and "place" not in body
    assert [t["label"] for t in body["tags"]] == ["해안"]


def test_tier_dong_has_own_tags(client, data):  # noqa: F811
    """W-10: dongTags 는 소속 시군구가 아니라 그 동의 태그다."""
    from regions.models import Dong

    Dong.objects.filter(adm_code="5182025300").update(tags=[])
    items = client.get("/api/tier?month=2025-10&scope=dong").json()["items"]
    inland = next(i for i in items if i["id"] == "5182025300")
    assert inland["terrain"] == ["coast"]  # 시군구 값은 그대로
    assert inland["dongTags"] == []
    other = next(i for i in items if i["id"] != "5182025300")
    assert other["dongTags"] == ["coast", "cafe"]  # TAG_ORDER 순서
    # 저장 순서가 달라도 TAG_ORDER 순서로 주고, TAG_KO 에 없는 값은 뺀다
    Dong.objects.filter(adm_code=other["id"]).update(tags=["cafe", "coast", "mountain_hint"])
    items = client.get("/api/tier?month=2025-10&scope=dong").json()["items"]
    assert next(i for i in items if i["id"] == other["id"])["dongTags"] == ["coast", "cafe"]
    sigungu = client.get("/api/tier?month=2025-10&scope=sigungu").json()["items"]
    assert all("dongTags" not in i for i in sigungu)


def test_search_parse_traits(client, monkeypatch):
    """W-10: 성격을 preset 과 따로 준다. preset 은 기존 규칙 그대로다."""

    def parse(metrics):
        cond = engine.Conditions(month=None, tags=[], metrics=metrics)
        monkeypatch.setattr(engine, "understand", lambda q: cond)
        return client.post(
            "/api/search/parse", {"text": "아무 문장"}, content_type="application/json"
        ).json()

    both = parse([("quiet", 1), ("peer", 1)])
    assert both["traits"] == {"quiet": True, "lively": False, "peer": True}
    assert both["preset"] == "lively"  # 기존 규칙: peer 가 있으면 lively
    peer_only = parse([("peer", 1)])  # "또래 많은 곳": 성격은 또래만, preset 은 기존대로 lively
    assert peer_only["traits"] == {"quiet": False, "lively": False, "peer": True}
    assert peer_only["preset"] == "lively"
    mixed = parse([("quiet", 1), ("evening", 1)])  # 조용함과 활기가 함께 올 수 있다
    assert mixed["traits"] == {"quiet": True, "lively": True, "peer": False}
    assert parse([("evening", 1)])["traits"] == {"quiet": False, "lively": True, "peer": False}
    assert parse([("quiet", -1)])["traits"] == {"quiet": False, "lively": True, "peer": False}
    assert parse([("ease", 1)])["traits"] == {"quiet": False, "lively": False, "peer": False}
    assert parse([])["traits"] == {"quiet": False, "lively": False, "peer": False}
