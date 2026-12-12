#!/usr/bin/env python3
"""wishmoa 테스트 데이터 적재 · 초기화 (표준 라이브러리만 사용, DB는 docker compose의 postgres 컨테이너 안 psql로 접속).

사용법 (프로젝트 루트에서 실행. Windows는 python3 대신 python)
  python3 test-data/load.py                      # 초기화 후 적재(멱등: 몇 번을 실행해도 같은 결과)
  python3 test-data/load.py --service funding    # 파일명에 funding이 든 시드만
  python3 test-data/load.py --clear              # 시드가 만든 테이블만 비움(적재 안 함)
  python3 test-data/load.py --if-empty --compose-file deployment/compose/docker-compose.yml   # 배포용(비어 있는 DB만)
  python3 test-data/load.py --counts             # 테이블별 행 수만 출력
  python3 test-data/load.py --tokens [--jwt]     # 시연 계정 헤더 · 초대 토큰 · 수정 토큰(· 로컬 전용 JWT) 출력(기록은 안 함)

받을 곳(계좌 · 송금 링크) 암호문은 시드 SQL에 고정해 둘 수 없음: 로컬 KMS 키(별칭 alias/wishmoa-receiver-local)가
LocalStack을 새로 만들 때마다 달라지고, 서비스가 열 수 있는 형식(KMS 데이터 키 + AES-GCM 봉투)이어야 하기 때문임.
그래서 funding 서비스의 가상환경(funding/.venv)으로 서비스와 같은 암호화 코드(KeyManagementCipher)를 불러
적재 때마다 새로 암호화하고 psql 변수(cipher_NNN)로 시드에 넘김. 비밀번호 · 키 값은 이 파일에 쓰지 않음.
"""
import argparse
import base64
import hashlib
import hmac
import json
import os
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SEED_DIR = ROOT / "test-data" / "seed"
PSQL = 'psql -v ON_ERROR_STOP=1 -q -U "$POSTGRES_USER" -d "$1" '  # 컨테이너 환경변수 사용(비밀번호 불필요)

MEMBER_ID = "00000000-0000-0000-0001-000000000{n}"
FUNDING_ID = "00000000-0000-0000-0002-000000000{n}"

# 받을 곳 평문(전부 가상값). 02-funding.sql의 가림값과 같아야 함(적재 뒤 아래 verify_masks가 대조함)
#  - 송금 링크는 허용 호스트(qr.kakaopay.com)에 가상 경로를 붙인 값(실제 송금 링크 아님, 결정 ④)
#  - 계좌번호는 000으로 시작하는 존재하지 않는 형식
RECEIVERS = {
    "101": {"type": "TRANSFER_LINK", "link": "https://qr.kakaopay.com/wishmoa-demo-101"},
    "102": {"type": "BANK_ACCOUNT", "bank": "088", "account": "000-00-000102", "holder": "테스트서준"},
    "103": {"type": "TRANSFER_LINK", "link": "https://qr.kakaopay.com/wishmoa-demo-103"},
    "104": {"type": "BANK_ACCOUNT", "bank": "004", "account": "000-00-000104", "holder": "테스트도현"},
    "106": {"type": "TRANSFER_LINK", "link": "https://qr.kakaopay.com/wishmoa-demo-106"},
    "109": {"type": "BANK_ACCOUNT", "bank": "090", "account": "000-00-000109", "holder": "테스트우진"},
    "110": {"type": "TRANSFER_LINK", "link": "https://qr.kakaopay.com/wishmoa-demo-110"},
    "111": {"type": "TRANSFER_LINK", "link": "https://qr.kakaopay.com/wishmoa-demo-111"},
    "112": {"type": "BANK_ACCOUNT", "bank": "011", "account": "000-00-000112", "holder": "테스트다온"},
    "113": {"type": "TRANSFER_LINK", "link": "https://qr.kakaopay.com/wishmoa-demo-113"},
    "114": {"type": "BANK_ACCOUNT", "bank": "020", "account": "000-00-000114", "holder": "테스트탈퇴"},
}
BANK_SHORT = {"088": "신한", "004": "국민", "090": "카카오뱅크", "011": "농협", "020": "우리"}  # RECEIVERS에 쓴 은행만

