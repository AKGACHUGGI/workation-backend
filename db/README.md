# DB 스키마 (ERD v0.3)

2026-11-06 작성 · 2026-11-07 Supabase 적용 · 2026-11-07 지표 개편 반영 · 2026-11-07 경계·지표 적재 · 팀 아카츠키 · 데이터 담당

이 폴더가 DB 스키마의 **기준**이다. 백엔드(Django) 모델과 쿼리는 `schema.sql` 을 보고 작성한다.
v0.2(2026-10-28, 명세 v0.1 + v0.2 변경안 통합 18테이블)를 **실제 LG U+ 전처리 결과에 맞게** 고친 버전. 20테이블.

| 파일 | 용도 |
| --- | --- |
| `schema.sql` | Supabase(PostgreSQL) 에 실행한 DDL. 컬럼 설명은 `COMMENT ON`, 전 테이블 RLS |
| `02_postgis.sql` | 읍면동 경계 폴리곤 컬럼 `dong.geom` + GIST 인덱스 (PostGIS 확장). 2026-11-07 적용 |
| `03_metrics.sql` | 지표 산출. `metric_def` 시드 14행(핵심 5 + 보조 3 + 또래 구간 6) + `metric` + `dong_hourly` 를 DB 안에서 계산. 재실행 안전 |
| `04_dong_feature.sql` | 동네 특징 벡터 `dong_feature` 계산 (pgvector). 지표 점수 4개 + 24시간 곡선 48칸. 재실행 안전 |
| `05_dong_doc.sql` | 동네 소개문 `dong_doc.body` 생성 (연간 지표 등급 · 태그 · 붐비는 시간 · 한산한 달). 바뀐 문장만 임베딩을 비운다. 재실행 안전 |
| `seed/tag_vocab.csv` | 자연어 표현 사전 원본 (표현 → 태그·지표). 팀이 표현을 더하면 `build_embeddings.py vocab` 다시 실행 |
| `seed/ask_vocab.csv` | 동네에 물어보기 의도 사전 원본 (표현 → 의도 14개, 답할 수 있는 의도마다 대표 질문 1개). 표현을 더하면 `build_embeddings.py ask` 다시 실행 |
| `tools/build_embeddings.py` | CLOVA Studio 임베딩 v2(1024차원)로 `tag_vocab` · `dong_doc` · `ask_vocab` 의 embedding 채우는 SQL 생성. `CLOVA_API_KEY` 필요 |
| `tools/build_coast_sql.py` | OSM 해안선 → `dong.coast_dist_km` 와 `coast` 태그(1 km 이내), `region.tags` 의 coast 갱신 SQL 생성 |
| `tools/build_poi_tags_sql.py` | 관광공사 TourAPI 장소 → 장소 태그(beach · island · surf · cafe · food · library · long_stay · park · market · resort) 갱신 SQL 생성. `TOURAPI_KEY` 필요 |
| `tools/build_tags_sql.py` | 태그 입력 시트(xlsx) → `city` · `mountain` 태그 갱신 SQL 생성. 시군구 태그는 행정동 태그의 합집합 |
| `tools/build_boundary_sql.py` | 행정동 경계(vuski/admdongkor ver20251231) → `dong.geom`·`adm_code`·`area_km2`, `region.sigungu_code` 갱신 SQL 생성 |
| `erd-mysql-erdcloud.sql` | ERDCloud **가져오기 → SQL** 에 붙여넣는 MySQL 방언 (타입만 변환). 다이어그램 갱신용 |
| `migrations/YYYYMMDD_설명.sql` | 적용된 DB 에 순서대로 실행하는 변경 파일. 아래 "적용 이력" 참고 |

- ERDCloud 다이어그램: https://www.erdcloud.com/d/SWyGuqFiKzbiNGqX4
- 적재 스크립트: workation-data `src/load_db.py` (parquet 4개 → DB)
- 전처리 컬럼 정의: workation-data `docs/schema.md`

## 현재 상태 (2026-11-07)

- Supabase 프로젝트 `workation` (리전 ap-northeast-1 도쿄, PostgreSQL 17) 에 `schema.sql` 실행 완료.
- `load_db.py` 로 region 12 · dong 204 · population_hourly · population_demographic · dong_month_summary · dong_year_summary 적재 완료 (약 69 MB).
- `anon` / `authenticated` 롤의 테이블 권한은 전부 REVOKE 했고 기본 권한도 회수했다. 백엔드는 DB 커넥션(또는 service role) 으로만 접근한다.
- 접속 문자열은 커밋하지 않는다. 설정 방법은 이슈 #2 참고.
- PostGIS 3.3.7 (`extensions` 스키마). `dong.geom`·`adm_code`·`area_km2` 203/204 적재. 고성군 수동면은 경계 자료가 없어 비어 있다(이미 집계 제외). `region.sigungu_code` 12/12.
- `03_metrics.sql` 로 `metric_def` 14 · `metric` 28,130 (또래 구간 `peer_*` 16,770 포함) · `dong_hourly` 127,296 행 적재 (2026-11-23 재실행). pandas 로 따로 계산한 값과 원값·점수·곡선 모두 일치 확인(2026-11-07). 재실행 전후 기존 지표 11,360행과 `dong_hourly` 는 그대로다.

