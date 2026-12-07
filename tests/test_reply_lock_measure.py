"""답글 쓰기 잠금이 있을 때와 없을 때 한도(1분 5개)를 넘는 횟수를 잰다.

평소 테스트에서는 건너뛴다. 측정할 때만 켠다:

    REPLY_LOCK_MEASURE=1 REPLY_LOCK_ROUNDS=100 uv run pytest tests/test_reply_lock_measure.py -s

앱 코드는 바꾸지 않는다. "잠금 없음"은 각 요청 스레드의 DB 연결에
execute_wrapper 를 걸어 pg_advisory_xact_lock 문장만 실행하지 않고 넘긴다.
"""

import os
import threading
from collections import Counter

import pytest
from django.db import connection
from django.test import Client

from tests.supabase_tokens import supabase  # noqa: F401
from tests.test_api import data  # noqa: F401
from tests.test_me_api import OTHER_ID, add_tip, auth, me, run  # noqa: F401
from tests.test_reply_concurrency import _truncate_after  # noqa: F401
from webapi.tips import REPLY_BURST_LIMIT

pytestmark = [
    pytest.mark.django_db(transaction=True),
    pytest.mark.skipif(
        not os.environ.get("REPLY_LOCK_MEASURE"), reason="측정용. REPLY_LOCK_MEASURE=1 일 때만"
    ),
]

REQUESTS = 10
ROUNDS = int(os.environ.get("REPLY_LOCK_ROUNDS", "100"))


def skip_advisory_lock(execute, sql, params, many, context):
    if "pg_advisory_xact_lock" in sql:
        return None
    return execute(sql, params, many, context)


def post_at_once(tip_id, n, with_lock):
    start = threading.Barrier(n)

    def send(i):
        try:
            start.wait()
            client = Client()
            if with_lock:
                client.post(
                    f"/api/tips/{tip_id}/replies",
                    {"body": f"동시 답글 {i}"},
                    content_type="application/json",
                    **auth(),
                )
            else:
                with connection.execute_wrapper(skip_advisory_lock):
                    client.post(
                        f"/api/tips/{tip_id}/replies",
                        {"body": f"동시 답글 {i}"},
                        content_type="application/json",
                        **auth(),
                    )
        finally:
            connection.close()

    threads = [threading.Thread(target=send, args=(i,)) for i in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()


@pytest.mark.parametrize("with_lock", [False, True], ids=["잠금 없음", "잠금 있음"])
def test_measure_reply_limit(me, with_lock):  # noqa: F811
    saved_counts = []
    for _ in range(ROUNDS):
        run("DELETE FROM tip_reply")
        tip = add_tip(OTHER_ID, 1)
        post_at_once(tip, REQUESTS, with_lock)
        saved_counts.append(run("SELECT count(*) FROM tip_reply WHERE user_id = %s", [me])[0][0])
    exceeded = sum(n > REPLY_BURST_LIMIT for n in saved_counts)
    label = "잠금 있음" if with_lock else "잠금 없음"
    dist = dict(sorted(Counter(saved_counts).items()))
    print(
        f"\n[{label}] 동시 요청 {REQUESTS}개 x {ROUNDS}회: "
        f"한도 초과 {exceeded}회, 저장 수 분포 {dist}"
    )
    if with_lock:
        assert exceeded == 0
