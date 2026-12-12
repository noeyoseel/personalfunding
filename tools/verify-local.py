#!/usr/bin/env python3
"""로컬 통합 확인(표준 라이브러리만 사용): run-local.py start 로 띄운 뒤 test-data/load.py 로 데이터를 넣은 상태에서 실행함.

확인 항목 (모두 프록시 8080 경유)
  (a) 카카오 대역 로그인 -> JWT 받기 -> 그 JWT로 내 펀딩 조회 200
  (b) JWT 없이 주인공 경로 401
  (c) 위조한 X-Member-Id 무시: 위조 헤더만으로는 401, JWT와 함께 보내도 JWT의 회원으로 처리됨
  (d) 초대 토큰으로 친구 요약 200 (로그인 없음)
  (e) 친구 요약의 사진 주소가 실제로 열림(200, 이미지)
  (f) 내부 경로 /internal 은 프록시에서 404, CORS 허용 출처만 허용
출력에는 토큰 · 비밀값을 남기지 않음(상태 코드와 판정만 출력). 하나라도 실패하면 종료 코드 1.
"""
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

GATEWAY = os.environ.get("VERIFY_GATEWAY_URL", "http://127.0.0.1:8080")
DEMO_MEMBER_ID = "00000000-0000-0000-0001-000000000101"  # 시연 계정 101(민지), kakao 번호 test-kakao-0101
DEMO_KAKAO_CODE = "local-test-kakao-0101"  # 카카오 대역의 인가 코드 규칙(local-{카카오 회원 번호})
DEMO_FUNDING_ID = "00000000-0000-0000-0002-000000000101"
FRIEND_FUNDING_WITH_PHOTO_TOKEN = "wmtest-invite-102-open-0000000001"  # 펀딩 102(선물 사진 있음, 진행 중)
REDIRECT_URI = "http://localhost:3000/auth/kakao/callback"
WEB_ORIGIN = "http://localhost:3000"

results: list[tuple[str, bool, str]] = []


def call(method: str, url: str, headers: dict | None = None, body: dict | None = None) -> tuple[int, dict, bytes]:
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url, data=data, method=method, headers={**({"Content-Type": "application/json"} if data else {}), **(headers or {})})
    try:
        with urllib.request.urlopen(request, timeout=20) as reply:
            return reply.status, dict(reply.headers), reply.read()
    except urllib.error.HTTPError as error:
        return error.code, dict(error.headers), error.read()


def check(name: str, ok: bool, detail: str) -> None:
    results.append((name, ok, detail))
    print(f"[{'통과' if ok else '실패'}] {name} - {detail}")


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    status, _, raw = call("POST", f"{GATEWAY}/api/v1/members/auth/kakao", body={"code": DEMO_KAKAO_CODE, "redirectUri": REDIRECT_URI})
    login = json.loads(raw) if status == 200 else {}
    token = login.get("accessToken", "")
    check("(a-1) 카카오 대역 로그인으로 JWT 발급", status == 200 and bool(token) and login.get("tokenType") == "Bearer", f"HTTP {status}")
    auth = {"Authorization": f"Bearer {token}"}
    status, _, raw = call("GET", f"{GATEWAY}/api/v1/fundings/{DEMO_FUNDING_ID}", auth)
    check("(a-2) 발급받은 JWT로 내 펀딩 조회", status == 200, f"HTTP {status}")

    status, _, raw = call("GET", f"{GATEWAY}/api/v1/fundings/{DEMO_FUNDING_ID}")
    check("(b) JWT 없이 주인공 경로", status == 401 and json.loads(raw).get("code") == "UNAUTHORIZED", f"HTTP {status}")

    status, _, _ = call("GET", f"{GATEWAY}/api/v1/fundings/{DEMO_FUNDING_ID}", {"X-Member-Id": DEMO_MEMBER_ID})
    check("(c-1) 위조 X-Member-Id만 보냄", status == 401, f"HTTP {status}")
    other = "00000000-0000-0000-0001-000000000102"  # 다른 회원 ID를 위조해 JWT(101)와 함께 보냄
    status, _, _ = call("GET", f"{GATEWAY}/api/v1/fundings/{DEMO_FUNDING_ID}", {**auth, "X-Member-Id": other})
    check("(c-2) JWT(101) + 위조 헤더(102): 101로 처리", status == 200, f"HTTP {status}")  # 102로 처리됐다면 소유자 아님으로 404 · 403
    status, _, _ = call("GET", f"{GATEWAY}/api/v1/fundings/{DEMO_FUNDING_ID}", {"Authorization": f"Bearer {token}x", "X-Member-Id": DEMO_MEMBER_ID})
    check("(c-3) 변조한 JWT + 올바른 헤더", status == 401, f"HTTP {status}")

    status, _, raw = call("GET", f"{GATEWAY}/api/v1/invitations/{FRIEND_FUNDING_WITH_PHOTO_TOKEN}")
    summary = json.loads(raw) if status == 200 else {}
    check("(d) 초대 토큰으로 친구 요약", status == 200 and summary.get("status") == "OPEN", f"HTTP {status}")

    photo_url = (summary.get("gift") or {}).get("photoUrl") or ""
    if photo_url:
        photo_status, headers, body = call("GET", photo_url)
        check("(e) 사진 주소 열림", photo_status == 200 and headers.get("Content-Type", "").startswith("image/") and len(body) > 0,
              f"HTTP {photo_status}, {headers.get('Content-Type', '-')}, {len(body)}바이트")
    else:
        check("(e) 사진 주소 열림", False, "친구 요약에 photoUrl 없음")

    status, _, _ = call("GET", f"{GATEWAY}/internal/v1/fundings/active")
    check("(f-1) 내부 경로는 프록시에서 막힘", status == 404, f"HTTP {status}")
    status, headers, _ = call("GET", f"{GATEWAY}/api/v1/invitations/{FRIEND_FUNDING_WITH_PHOTO_TOKEN}", {"Origin": WEB_ORIGIN})
    check("(f-2) 허용 출처 CORS 헤더", headers.get("Access-Control-Allow-Origin") == WEB_ORIGIN, f"HTTP {status}")

    failed = [name for name, ok, _ in results if not ok]
    print(f"\n{len(results) - len(failed)}/{len(results)} 통과")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