### 적용 이력

| 파일 | 내용 | Supabase 적용 |
| --- | --- | --- |
| `schema.sql` (v0.3 초판) | 20테이블 생성 + RLS | 2026-11-07 |
| `migrations/20261107_metric-v0.3.sql` | 지표 개편: `dong.is_excluded` 추가·수동면 표시, metric_def/metric/dong_hourly 주석 교체 | 2026-11-07 |
| `02_postgis.sql` + `tools/build_boundary_sql.py` 출력 | PostGIS 확장, `dong.geom` 컬럼, 경계·행정동 코드·면적·시군구 코드 적재 | 2026-11-07 |
| `03_metrics.sql` | `metric_def` 시드, `metric`, `dong_hourly` 산출 | 2026-11-07 |
| `migrations/20261107_metric-formulas-django.sql` | 주석만: 저녁 활기·숙박 성향 식 확정, Django·Cloudflare 표기 | 2026-11-07 |
| `migrations/20261107_dong-tags-coast.sql` + `build_coast_sql.py apply … 1` · `build_poi_tags_sql.py apply` 출력 | `dong.tags`, `dong.coast_dist_km` 추가, 해안 거리와 자동 태그 적재 | 2026-11-07 |
| `photo` 1,148행 (관광공사 포토코리아 814장, Cloudflare R2) | 시군구 814 + 행정동 334행, `source = tourapi`, `status = approved`. 분류 · 변환 · 업로드 스크립트는 데이터 담당 로컬(수집 스크립트와 같은 이유로 저장소에 올리지 않음) | 2026-11-08 |
| `migrations/20261107_text-embedding.sql` + `05_dong_doc.sql` + `build_embeddings.py` 출력 | `tag_vocab` · `dong_doc` 추가, 표현 165개 · 소개문 203개 임베딩 | 2026-11-07 |
| `migrations/20261107_pgvector-dong-feature.sql` + `04_dong_feature.sql` | pgvector 확장, `dong_feature` 테이블 추가와 특징 벡터 2,639행 적재 | 2026-11-07 |
| `migrations/20261113_explore-v6.sql` | 탐색 v6 파생 표 4개 (`dong_type_score` · `dong_hour_stat` · `dong_similar` · `dong_brief`) + RLS | 2026-11-13 |
| `05_dong_doc.sql` 한산한 달 원값 기준 (2026-11-13) | `calm_m` · `busy_m` 을 ease 점수 → 원값 순으로. 문장이 바뀐 동만 임베딩을 다시 만든다 | 미적용 |
| `migrations/20261113_explore-ask.sql` + `build_embeddings.py ask` 출력 | 동네에 물어보기 의도 사전 `ask_vocab`(표현 81개 임베딩) · 답 `dong_answer` + RLS | 2026-11-13 |
| `migrations/20261114_explore-type-3.sql` | 워케이션 유형 3개: `dong_type_score` 장기체류형 행 삭제, CHECK 3유형 · 순위 1~3 | (적용 전) |
| `migrations/20261115_user-event.sql` | 개인화 랭킹 행동 기록 `user_event` | 미적용 |
| `migrations/20261117_drop-dong-answer.sql` | 동네에 물어보기 답 `dong_answer` 삭제 (답은 Redis 7일만) | 2026-11-17 |
| `migrations/20261117_app-user-auth.sql` | 로그인: `app_user.email_masked` · `agreed_at` 추가 | 2026-11-17 |
| `migrations/20261120_photo-upload-poll.sql` | 사용자 사진: `user_photo` 새 표(노트 첨부 · 이달의 사진) + RLS, `report.target_type` 에 `upload`. `photo` 는 그대로. 체감 투표: `metric_vote` 삭제 → `poll_vote`(질문 하나에 한 표) + RLS | 2026-11-20 적용 |
| `migrations/20261123_peer-personalization.sql` | 또래 밀도 개인화: `app_user.age_group`(10s~90s CHECK), provider CHECK 에 `dummy` | 2026-11-23 적용 |
| `migrations/20261129_gov-member.sql` | 지자체 소속: `app_user.is_gov`(기본 FALSE). 웹이 리포트 메뉴를 보여 줄지 정하는 값 | 2026-11-29 적용 |
| `03_metrics.sql` 재실행 (또래 구간 6개) | `metric_def` 14행, `peer_under20`~`peer_60plus` 행 추가. 점검 (가)(나)(다) 0, 기존 지표·`dong_hourly` 전후 불변 | 2026-11-23 적용 |

