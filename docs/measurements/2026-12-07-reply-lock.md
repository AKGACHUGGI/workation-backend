# 답글 쓰기 한도와 advisory lock 측정 (2026-12-07)

## 무엇을 쟀나

같은 사용자가 답글 10개를 동시에 보낼 때, 1분 5개 한도(`REPLY_BURST_LIMIT`)를 넘어 저장되는 경우가 몇 번인지 잰다.
`ReplyCreateView`는 한도를 세기 전에 `pg_advisory_xact_lock(hashtext('reply:<user_id>'))`로 같은 사용자의 쓰기를 줄 세운다.
이 잠금이 있을 때와 없을 때를 비교했다.

- "잠금 없음"은 앱 코드를 바꾸지 않고 만든다. 각 요청 스레드의 DB 연결에 `execute_wrapper`를 걸어 `pg_advisory_xact_lock` 문장만 실행하지 않는다.
- 한 회: 답글을 비우고, 스레드 10개를 `threading.Barrier`로 동시에 출발시켜 `POST /api/tips/{id}/replies`를 보낸 뒤 저장된 답글 수를 센다.
- 100회를 한 번의 측정으로 보고, 측정을 3번 했다.

## 실행

```
docker compose up -d --wait test-db
REPLY_LOCK_MEASURE=1 REPLY_LOCK_ROUNDS=100 uv run pytest tests/test_reply_lock_measure.py -s
```

## 환경

- Apple M4 Pro, macOS 26.5.1
- 테스트 DB: Docker `postgres:17` (compose `test-db`), 앱과 같은 컴퓨터
- Python 3.14.10, Django 5.2.19, pytest-django 테스트 클라이언트 (HTTP 서버 없이 뷰를 직접 호출)

## 결과

| 측정 | 잠금 없음: 한도 초과 | 잠금 없음: 저장 수 분포 | 잠금 있음: 한도 초과 | 잠금 있음: 저장 수 |
|---|---|---|---|---|
| 1 | 100회 중 68회 | 5개 32, 6개 31, 7개 8, 8개 7, 9개 5, 10개 17 | 100회 중 0회 | 100회 모두 5개 |
| 2 | 100회 중 72회 | 5개 28, 6개 29, 7개 21, 8개 5, 9개 7, 10개 10 | 100회 중 0회 | 100회 모두 5개 |
| 3 | 100회 중 77회 | 5개 23, 6개 21, 7개 19, 8개 6, 9개 14, 10개 17 | 100회 중 0회 | 100회 모두 5개 |

잠금이 없으면 한도를 넘는 경우가 100회 중 68~77회였고, 10개가 모두 저장된 회차도 있었다.
잠금이 있으면 300회 모두 정확히 5개만 저장되었다.

## 한계

- 로컬 측정이다. 실제 서비스는 Supabase Postgres와 Gunicorn 여러 워커에서 돈다. 잠금은 DB에서 걸리므로 워커가 나뉘어도 같은 사용자 요청은 줄을 서지만, 이 측정이 그 환경을 직접 재현하지는 않았다.
- 사진을 붙인 노트(`webapi/community.py`)에도 같은 방식의 잠금이 있지만 이번에는 답글만 쟀다.
