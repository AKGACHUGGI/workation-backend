"""답글 쓰기 한도(1분 5개)를 같은 사용자가 동시에 요청해도 넘지 않는지.

요청마다 다른 DB 연결에서 커밋해야 잠금이 실제로 의미가 있어서 transaction=True 로 돌린다.
모델이 managed = False 라 Django 의 flush 가 테이블을 비우지 않으므로, 끝나면 직접 비운다.
"""

import threading

import pytest
from django.db import connection
from django.test import Client

from tests.supabase_tokens import supabase  # noqa: F401
from tests.test_api import data  # noqa: F401
from tests.test_me_api import OTHER_ID, add_tip, auth, me, run  # noqa: F401
from webapi.tips import REPLY_BURST_LIMIT

pytestmark = pytest.mark.django_db(transaction=True)

REQUESTS = 10
ROUNDS = 5


@pytest.fixture(autouse=True)
def _truncate_after():
    yield
    tables = [
        name
        for (name,) in run(
            "SELECT tablename FROM pg_tables WHERE schemaname = 'public'"
            " AND tablename NOT LIKE 'django\\_%%'"
        )
    ]
    if tables:
        run(f"TRUNCATE {', '.join(tables)} RESTART IDENTITY CASCADE")


def post_at_once(tip_id, n):
    """같은 사용자가 답글 n 개를 동시에 보낸다. 상태 코드 목록을 돌려준다."""
    start = threading.Barrier(n)
    codes = []
    lock = threading.Lock()

    def send(i):
        try:
            start.wait()
            r = Client().post(
                f"/api/tips/{tip_id}/replies",
                {"body": f"동시 답글 {i}"},
                content_type="application/json",
                **auth(),
            )
            with lock:
                codes.append(r.status_code)
        finally:
            connection.close()

    threads = [threading.Thread(target=send, args=(i,)) for i in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return codes


@pytest.mark.parametrize("round_no", range(ROUNDS))
def test_concurrent_replies_never_exceed_limit(me, round_no):  # noqa: F811
    tip = add_tip(OTHER_ID, 1)
    codes = post_at_once(tip, REQUESTS)
    assert sorted(codes) == [201] * REPLY_BURST_LIMIT + [429] * (REQUESTS - REPLY_BURST_LIMIT)
    saved = run("SELECT count(*) FROM tip_reply WHERE user_id = %s", [me])[0][0]
    assert saved == REPLY_BURST_LIMIT