# 행 수를 보여 줄 테이블(적재 순서)
COUNT_TABLES = [
    "member.member", "member.pending_deletion",
    "funding.funding", "funding.report", "funding.report_correction", "funding.receiver", "funding.activity_log",
    "share.photo", "share.closing_card", "share.activity_log",
]


def load_dotenv() -> dict:
    """루트 .env(Git 제외)를 읽음. 없으면 빈 값. 실제 값은 파일에서만 읽고 출력하지 않음."""
    values = {}
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            m = re.match(r"^\s*([A-Z0-9_]+)\s*=\s*(.*?)\s*$", line)
            if m and not line.lstrip().startswith("#"):
                values[m.group(1)] = m.group(2).strip('"').strip("'")
    values.update({k: v for k, v in os.environ.items() if k in values or k.startswith(("AWS_", "KMS_", "EDIT_", "JWT_"))})
    # tools/run-local.py가 .env에 값이 없을 때 만들어 둔 로컬 전용 임시 비밀값(.temp, Git 제외). 서비스와 같은 값이어야 토큰이 맞음
    local_secrets = ROOT / ".temp" / "local-secrets.env"
    if local_secrets.exists():
        for line in local_secrets.read_text(encoding="utf-8").splitlines():
            name, _, value = line.partition("=")
            if name and not values.get(name):
                values[name] = value.strip()
    return values


def header(path: pathlib.Path, key: str) -> str:
    m = re.search(rf"^-- {key}:\s*(\S+)", path.read_text(encoding="utf-8"), re.M)
    if not m:
        sys.exit(f"{path.name}: '-- {key}:' 헤더 없음")
    return m.group(1)


def psql(base, db, args, sql=None):
    """컨테이너 안에서 psql 실행. sql(바이트)이 있으면 표준 입력으로 넘김."""
    cmd = base + ["sh", "-c", PSQL + args, "_", db]
    # 출력은 항상 UTF-8로 해석(Windows 기본 cp949로 읽으면 한글 가림값이 깨짐)
    return subprocess.run(cmd, input=sql, cwd=ROOT, capture_output=True, encoding="utf-8", errors="replace") \
        if sql is None else subprocess.run(cmd, input=sql, cwd=ROOT)


def query(base, db, sql):
    """SELECT 결과를 줄 단위(열은 | 구분) 문자열 목록으로 반환."""
    r = psql(base, db, "-At -F '|' -c " + "'" + sql.replace("'", "'\"'\"'") + "'")
    if r.returncode != 0:
        sys.exit(f"조회 실패: {r.stderr}")
    return [line for line in r.stdout.splitlines() if line]


def venv_python(service: str) -> pathlib.Path:
    """서비스 가상환경의 python 경로. WISHMOA_{SERVICE}_PYTHON 환경변수로 바꿀 수 있음."""
    override = os.environ.get(f"WISHMOA_{service.upper()}_PYTHON")
    if override:
        return pathlib.Path(override)
    for rel in (".venv/Scripts/python.exe", ".venv/bin/python"):
        p = ROOT / service / rel
        if p.exists():
            return p
    sys.exit(f"{service}/.venv 가상환경 없음 (pip install -e . 후 재시도, 또는 WISHMOA_{service.upper()}_PYTHON 지정)")


def run_snippet(service: str, code: str, payload: dict) -> str:
    """서비스 가상환경으로 짧은 코드를 실행하고 표준 출력을 반환(입력은 JSON)."""
    r = subprocess.run([str(venv_python(service)), "-c", code], input=json.dumps(payload).encode("utf-8"),
                       cwd=ROOT / service, capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode("utf-8", "replace")[-600:])
    return r.stdout.decode("utf-8")


ENCRYPT_CODE = """
import json, sys, boto3
sys.path.insert(0, ".")
from app.infrastructure.key_management_cipher import KeyManagementCipher
req = json.load(sys.stdin)
kms = boto3.client("kms", region_name=req["region"], endpoint_url=req["endpoint"],
                   aws_access_key_id="test", aws_secret_access_key="test")
cipher = KeyManagementCipher(kms, req["key_id"])
print(json.dumps({k: cipher.encrypt(json.dumps(v, ensure_ascii=False)) for k, v in req["plain"].items()}))
"""


