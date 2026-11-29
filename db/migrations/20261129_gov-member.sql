-- 지자체 소속 여부: app_user.is_gov · 2026-11-29
-- 웹이 지자체 리포트 메뉴(W-06)를 보여 줄지 정하는 값이다. 본인 선택이며 별도 인증은 없다.
-- 이 파일을 먼저 적용한 뒤 백엔드를 배포한다 (칸이 없으면 GET /api/me 가 실패한다).
BEGIN;

ALTER TABLE app_user ADD COLUMN IF NOT EXISTS is_gov BOOLEAN NOT NULL DEFAULT FALSE;

COMMENT ON COLUMN app_user.is_gov IS '지자체 소속 여부(본인 선택). TRUE 인 사용자에게만 웹이 지자체 리포트 메뉴를 보여 준다';

COMMIT;
