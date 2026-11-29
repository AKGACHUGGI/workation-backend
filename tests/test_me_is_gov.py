"""GET · PATCH /api/me 의 isGov (지자체 소속 여부). 웹이 리포트 메뉴를 보여 줄지 정한다"""

import pytest

from accounts.models import AppUser
from tests.supabase_tokens import supabase  # noqa: F401
from tests.test_accounts_api import get_me, patch_me
from tests.test_me_api import auth

pytestmark = pytest.mark.django_db

T = "2026-11-29T12:00:00+09:00"


def test_me_is_gov_false_for_new_user(client, supabase):  # noqa: F811
    r = get_me(client, **auth())
    assert r.json()["isGov"] is False


def test_patch_is_gov_saves_and_clears(client, supabase):  # noqa: F811
    get_me(client, **auth())
    r = patch_me(client, {"isGov": True}, **auth())
    assert r.status_code == 200
    assert r.json()["isGov"] is True
    assert AppUser.objects.get().is_gov is True
    assert get_me(client, **auth()).json()["isGov"] is True
    r = patch_me(client, {"isGov": False}, **auth())
    assert r.json()["isGov"] is False
    assert AppUser.objects.get().is_gov is False


def test_patch_is_gov_rejects_non_boolean(client, supabase):  # noqa: F811
    get_me(client, **auth())
    for body in ({"isGov": "true"}, {"isGov": 1}, {"isGov": None}):
        r = patch_me(client, body, **auth())
        assert r.status_code == 400
        assert r.json()["error"]["code"] == "INVALID_IS_GOV"
        assert AppUser.objects.get().is_gov is False


def test_onboarding_with_is_gov(client, supabase):  # noqa: F811
    get_me(client, **auth())
    r = patch_me(
        client,
        {"nickname": "군청담당", "agreedAt": T, "ageGroup": "30s", "isGov": True},
        **auth(),
    )
    assert r.status_code == 200
    body = r.json()
    assert body["needsOnboarding"] is False
    assert body["isGov"] is True


def test_invalid_is_gov_changes_nothing(client, supabase):  # noqa: F811
    get_me(client, **auth())
    before = AppUser.objects.get().nickname
    r = patch_me(client, {"nickname": "두이두이", "isGov": "yes"}, **auth())
    assert r.status_code == 400
    assert AppUser.objects.get().nickname == before


def test_other_patch_keeps_is_gov(client, supabase):  # noqa: F811
    get_me(client, **auth())
    patch_me(client, {"isGov": True}, **auth())
    r = patch_me(client, {"nickname": "두이두이"}, **auth())
    assert r.json()["isGov"] is True