## 지표 (명세 v0.3 변경안 3장)

`metric_def.metric_key` 에 들어갈 키. 시드와 값은 `03_metrics.sql` 이 넣는다.
원 명세 v0.1 의 `crowd` · `long_stay` · `night` · `hourly_curve` 키는 폐기.

| 키 | 지표 | 원값 (`metric.raw_value`) | 재료 (`dong_month_summary`) | scope | 점수 |
| --- | --- | --- | --- | --- | --- |
| `ease` | 시기 여유 | 월 혼잡 지수 = 해당 월 방문 ÷ 연중 최대 월 방문 × 100 | `vist_total`, `dong_year_summary.vist_max` | region | 역백분위 (혼잡 낮을수록 높음) |
| `quiet` | 동네 조용함 | 낮 유입 지수 = 평일 낮 체류 ÷ 평일 심야 체류 | `stay_weekday_day`, `stay_weekday_night` | dong + region 집계 | 역백분위 |
| `peer` | 또래 밀도 | 20~40대 방문 비율 (미상 제외) | `vist_2040_share` | dong + region 집계 | 백분위 |
| `peer_<구간>` (`peer_under20`·`peer_20s`·`peer_30s`·`peer_40s`·`peer_50s`·`peer_60plus`) | 또래 밀도 연령 구간 (개인화용) | 구간 방문 ÷ 성별·연령 확인 방문 | `vist_age_under20`~`vist_age_60plus`, `vist_known` | dong + region 집계 | 백분위 |
| `overnight` | 숙박 성향 | 숙박 계수 β = 방문객 1명 증가당 심야 체류 증가분. 시군구별 동 고정효과 회귀 `심야 체류 = α(동) + β·방문 + γ·거주` (심야 체류는 주중 5 : 주말 2 가중) | `stay_weekday_night`, `stay_weekend_night`, `vist_total`, `resd_total` | region, 연간(month 0)만 | 백분위 |
| `evening` | 저녁 활기 | 평일 저녁 보행 ÷ 평일 저녁 체류 | `walk_weekday_evening`, `stay_weekday_evening` | dong + region 집계 | 백분위 |
| `weekend_gap` | 주중·주말 차이 (보조) | 주말 낮 체류 ÷ 주중 낮 체류. 0.9~1.1 균형형 | `stay_weekend_day`, `stay_weekday_day` | region | 라벨만 |
| `peak_share` | 성수기 집중도 (보조) | 상위 3개월 방문 ÷ 연간 방문 (%) | 월별 `vist_total` | region | 비교 문장 |
| `local_life` | 생활권 지수 (보조) | (거주 + 직장) ÷ (거주 + 직장 + 방문). ≥ 70% 생활권 | `resd_total`, `wrk_total`, `vist_total` | dong | 태그만 |

- **종합 `value`** (워케이션 밸류) 는 프리셋 `quiet` / `lively` / `custom` 의 가중 평균이라 `metric` 에 저장하지 않고 백엔드(Django)가 요청 시 계산한다 (2026-11-06 결정, 2026-11-07 FastAPI → Django).
- 백분위·등급은 같은 scope(시군구 12 / 행정동 203), 같은 달 안에서. S 상위 25% / A / B / C 하위 25%.
- 동네 성격 그룹의 시군구 값은 소속 행정동의 **분자 합 ÷ 분모 합**(인구 가중). 명세 9장 열린 질문에 대한 데이터 담당 초안.
- **식 확정 (2026-11-07)**: 저녁 활기는 같은 시간대끼리 나눠야 "저녁에 있는 사람 중 밖을 걷는 비율"이 되고, 낮 체류로 나누면 동네 조용함과 엮인다(스피어만 −0.54 → −0.37). 숙박 성향은 거주를 통제하지 않으면 학생 이동 같은 거주 변동이 섞인다(전주시 2.07 → 0.62). 거주 계수 γ 가 대부분 1 근처(0.80~1.10)라 모델이 정상 동작한다. 근거는 `03_metrics.sql` 주석.
- `dong.is_excluded = true` 인 행정동(수동면)은 백분위 모집단·등급·지도에서 빼고 화면에 "집계 제외" 로 표기한다. 재적재해도 플래그는 유지된다 (`load_db.py` 는 `dong_id` 만 upsert).
- `dong_hourly.index_100` (24시간 붐빔 곡선) 의 원천은 **보행인구** `population_hourly.walk_avg` 다.
- 속성 태그(`dong.tags`, `region.tags`), 2026-11-07 미리보기 기준 행정동 수:
  - 자동(해안선): `coast` 해안선 1 km 이내 97
  - 자동(관광공사 장소, 좌표가 동 경계 안): `park` 54 · `beach` 50 · `market` 49 · `long_stay` 45(콘도·레지던스·게스트하우스) · `food` 44(음식점 10곳 이상) · `cafe` 42(카페 3곳 이상) · `library` 21 · `resort` 20 · `island` 19 · `surf` 3. cafe · food 기준은 장소가 있는 동 가운데 상위 약 20%
  - 팀 입력(태그 시트): `city` · `mountain`. `city` 제안값은 "동이면서 인구밀도 1,000명/km² 이상"(81곳, 읍·면은 밀도 최대 724명이라 걸리지 않음), `mountain` 제안값은 산·오름·숲·계곡·폭포·자연휴양림 명소가 있는 동(60곳).
  - 시군구 태그는 행정동 태그의 합집합. 관광공사 데이터는 관광 정보로 등록된 장소만 있어 동네 도서관·카페 전부를 세지는 않는다. 스키장은 대상 12개 시군구에 없다.