def receiver_plain(spec: dict) -> dict:
    """서비스의 _dump_secret과 같은 키 이름으로 평문 JSON을 만듦."""
    if spec["type"] == "TRANSFER_LINK":
        return {"type": "TRANSFER_LINK", "transferLink": spec["link"], "bankCode": None, "accountNumber": None,
                "holderName": None}
    return {"type": "BANK_ACCOUNT", "transferLink": None, "bankCode": spec["bank"], "accountNumber": spec["account"],
            "holderName": spec["holder"]}


def build_prelude(env: dict, use_kms: bool) -> bytes:
    """시드 맨 앞에 붙일 psql 변수 설정(\\set cipher_NNN '...')을 만듦. KMS를 못 쓰면 비워 두어 시드의 대체값이 쓰임."""
    if not use_kms:
        return b""
    try:
        out = run_snippet("funding", ENCRYPT_CODE, {
            "region": env.get("AWS_DEFAULT_REGION", "ap-northeast-2"),
            "endpoint": env.get("AWS_ENDPOINT_URL", "http://localhost:4566"),
            "key_id": env.get("KMS_KEY_ID", "alias/wishmoa-receiver-local"),
            "plain": {n: receiver_plain(s) for n, s in RECEIVERS.items()},
        })
    except RuntimeError as e:
        sys.exit(f"받을 곳 암호화 실패(LocalStack KMS 기동 · 별칭 확인, 또는 --no-kms로 암호문 없이 적재):\n{e}")
    ciphers = json.loads(out)
    # 암호문은 영문 · 숫자 · - _ = . 만 포함하므로 따옴표 이스케이프가 필요 없음
    return "".join(f"\\set cipher_{n} '{c}'\n" for n, c in ciphers.items()).encode("utf-8")


UPLOAD_CODE = """
import io, json, sys, boto3
from PIL import Image, ImageDraw
req = json.load(sys.stdin)
s3 = boto3.client("s3", region_name=req["region"], endpoint_url=req["endpoint"],
                  aws_access_key_id="test", aws_secret_access_key="test")
for i, key in enumerate(req["keys"]):
    img = Image.new("RGB", (800, 800), [(255, 214, 201), (201, 227, 255), (214, 255, 201), (255, 245, 201)][i % 4])
    ImageDraw.Draw(img).text((40, 40), "wishmoa test photo\\n" + key, fill=(60, 60, 60))
    buf = io.BytesIO(); img.save(buf, "JPEG", quality=80)
    # share가 기록한 경로(photos/{키}.jpg) 한 곳에만 올림. funding도 같은 경로 규칙으로 사진 주소를 만듦
    s3.put_object(Bucket=req["bucket"], Key="photos/" + key + ".jpg", Body=buf.getvalue(), ContentType="image/jpeg")
print(len(req["keys"]))
"""


def upload_photos(env: dict) -> None:
    """share 시드의 사진 키마다 자리표시 JPEG를 LocalStack S3에 올림(실패해도 적재는 성공으로 둠)."""
    keys = sorted(set(re.findall(r"'(wm_photo_[A-Za-z0-9_]+)'", (SEED_DIR / "03-share.sql").read_text(encoding="utf-8"))))
    try:
        n = run_snippet("share", UPLOAD_CODE, {
            "region": env.get("AWS_DEFAULT_REGION", "ap-northeast-2"),
            "endpoint": env.get("AWS_ENDPOINT_URL", "http://localhost:4566"),
            "bucket": env.get("PHOTO_BUCKET", "wishmoa-photo-local"), "keys": keys,
        })
        print(f"사진 자리표시 이미지 {n.strip()}장 업로드(LocalStack S3)")
    except (RuntimeError, SystemExit) as e:
        print(f"[경고] 사진 업로드 건너뜀(DB 적재와 무관): {e}")


def print_counts(base, db="wishmoa"):
    sql = " UNION ALL ".join(f"SELECT '{t}', count(*) FROM {t}" for t in COUNT_TABLES)
    print("테이블별 행 수")
    for line in query(base, db, sql):
        name, n = line.split("|")
        print(f"  {name:<28}{n:>5}")


def verify_masks(base, db="wishmoa"):
    """DB의 가림값이 RECEIVERS 평문에서 계산한 값과 같은지 대조(시드와 이 파일이 어긋나면 알림)."""
    rows = dict(line.split("|") for line in query(base, db, "SELECT right(funding_id::text, 3), masked_value FROM funding.receiver"))
    bad = []
    for n, spec in RECEIVERS.items():
        want = "연결됨" if spec["type"] == "TRANSFER_LINK" else f"{BANK_SHORT[spec['bank']]} ****{spec['account'].replace('-', '')[-4:]}"
        if rows.get(n) != want:
            bad.append(f"{n}: DB={rows.get(n)} 기대={want}")
    if bad:
        print("[경고] 받을 곳 가림값 불일치: " + "; ".join(bad))


def edit_token(secret: str, report_id: str) -> str:
    """funding HmacEditTokenSigner와 같은 계산: HMAC-SHA256(신고 ID 소문자) → URL 안전 base64(패딩 제거)."""
    digest = hmac.new(secret.encode("utf-8"), report_id.lower().encode("utf-8"), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


JWT_CODE = """
import json, sys, time, pathlib
import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
req = json.load(sys.stdin)
pem = req["signing_key"]
ephemeral = not pem.strip()
if ephemeral:   # JWT_SIGNING_KEY가 비어 있으면 이번 실행에서만 쓰는 로컬 전용 임시 키(파일로 저장하지 않음)
    key = ec.generate_private_key(ec.SECP256R1())
    pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()).decode()
    pub = key.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo).decode()
    out = pathlib.Path(req["public_key_path"]); out.parent.mkdir(parents=True, exist_ok=True); out.write_text(pub)
now = int(time.time())
tokens = {m: jwt.encode({"sub": m, "iat": now, "exp": now + 3600}, pem, algorithm="ES256") for m in req["members"]}
print(json.dumps({"ephemeral": ephemeral, "tokens": tokens}))
"""


def jwt_signing_key(env: dict) -> str:
    """JWT 서명 키(PEM). .env 값 > run-local.py가 만든 로컬 임시 키(.temp) > 빈 값(이번 실행 전용 임시 키를 새로 만듦)."""
    configured = env.get("JWT_SIGNING_KEY", "").replace("\\n", "\n")
    local_key = ROOT / ".temp" / "local-jwt-private.pem"
    if not configured.strip() and local_key.exists():
        return local_key.read_text(encoding="utf-8")
    return configured


def print_tokens(base, env, with_jwt):
    members = query(base, "wishmoa", "SELECT member_id, nickname FROM member.member ORDER BY member_id")
    print("== 시연 계정 (로컬은 인가자 없이 서비스에 X-Member-Id 헤더를 직접 보냄) ==")
    for line in members:
        mid, nick = line.split("|")
        print(f"  {mid[-3:]}  {nick:<8} X-Member-Id: {mid}")
    print("\n== 초대 토큰 (친구 화면 /i/{토큰}, 로그인 없이 열림) ==")
    for line in query(base, "wishmoa", "SELECT right(funding_id::text, 4), status, invite_token FROM funding.funding "
                      "WHERE invite_token IS NOT NULL ORDER BY funding_id"):
        fid, status, token = line.split("|")
        print(f"  펀딩 {fid.lstrip('0') or '0':<5}{status:<16}{token}")
    secret = env.get("EDIT_TOKEN_SECRET", "")
    print("\n== 신고 수정 토큰 (X-Edit-Token, 서버와 같은 EDIT_TOKEN_SECRET으로 계산한 값) ==")
    if not secret:
        print("  EDIT_TOKEN_SECRET 환경변수가 없어 계산하지 않음(서비스를 띄울 때 쓴 값과 같아야 함)")
    else:
        for line in query(base, "wishmoa", "SELECT report_id, nickname, edit_count FROM funding.report "
                          "WHERE funding_id = '" + FUNDING_ID.format(n="102") + "' AND kind = 'FRIEND' ORDER BY report_id LIMIT 3"):
            rid, nick, cnt = line.split("|")
            print(f"  펀딩 102 신고 {rid} ({nick}, 수정 {cnt}회)  {edit_token(secret, rid)}")
    if with_jwt:
        try:
            out = json.loads(run_snippet("member", JWT_CODE, {
                "signing_key": jwt_signing_key(env),
                "public_key_path": str(ROOT / ".temp" / "local-jwt-public.pem"),
                "members": [line.split("|")[0] for line in members]}))
        except RuntimeError as e:
            sys.exit(f"JWT 생성 실패: {e}")
        kind = "임시 키(이번 실행 전용, 공개 키는 .temp/local-jwt-public.pem)" if out["ephemeral"] else "JWT_SIGNING_KEY 또는 로컬 임시 키(.temp)"
        print(f"\n== 로컬 전용 JWT(ES256, 1시간, 서명 키: {kind}) ==")
        for mid, token in out["tokens"].items():
            print(f"  {mid[-3:]}  Authorization: Bearer {token}")


def main():
    ap = argparse.ArgumentParser(description="wishmoa 테스트 데이터 적재 · 초기화")
    ap.add_argument("--service", help="파일명에 포함된 이름만 적재")
    ap.add_argument("--if-empty", action="store_true", help="check-table에 데이터가 있으면 건너뜀 (배포용)")
    ap.add_argument("--compose-file", help="compose 파일 경로 (기본: 루트 docker-compose.yml)")
    ap.add_argument("--db-service", default="postgres", help="DB compose 서비스명")
    ap.add_argument("--clear", action="store_true", help="시드가 만든 테이블만 비움(적재 안 함)")
    ap.add_argument("--counts", action="store_true", help="테이블별 행 수만 출력")
    ap.add_argument("--tokens", action="store_true", help="시연 계정 헤더 · 초대 토큰 · 수정 토큰 출력")
    ap.add_argument("--jwt", action="store_true", help="--tokens와 함께: 로컬 전용 JWT도 출력")
    ap.add_argument("--no-kms", action="store_true", help="받을 곳 암호화를 건너뜀(암호문은 대체값, 받을 곳 조회만 실패)")
    ap.add_argument("--no-photos", action="store_true", help="LocalStack S3 사진 업로드를 건너뜀")
    args = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    env = load_dotenv()
    base = ["docker", "compose"]
    if args.compose_file:
        base += ["-f", str(pathlib.Path(args.compose_file).resolve())]
    base += ["exec", "-T", args.db_service]

    if args.counts:
        print_counts(base)
        return
    if args.tokens:
        print_tokens(base, env, args.jwt)
        return

    for f in sorted(SEED_DIR.glob("*.sql")):
        if args.service and args.service not in f.name:
            continue
        db, table = header(f, "db"), header(f, "check-table")
        text = f.read_text(encoding="utf-8")
        if args.clear:
            # 시드 안의 TRUNCATE 문만 골라 실행(여러 줄 문장은 ;까지)
            stmts = re.findall(r"^TRUNCATE[^;]*;", text, re.M)
            if psql(base, db, "-1 -f -", "\n".join(stmts).encode("utf-8")).returncode != 0:
                sys.exit(f"초기화 실패: {f.name}")
            print(f"초기화 완료: {f.name}")
            continue
        if args.if_empty:
            r = psql(base, db, f'-Atc "SELECT EXISTS (SELECT 1 FROM {table})"')
            if r.returncode != 0:
                sys.exit(f"{f.name}: {table} 조회 실패 (앱 기동·마이그레이션 후 재시도)\n{r.stderr}")
            if r.stdout.strip() == "t":
                print(f"건너뜀(데이터 있음): {f.name}")
                continue
        prelude = build_prelude(env, not args.no_kms) if ":'cipher_" in text else b""
        if psql(base, db, "-1 -f -", prelude + f.read_bytes()).returncode != 0:
            sys.exit(f"적재 실패: {f.name} (변경 없이 롤백됨)")
        print(f"적재 완료: {f.name}")
        if "share" in f.name and not args.no_photos:
            upload_photos(env)

    if not args.clear and not args.if_empty:
        verify_masks(base)
        print_counts(base)


if __name__ == "__main__":
    main()