- 동네 특징 벡터 `dong_feature` (pgvector, 2026-11-07): 행정동 × 월(0 = 연간)마다 `metric_vec`(동네 조용함 · 또래 밀도 · 저녁 활기 점수 ÷ 100, 생활권 지수 원값) 과 `curve_vec`(24시간 곡선 주중 + 주말 48칸 ÷ 100). 2,639행이라 인덱스 없이 전체 비교한다. 비슷한 동네 찾기 예:
  ```sql
  SET search_path = public, extensions;
  SELECT d.dong_name, round((f.metric_vec <-> me.metric_vec)::numeric, 3) AS dist
    FROM dong_feature f JOIN dong d USING (dong_id),
         (SELECT metric_vec FROM dong_feature WHERE dong_id = :id AND month = :m) me
   WHERE f.month = :m AND f.dong_id <> :id
   ORDER BY f.metric_vec <-> me.metric_vec LIMIT 5;   -- 하루 리듬까지 보려면 curve_vec <=> (코사인 거리) 를 더한다
  ```
- 자연어 검색 임베딩 (2026-11-07, CLOVA Studio 임베딩 v2, 1024차원): 질문을 LLM 이 조각("파도 소리 들리는", "조용한")으로 나누고, 조각마다 `tag_vocab` 에서 가장 가까운 표현의 조건을 고른다. 문장 통째로 비교하면 조건 하나만 잡혀서 조각 단위로 한다.
  - 평가 (사전에 없는 표현 25개): 1위 정답 24/25. 틀린 1개는 "해변에서 노을" → coast (기대 beach, 차이 0.01). 정답의 1위 유사도 최소 0.73, 무관한 문장("오늘 날씨 어때" 등)의 최고 0.62 → **0.68 미만이면 조건으로 쓰지 않는다**.
  - `dong_doc` 은 조건으로 못 잡은 모호한 질문의 보조 검색과 답변 근거용이다. 유사도가 0.5~0.6 으로 촘촘해 순위 결정에는 쓰지 않는다.
  - 질문 조각 매칭 예:
    ```sql
    SET search_path = public, extensions;
    SELECT target_kind, target_key, direction, phrase, 1 - (embedding <=> :q) AS sim
      FROM tag_vocab ORDER BY embedding <=> :q LIMIT 3;   -- :q = 조각의 임베딩 (같은 모델)
    ```
  - CLOVA Studio 기본 한도는 분당 60회다. 서비스에서는 질문 조각 임베딩을 Redis 에 캐시한다.
- 사진 (`photo`, 2026-11-08): 관광공사 포토코리아 갤러리 사진 814장을 가로 1600px WebP 로 줄여 Cloudflare R2(`photos/<갤러리 id>.webp`)에 올렸다. 전부 **공공누리 1유형**이라 화면에 `credit`(예: "한국관광공사 포토코리아 / 작가")을 꼭 함께 보여 준다.
  - 시군구는 모든 사진, 행정동은 촬영지 문구로 특정된 334장(65개 동). 촬영지가 "제주도" 뿐인 181장(대부분 음식)과 원본 링크가 깨진 34장은 뺐다.
  - API 는 같은 달 → 앞뒤 한 달 → 월 모름 → 그 밖 순으로 고르고 같은 순위 안에서는 랜덤 (`regions/photos.py`).
- 사용자 사진 (`user_photo`, 2026-11-20): `photo` 와 따로 둔다 (갤러리 · 대표 사진은 `photo` 만). 파일은 같은 버킷 `uploads/{tip|photo}/`. 노트 첨부 사진은 `tip_id` 가 있고, 없으면 이달의 사진이다. 올리면 바로 `approved`, 신고(`report.target_type = 'upload'`)가 쌓이면 `pending` 으로 가리고 파일을 `uploads/quarantine/` 으로 옮긴다. 검수는 `manage.py photos` ([개발 가이드](../docs/개발-가이드.md)).
- 보류: `app_user.provider` 의 `apple` 제거와 알림 설정 컬럼 3개는 모바일 Apple 로그인 결정(workation-mobile #2) 뒤에.

## v0.2 → v0.3 변경

| 항목 | v0.2 | v0.3 | 이유 |
| --- | --- | --- | --- |
| region / dong 키 | 행정표준 코드 `VARCHAR(10)` | 정수 대리키 `SMALLINT`. `region_id` 1~12, `dong_id` = region_id×100 + 시군구 내 가나다 순번 (101, 102 … 1226) | U+ 데이터에 코드가 없고 이름만 있음. 공식 코드는 `region.sigungu_code`, `dong.adm_code` 에 나중에 채움 |
| region 수 | 13 (전주 완산구·덕진구) | 12 (전주시 1개) | 데이터에 구 구분 없음 |
| dong 유일성 | `dong_id` 만 | `UNIQUE (region_id, dong_name)` | 송정동(강릉·동해), 중앙동(4곳), 서면(양양·순천) 처럼 이름이 겹침 |
| `raw_flow` | 원본 그대로 | **`population_hourly`** — 원본 합(`*_sum`) + 요일 횟수로 나눈 평균(`*_avg`) + `day_group`/`time_band` | 전처리 결과와 1:1. API 가 바로 평균 인구(명) 을 씀 |
| `raw_service` | 원본 그대로, `sex CHAR(1)` | **`population_demographic`** — 원본 누적(`*_sum`) + 일평균(`*_avg`), `sex` male/female/**unknown**, `age_group` under20…60plus/**unknown**, `is_unknown` | 미상 행을 버리지 않고 보관하기로 한 결정 반영 |
| (없음) | | **`dong_month_summary`** 읍면동×월 48지표, **`dong_year_summary`** 읍면동 연간 요약 | 추천 점수 재료. FastAPI 가 이걸 읽어 `metric` 을 계산 |
| 월 표현 | `DATE` (월 첫날) | `year SMALLINT` + `month SMALLINT` | parquet 컬럼과 동일, 조인·필터 단순 |
| 값 타입 | `NUMERIC` | `DOUBLE PRECISION` | 평균값이라 소수. 정밀도 불필요 |
| RLS | 없음 | 20테이블 전부 ENABLE, 정책 없음 | 프론트가 Supabase 직접 호출 안 함. anon 키로는 아무것도 못 읽게 |
| 사용자 FK | 기본 | `ON DELETE CASCADE` (즐겨찾기·팁·반응·답글·신고·투표), `SET NULL` (사진·공유카드·검색로그) | 탈퇴 처리 |
| 열거값 | 주석만 | `CHECK` 제약 | 오타 방지 |
| `dong.geom` | 본 DDL 안 | `02_postgis.sql` 로 분리 | Supabase 는 확장을 `extensions` 스키마에 두고, 경계 데이터는 아직 없음 |
| `dong.is_excluded`, `excluded_reason` (2026-11-07) | (없음) | 집계 제외 플래그 + 사유. 수동면 true | 명세 v0.3: 특수시설 패턴 행정동 제외, 203곳 백분위 |
| `metric_def` 키 (2026-11-07) | crowd, quiet, peer, long_stay, night + 보조 4 | ease, quiet, peer, overnight, evening + 보조 3 (주석만, 시드 없음) | 명세 v0.3 지표 개편 |

바뀌지 않은 것: metric_def / metric / dong_hourly / region_link / app_user / favorite / photo / tip / tip_reaction / tip_reply / report / metric_vote / share_card / nl_search_log 의 구조 (키 타입만 정수로). `metric_vote` 는 2026-11-20 `poll_vote` 로 바뀌었다. 2026-11-07 지표 개편도 컬럼 추가는 `dong` 2개뿐이고 나머지는 주석이다.

## 적재 흐름

```
LG U+ CSV 2종 ──preprocess.py──▶ parquet 4개 ──load_db.py──▶ region, dong,
   (workation-data)                                            population_hourly, population_demographic,
                                                               dong_month_summary, dong_year_summary
                                                                       │
                                                        03_metrics.sql ──▶ metric_def, metric, dong_hourly
                                                                       │
                                     ② manage.py build_explore ──▶ dong_type_score, dong_hour_stat, dong_similar
                                     ③ manage.py sync_graph    ──▶ Neo4j 탐색 그래프 (읽기 전용 복사본)
                                     ④ manage.py build_briefs  ──▶ dong_brief (HyperCLOVA, 코드 검증)
```

- `load_db.py` 는 region/dong 을 이름 기준 upsert, 데이터 4테이블은 한 트랜잭션에서 TRUNCATE + COPY. 다시 돌려도 id 가 안 바뀐다.
- 로컬 PostgreSQL 16 검증 (2026-11-06): DDL 적용 OK, 적재 2.4초, 재실행 OK, 요약 ↔ 시간대 원본 재계산 오차 1e-11, 총 용량 약 70 MB (population_hourly 63 MB).
- 월 지표 적재(03_metrics.sql) 뒤 ②~④ 를 차례로 실행한다 (탐색 v6, `docs/superpowers/specs/2026-11-13-explore-graph-v6-design.md` §5). ②는 세 표를 한 트랜잭션에서 다시 만들고, ③은 `NEO4J_URI` 가 필요하며 개수가 Postgres 와 다르면 종료 코드 1, ④는 `CLOVA_API_KEY` 가 없으면 규칙 문장만 만든다.

## 다이어그램

`scope + unit_id` 는 region/dong 을 가리키는 논리 참조라 물리 FK 를 걸지 않는다 (점선).

```mermaid
erDiagram
  region ||--o{ dong : "소속"
  region ||--o{ region_link : ""
  dong ||--o{ population_hourly : "D1"
  dong ||--o{ population_demographic : "D2"
  dong ||--o{ dong_month_summary : ""
  dong ||--o{ dong_year_summary : ""
  dong ||--o{ dong_hourly : ""
  dong ||--o{ dong_feature : ""
  dong ||--o| dong_doc : ""
  metric_def ||--o{ metric : ""
  region ||..o{ metric : "unit_id"
  dong ||..o{ metric : "unit_id"
  app_user ||--o{ favorite : ""
  app_user |o--o{ photo : "업로더"
  app_user ||--o{ tip : ""
  app_user ||--o{ tip_reaction : ""
  app_user ||--o{ tip_reply : ""
  app_user ||--o{ report : ""
  app_user ||--o{ user_photo : ""
  app_user ||--o{ poll_vote : ""
  app_user |o--o{ share_card : ""
  app_user |o--o{ nl_search_log : ""
  region ||--o{ tip : ""
  dong |o--o{ tip : "선택"
  region ||--o{ share_card : ""
  tip ||--o{ tip_reaction : ""
  tip ||--o{ tip_reply : ""
  tip |o--o{ user_photo : "노트 첨부"
  region ||..o{ favorite : "unit_id"
  dong ||..o{ favorite : "unit_id"
  region ||..o{ photo : "unit_id"
  dong ||..o{ photo : "unit_id"
  region ||..o{ user_photo : "unit_id"
  dong ||..o{ user_photo : "unit_id"
  region ||..o{ poll_vote : "unit_id"
  dong ||..o{ poll_vote : "unit_id"
  tip ||..o{ report : "target"
  tip_reply ||..o{ report : "target"
  photo ||..o{ report : "target"
  user_photo ||..o{ report : "target"

  region {
    smallint region_id PK "1~12"
    varchar(20) sido_name "시도명"
    varchar(20) sigungu_name "시군구명 UNIQUE with sido"
    varchar(5) sigungu_code "행정표준 코드 (추후)"
    numeric area_km2
    text[] tags "coast mountain city"
  }
  dong {
    smallint dong_id PK "region_id*100+순번"
    smallint region_id FK
    varchar(30) dong_name "UNIQUE with region"
    varchar(10) adm_code "행정기관코드 10자리"
    numeric area_km2 "경계로 계산"
    geometry geom "경계 MultiPolygon WGS84"
    boolean is_excluded "집계 제외 (수동면)"
    varchar(100) excluded_reason
  }
  population_hourly {
    smallint dong_id PK,FK
    smallint year PK
    smallint month PK "1~12"
    smallint dow PK "0=월..6=일"
    smallint hour PK "0~23"
    varchar(7) day_group "weekday weekend"
    varchar(7) time_band "night morning day evening"
    smallint weekday_count "4 or 5"
    double stay_sum "원본 합"
    double walk_sum
    double driv_sum
    double stay_avg "÷weekday_count 평균(명)"
    double walk_avg
    double driv_avg
  }
  population_demographic {
    smallint dong_id PK,FK
    smallint year PK
    smallint month PK
    varchar(7) sex PK "male female unknown"
    varchar(7) age_group PK "under20..60plus unknown"
    boolean is_unknown
    smallint days_in_month
    double resd_sum "원본 월 누적"
    double wrk_sum
    double vist_sum
    double resd_avg "÷(일수×24) 일평균(명)"
    double wrk_avg
    double vist_avg
  }
  dong_month_summary {
    smallint dong_id PK,FK
    smallint year PK
    smallint month PK
    double stay_weekday_day "x24: {stay|walk|driv}_{weekday|weekend}_{band}"
    double stay_weekday_all "x6: _{weekday|weekend}_all"
    double walk_share "도보÷(도보+차량)"
    double resd_total
    double wrk_total
    double vist_total "미상 포함"
    double vist_known "미상 제외"
    double vist_unknown
    double vist_age_20s "x6: under20..60plus"
    double vist_female
    double vist_male
    double vist_2040
    double vist_2040_share
    double vist_per_resd
  }
  dong_year_summary {
    smallint dong_id PK,FK
    smallint year PK
    smallint months "12"
    double resd_mean
    double wrk_mean
    double vist_mean
    double vist_max
    double vist_min
    double vist_std
    smallint vist_peak_month
    smallint vist_low_month
    double vist_peak_ratio "max÷min"
    double vist_cv "std÷mean"
    double vist_per_resd_mean
    double vist_2040_share_mean
    double stay_weekday_day_mean
    double walk_weekday_day_mean
    double walk_weekday_evening_mean
    double walk_weekend_all_mean
    double walk_share_mean
  }
  metric_def {
    varchar(20) metric_key PK "ease quiet peer overnight evening .."
    varchar(30) name_ko
    text description
    varchar(4) higher_is "good bad"
    boolean is_core
  }
  metric {
    varchar(6) scope PK "region dong"
    smallint unit_id PK "논리 참조"
    smallint month PK "0=연간"
    varchar(20) metric_key PK,FK
    double raw_value
    smallint score "0~100"
    char(1) grade "S A B C"
  }
  dong_hourly {
    smallint dong_id PK,FK
    smallint month PK
    varchar(7) day_group PK "weekday weekend"
    smallint hour PK
    smallint index_100 "보행인구, 최대=100"
  }
  dong_feature {
    smallint dong_id PK,FK
    smallint month PK "0 = 연간"
    vector metric_vec "quiet peer evening local_life, 0~1"
    vector curve_vec "주중 24 + 주말 24, 0~1"
  }
  dong_doc {
    smallint dong_id PK,FK
    text body "소개문"
    vector embedding "1024"
  }
  tag_vocab {
    serial vocab_id PK
    varchar target_kind "tag metric"
    varchar target_key
    smallint direction "1 -1"
    varchar phrase
    vector embedding "1024"
  }
  region_link {
    serial link_id PK
    smallint region_id FK
    varchar(10) kind "support stay tour"
    varchar(100) title
    text url
  }
  app_user {
    uuid user_id PK "Supabase auth id"
    varchar(10) provider "kakao google apple"
    varchar(100) provider_uid "UNIQUE with provider"
    varchar(20) nickname
    text avatar_url
    timestamptz created_at
  }
  favorite {
    uuid user_id PK,FK
    varchar(6) scope PK "region dong"
    smallint unit_id PK "논리 참조"
    timestamptz created_at
  }
  photo {
    serial photo_id PK
    varchar(6) scope "region dong"
    smallint unit_id "논리 참조"
    smallint month "촬영월"
    text url "Cloudflare R2 (photos/)"
    varchar(8) source "user tourapi team"
    varchar(100) credit
    uuid user_id FK "업로더"
    varchar(8) status "pending approved hidden"
    boolean is_featured
    timestamptz created_at
  }
  user_photo {
    serial user_photo_id PK
    uuid user_id FK "올린 사람"
    varchar(6) scope "region dong"
    smallint unit_id "논리 참조"
    smallint month "NULL=연간"
    text url "Cloudflare R2 uploads/"
    int tip_id FK "노트 첨부"
    smallint position "노트 안 순서"
    varchar(8) status "approved pending hidden"
    timestamptz hidden_at
    boolean deleted_by_user
    timestamptz created_at
  }
  tip {
    serial tip_id PK
    uuid user_id FK
    smallint region_id FK
    smallint dong_id FK "NULL=지역 단위"
    smallint visit_month
    smallint stay_days
    varchar(300) body
    varchar(8) status "public hidden"
    timestamptz created_at
  }
  tip_reaction {
    int tip_id PK,FK
    uuid user_id PK,FK
    timestamptz created_at
  }
  tip_reply {
    serial reply_id PK
    int tip_id FK
    uuid user_id FK
    varchar(300) body
    varchar(8) status "public hidden"
    timestamptz created_at
  }
  report {
    serial report_id PK
    varchar(6) target_type "tip reply photo upload"
    int target_id "논리 참조"
    uuid user_id FK
    varchar(30) reason
    timestamptz created_at
  }
  poll_vote {
    uuid user_id PK,FK
    varchar(6) scope PK "region dong"
    smallint unit_id PK "논리 참조"
    smallint month PK "0=연간"
    varchar(8) preset PK "quiet lively custom 빈값"
    boolean choice "true=yes"
    timestamptz created_at
  }
  share_card {
    serial card_id PK
    uuid user_id FK "비로그인 NULL"
    smallint region_id FK
    smallint month
    jsonb conditions
    text image_url "1080x1350"
    timestamptz created_at
  }
  nl_search_log {
    serial search_id PK
    uuid user_id FK "비로그인 NULL"
    varchar(300) query
    jsonb parsed
    timestamptz created_at
  }
```

## 처음부터 다시 올리는 순서

새 Supabase 프로젝트를 만들거나 스키마를 통째로 초기화할 때.

1. Supabase 대시보드 → SQL Editor 에 `schema.sql` 전체 붙여넣고 실행 (약 1초).
2. Project Settings → Database → Connection string 에서 **Session pooler (포트 5432)** URI 복사. COPY 를 쓰므로 Transaction pooler(6543) 는 안 된다. 비밀번호에 `!`, `@` 같은 특수문자가 있으면 퍼센트 인코딩한다.
3. workation-data 레포에서
   ```bash
   uv pip install -e '.[db]'
   export DATABASE_URL='postgresql://postgres.<ref>:<pw>@aws-0-<region>.pooler.supabase.com:5432/postgres'
   python src/load_db.py --dry-run     # 변환만 확인
   python src/load_db.py               # 적재 (약 10초, 네트워크에 따라 다름)
   ```
4. 검증: Table Editor 에서 `dong` 204행, `population_hourly` 411,264행 확인.
5. `schema.sql` 은 최신 상태라 `migrations/` 는 다시 실행할 필요 없다. 단 데이터 UPDATE 가 든 migration(`20261107_metric-v0.3.sql` 의 수동면 플래그)은 적재 뒤에 한 번 더 실행한다.
6. Database → Extensions 에서 postgis 를 켠 뒤 `02_postgis.sql` 실행, 이어서 `tools/build_boundary_sql.py` 로 만든 경계 SQL 실행.
7. `03_metrics.sql` 전체 실행. 원천 4테이블을 다시 적재했으면 이 파일도 다시 실행한다.
8. 태그를 이 순서로: `tools/build_coast_sql.py apply <출력> 1`(해안) → `tools/build_poi_tags_sql.py apply <출력>`(장소) → `tools/build_tags_sql.py <시트> <출력>`(도시·산간). 각 출력 SQL 실행.
9. Database → Extensions 에서 vector 를 켜거나 `migrations/20261107_pgvector-dong-feature.sql` 실행, 이어서 `04_dong_feature.sql` 실행. 지표를 다시 계산하면 이 파일도 다시 실행한다.
10. `migrations/20261107_text-embedding.sql` 실행 → `build_embeddings.py vocab db/seed/tag_vocab.csv <접두어>` 출력 실행 → `05_dong_doc.sql` 실행 → `SELECT dong_id, body FROM dong_doc WHERE embedding IS NULL` 을 CSV 로 받아 `build_embeddings.py doc <csv> <접두어>` 출력 실행. 지표나 태그가 바뀌면 `05_dong_doc.sql` 부터 다시.

## 스키마 변경 규칙

1. **SQL 이 먼저.** 변경은 이 폴더에 SQL 로 올리고 PR 로 합의한다. Supabase 대시보드에서 손으로 고치고 끝내지 않는다. ORM 이 스키마를 만들거나 바꾸지 않게 한다 (Django 모델은 `managed = False`, `migrate` 로 이 테이블들을 건드리지 않는다).
2. 변경 파일은 `migrations/YYYYMMDD_설명.sql` 로 추가하고, `schema.sql` 도 같은 PR 에서 최종 상태로 갱신한다. `schema.sql` 은 항상 "빈 DB 에 한 번에 실행하면 현재 스키마가 되는 파일" 이어야 한다.
3. 적용은 Supabase SQL Editor 에서 migration 파일을 실행한다. 실행한 사람이 PR 에 날짜를 남긴다.
4. 데이터 6테이블(region, dong, population_*, dong_*_summary) 의 컬럼을 바꾸면 workation-data 의 `load_db.py` 와 `docs/schema.md` 도 같이 고친다. `load_db.py --dry-run` 이 통과하는지 확인한다.
5. 사용자·콘텐츠 테이블을 바꾸면 백엔드(Django) 모델 담당에게 알린다.
6. `erd-mysql-erdcloud.sql` 도 같은 PR 에서 고치고, ERDCloud 는 **가져오기 → SQL** 로 다시 그린다 (기존 다이어그램 덮어쓰기).
