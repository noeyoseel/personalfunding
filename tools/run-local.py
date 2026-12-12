#!/usr/bin/env python3
"""wishmoa 로컬 통합 실행기: 서비스 3개 + 로컬 개발 프록시(8080) + 카카오 대역을 한 번에 띄우고 멈춤.

사용법 (프로젝트 루트에서. Windows는 python3 대신 python)
  python3 tools/run-local.py start                  # 카카오 키가 .env에 있으면 진짜 카카오, 없으면 대역으로 자동 선택
  python3 tools/run-local.py start --kakao stub     # 카카오 대역 강제
  python3 tools/run-local.py start --kakao real     # 진짜 카카오 강제(.env에 키가 없으면 오류)
  python3 tools/run-local.py stop                   # 전부 중지(서비스 3개 · 프록시 · 대역, 포트로 찾아 이 프로젝트 것만 종료)
  python3 tools/run-local.py status                 # 포트별 응답 확인

하는 일
  1. 루트 .env(읽기만 함)에서 run.xml이 ${이름}으로 참조하는 값만 골라 run-backend.py가 읽는 OS 환경변수로 넘김
     (run-backend.py는 .env를 읽지 않기 때문). 값은 출력 · 로그 · 파일에 남기지 않음
  2. INTERNAL_TOKEN · EDIT_TOKEN_SECRET · JWT_SIGNING_KEY가 비어 있으면 로컬 전용 임시 값을 .temp/(Git 제외)에 한 번 만들어 계속 씀.
     담당자 값이 .env에 들어오면 그 값이 우선
  3. 서비스 run.xml을 고치지 않고, .temp/local-run/ 에 복사본을 만들어(카카오 주소만 대역으로 바꿈) run-backend.py로 실행
"""
import argparse
import os
import re
import secrets
import subprocess
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMP_DIR = ROOT / ".temp"
RUN_DIR = TEMP_DIR / "local-run"  # run-backend.py가 읽는 실행 설정 복사본 위치(로그도 여기 logs/)
SECRETS_FILE = TEMP_DIR / "local-secrets.env"  # 로컬 전용 임시 비밀값(Git 제외 폴더)
JWT_PRIVATE_KEY_FILE = TEMP_DIR / "local-jwt-private.pem"
JWT_PUBLIC_KEY_FILE = TEMP_DIR / "local-jwt-public.pem"  # 프록시가 읽는 검증용 공개 키(비밀 아님)
SERVICES = ("member", "funding", "share")
LOCAL_TOOLS = {"local-gateway": ROOT / "tools" / "local-gateway", "local-kakao-stub": ROOT / "tools" / "local-kakao-stub"}
DEFAULT_GATEWAY_PORT = "8080"
DEFAULT_STUB_PORT = "8090"
STUB_HOST = "127.0.0.1"
ENV_REF = re.compile(r"\$\{([A-Z0-9_]+)\}")
STUB_DUMMY_KEY = "local-stub-not-a-secret"  # 대역은 키를 검사하지 않음. member가 빈 값을 거절하지 않게 채우는 표시용 값
GENERATED_SECRETS = ("INTERNAL_TOKEN", "EDIT_TOKEN_SECRET")
SECRET_BYTES = 32
START_WAIT_SECONDS = 90
BACKING_PORTS = {"PostgreSQL": 5432, "LocalStack": 4566}


def read_env_file(path: Path) -> dict[str, str]:
    """KEY=VALUE 파일을 읽음(주석 · 빈 줄 무시, 따옴표 제거). 없으면 빈 값."""
    values: dict[str, str] = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            m = re.match(r"^\s*([A-Za-z0-9_]+)\s*=\s*(.*?)\s*$", line)
            if m and not line.lstrip().startswith("#"):
                values[m.group(1)] = m.group(2).strip('"').strip("'")
    return values


def venv_python(service: str) -> Path:
    """서비스 가상환경의 python. WISHMOA_{SERVICE}_PYTHON 환경변수로 바꿀 수 있음."""
    override = os.environ.get(f"WISHMOA_{service.upper()}_PYTHON")
    if override:
        return Path(override)
    for rel in (".venv/Scripts/python.exe", ".venv/bin/python"):
        if (ROOT / service / rel).exists():
            return ROOT / service / rel
    sys.exit(f"{service}/.venv 가상환경이 없음 (cd {service} && pip install -e . 후 다시 실행)")


def run_backend_script() -> Path:
    """run-backend.py 위치(NPD_PLUGIN_DIR 또는 ~/plugins/npd)."""
    base = Path(os.environ.get("NPD_PLUGIN_DIR", "~/plugins/npd")).expanduser()
    script = base / "resources" / "tools" / "customs" / "general" / "run-backend.py"
    if not script.exists():
        sys.exit(f"run-backend.py를 찾을 수 없음: {script}")
    return script


def ensure_generated_secrets(env: dict[str, str]) -> list[str]:
    """INTERNAL_TOKEN · EDIT_TOKEN_SECRET이 OS 환경변수 · .env 어디에도 없으면 임시 값을 .temp에 만들어 둠. 새로 만든 이름을 반환."""
    stored = read_env_file(SECRETS_FILE)
    created = []
    for name in GENERATED_SECRETS:
        if env.get(name):
            continue
        if not stored.get(name):
            stored[name] = secrets.token_urlsafe(SECRET_BYTES)
            created.append(name)
        env[name] = stored[name]
    if created:
        TEMP_DIR.mkdir(exist_ok=True)
        SECRETS_FILE.write_text("".join(f"{k}={v}\n" for k, v in stored.items()), encoding="utf-8")
        try:
            SECRETS_FILE.chmod(0o600)
        except OSError:
            pass
    return created


JWT_KEY_CODE = """
import sys
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
pem = sys.stdin.read()
if pem.strip():
    key = serialization.load_pem_private_key(pem.encode(), password=None)
else:
    key = ec.generate_private_key(ec.SECP256R1())
    pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                            serialization.NoEncryption()).decode()
public = key.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo).decode()
sys.stdout.write(pem + "\\0" + public)
"""


def ensure_jwt_keys(env: dict[str, str]) -> str:
    """JWT 서명 키(member)와 검증 공개 키(프록시)를 맞춤. 'env'(담당자 키) 또는 'local'(임시 키)을 반환.

    담당자 키(JWT_SIGNING_KEY)가 있으면 그것에서 공개 키를 계산함. 없으면 .temp의 임시 개인 키를 쓰고, 없으면 새로 만듦.
    """
    configured = env.get("JWT_SIGNING_KEY", "").strip()
    if configured and "\n" not in configured:
        configured = configured.replace("\\n", "\n")  # .env 한 줄에 \n으로 적은 PEM 허용
    source = "env" if configured else "local"
    private_pem = configured or (JWT_PRIVATE_KEY_FILE.read_text(encoding="utf-8") if JWT_PRIVATE_KEY_FILE.exists() else "")
    result = subprocess.run([str(venv_python("member")), "-c", JWT_KEY_CODE], input=private_pem, capture_output=True,
                            text=True, encoding="utf-8")
    if result.returncode != 0:
        sys.exit("JWT 키 처리 실패(JWT_SIGNING_KEY 형식 확인: ES256 개인 키 PEM)")
    private_pem, public_pem = result.stdout.split("\0")
    TEMP_DIR.mkdir(exist_ok=True)
    if source == "local" and not JWT_PRIVATE_KEY_FILE.exists():
        JWT_PRIVATE_KEY_FILE.write_text(private_pem, encoding="utf-8")
        try:
            JWT_PRIVATE_KEY_FILE.chmod(0o600)
        except OSError:
            pass
    JWT_PUBLIC_KEY_FILE.write_text(public_pem, encoding="utf-8")
    env["JWT_SIGNING_KEY"] = private_pem
    return source


def choose_kakao_mode(requested: str, env: dict[str, str]) -> str:
    """카카오 연동 방식 결정. auto는 REST 키 · 어드민 키가 모두 있으면 real, 아니면 stub."""
    has_keys = bool(env.get("KAKAO_REST_API_KEY")) and bool(env.get("KAKAO_ADMIN_KEY"))
    if requested == "real" and not has_keys:
        sys.exit("--kakao real 이지만 .env에 KAKAO_REST_API_KEY · KAKAO_ADMIN_KEY가 비어 있음")
    return "real" if requested == "real" or (requested == "auto" and has_keys) else "stub"


def service_ports() -> dict[str, str]:
    """각 서비스 run.xml의 SERVER_PORT."""
    ports = {}
    for name in SERVICES:
        root = ET.parse(ROOT / name / ".run" / f"{name}.run.xml").getroot()
        ports[name] = next(e.get("value") for e in root.iter("env") if e.get("name") == "SERVER_PORT")
    return ports


def python_config(name: str, port: str, workdir: Path, script: str, python: Path, envs: dict[str, str]) -> str:
    """로컬 도구용 run.xml 내용을 만듦(IntelliJ 실행 설정 형식, 실행기가 읽는 항목만)."""
    esc = lambda s: s.replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;")  # noqa: E731
    lines = "\n".join(f'      <env name="{k}" value="{esc(v)}" />' for k, v in {"PYTHONUNBUFFERED": "1", "SERVER_PORT": port, **envs}.items())
    return f"""<component name="ProjectRunConfigurationManager">
  <configuration default="false" name="{name}" type="PythonConfigurationType" factoryName="Python">
    <envs>
{lines}
    </envs>
    <option name="SDK_HOME" value="{esc(python.as_posix())}" />
    <option name="WORKING_DIRECTORY" value="{esc(workdir.as_posix())}" />
    <option name="SCRIPT_NAME" value="{esc(script)}" />
    <option name="PARAMETERS" value="" />
    <option name="MODULE_MODE" value="false" />
  </configuration>
</component>
"""


def write_run_configs(env: dict[str, str], kakao_mode: str) -> dict[str, str]:
    """.temp/local-run 아래에 실행 설정 복사본을 만들고 포트 표를 반환함."""
    ports = service_ports()
    stub_port = env.get("KAKAO_STUB_PORT", DEFAULT_STUB_PORT)
    gateway_port = env.get("GATEWAY_PORT", DEFAULT_GATEWAY_PORT)
    if RUN_DIR.exists():
        for old in RUN_DIR.glob("*/.run/*.run.xml"):
            old.unlink()
    for name in SERVICES:
        text = (ROOT / name / ".run" / f"{name}.run.xml").read_text(encoding="utf-8").replace("$PROJECT_DIR$", ROOT.as_posix())
        text = ipv4_service_urls(text)
        if name == "member" and kakao_mode == "stub":  # 카카오 주소만 대역으로 바꿈(코드는 그대로)
            base = f"http://{STUB_HOST}:{stub_port}"
            text = re.sub(r'(name="KAKAO_(?:AUTH|API)_BASE_URL" value=")[^"]*"', lambda m: f'{m.group(1)}{base}"', text)
        _write(RUN_DIR / name / ".run" / f"{name}.run.xml", text)
    member_env = ET.parse(ROOT / "member" / ".run" / "member.run.xml").getroot()
    cors = env.get("CORS_ALLOWED_ORIGINS") or next(e.get("value") for e in member_env.iter("env") if e.get("name") == "CORS_ALLOWED_ORIGINS")
    redirects = next(e.get("value") for e in member_env.iter("env") if e.get("name") == "ALLOWED_REDIRECT_URIS")
    gateway_env = {"GATEWAY_PORT": gateway_port, "APP_ENV": "local", "CORS_ALLOWED_ORIGINS": cors,
                   "JWT_VERIFY_KEY_PATH": JWT_PUBLIC_KEY_FILE.as_posix(),
                   **{f"{n.upper()}_BASE_URL": f"http://127.0.0.1:{p}" for n, p in ports.items()}}
    gateway_dir = LOCAL_TOOLS["local-gateway"]
    _write(RUN_DIR / "local-gateway" / ".run" / "local-gateway.run.xml",
           python_config("local-gateway", gateway_port, gateway_dir, (gateway_dir / "run_gateway.py").as_posix(),
                         venv_python("member"), gateway_env))
    if kakao_mode == "stub":
        stub_dir = LOCAL_TOOLS["local-kakao-stub"]
        stub_env = {"APP_ENV": "local", "KAKAO_STUB_PORT": stub_port, "KAKAO_STUB_HOST": STUB_HOST, "ALLOWED_REDIRECT_URIS": redirects,
                    "KAKAO_STUB_SEED_FILE": (ROOT / "test-data" / "seed" / "01-member.sql").as_posix()}
        _write(RUN_DIR / "local-kakao-stub" / ".run" / "local-kakao-stub.run.xml",
               python_config("local-kakao-stub", stub_port, stub_dir, (stub_dir / "run_stub.py").as_posix(),
                             venv_python("member"), stub_env))
    return {**ports, "local-gateway": gateway_port, **({"local-kakao-stub": stub_port} if kakao_mode == "stub" else {})}


def ipv4_service_urls(run_xml: str) -> str:
    """서비스끼리 부르는 주소(FUNDING · MEMBER · SHARE_BASE_URL)의 localhost를 127.0.0.1로 바꿈.

    Windows에서 localhost는 ::1을 먼저 시도하는데 서비스는 IPv4만 열어 연결 거부까지 약 2초가 걸리므로,
    서비스 간 첫 호출(로그인 · 마무리 카드 저장)이 2초 느려짐. CORS 허용 출처 등 다른 값은 그대로 둠.
    """
    return re.sub(r'(name="(?:FUNDING|MEMBER|SHARE)_BASE_URL" value="http://)localhost(:)', r"\g<1>127.0.0.1\g<2>", run_xml)


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def referenced_names() -> set[str]:
    """서비스 run.xml이 ${이름}으로 읽는 환경변수 이름 전부."""
    names: set[str] = set()
    for name in SERVICES:
        names |= set(ENV_REF.findall((ROOT / name / ".run" / f"{name}.run.xml").read_text(encoding="utf-8")))
    return names


def build_child_env(kakao_mode: str) -> tuple[dict[str, str], dict[str, str]]:
    """run-backend.py에 넘길 환경변수. (자식 환경, 안내용 상태)를 반환함. 값은 상태에 담지 않음."""
    dotenv = read_env_file(ROOT / ".env")
    child = os.environ.copy()
    for name in referenced_names():  # .env 값은 OS 환경변수가 없을 때만 채움(OS 값 우선)
        if not child.get(name) and dotenv.get(name):
            child[name] = dotenv[name]
    created = ensure_generated_secrets(child)
    jwt_source = ensure_jwt_keys(child)
    kakao = choose_kakao_mode(kakao_mode, child)
    if kakao == "stub":  # 대역은 키를 검사하지 않으므로 담당자 키가 있어도 쓰지 않고 표시용 값으로 채움
        child["KAKAO_REST_API_KEY"] = child["KAKAO_ADMIN_KEY"] = STUB_DUMMY_KEY
        child["KAKAO_CLIENT_SECRET"] = ""
    return child, {"kakao": kakao, "jwt": jwt_source, "created_secrets": ",".join(created) or "-"}


def listening(port: str) -> bool:
    import socket

    with socket.socket() as sock:
        sock.settimeout(1)
        return sock.connect_ex(("127.0.0.1", int(port))) == 0


def healthy(url: str) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=2) as reply:
            return reply.status == 200
    except urllib.error.HTTPError as error:
        return error.code < 500 and url.endswith("/v2/user/me")  # 카카오 대역은 토큰 없이 401이면 살아 있는 것
    except (urllib.error.URLError, OSError):
        return False


def endpoints(ports: dict[str, str]) -> dict[str, str]:
    """상태 확인 주소."""
    urls = {name: f"http://127.0.0.1:{port}/health" for name, port in ports.items() if name != "local-kakao-stub"}
    if "local-kakao-stub" in ports:
        urls["local-kakao-stub"] = f"http://{STUB_HOST}:{ports['local-kakao-stub']}/v2/user/me"
    return urls


def cmd_start(args: argparse.Namespace) -> None:
    for label, port in BACKING_PORTS.items():
        if not listening(str(port)):
            print(f"[경고] {label}({port})에 연결되지 않음: docker compose up -d 로 백킹서비스를 먼저 띄우세요")
    child, state = build_child_env(args.kakao)
    stale_stub = RUN_DIR / "local-kakao-stub" / ".run" / "local-kakao-stub.run.xml"
    if state["kakao"] == "real" and stale_stub.exists():  # 이전에 대역으로 띄웠다면 설정을 지우기 전에 중지
        subprocess.run([sys.executable, str(run_backend_script()), "--config-dir", str(RUN_DIR), "--stop", "local-kakao-stub"],
                       capture_output=True)
    ports = write_run_configs(child, state["kakao"])
    print(f"카카오: {'대역(local-kakao-stub)' if state['kakao'] == 'stub' else '진짜 카카오(.env 키 사용)'}"
          f" / JWT 서명 키: {'.env 값' if state['jwt'] == 'env' else '로컬 임시 키(.temp)'}"
          f" / 새로 만든 임시 비밀값: {state['created_secrets']}")
    result = subprocess.run([sys.executable, str(run_backend_script()), "--config-dir", str(RUN_DIR), "--delay", "1"], env=child,
                            capture_output=True, text=True, encoding="utf-8", errors="replace")
    print(result.stdout.strip())
    if result.returncode != 0:
        sys.exit(result.stderr.strip() or "run-backend.py 실패")
    deadline = time.time() + START_WAIT_SECONDS
    pending = endpoints(ports)
    while pending and time.time() < deadline:
        pending = {n: u for n, u in pending.items() if not healthy(u)}
        if pending:
            time.sleep(2)
    if pending:
        sys.exit(f"기동 확인 실패: {', '.join(pending)} (로그: {RUN_DIR / 'logs'})")
    print("모두 기동됨: " + ", ".join(f"{n}={p}" for n, p in ports.items()))
    print(f"화면(3000)은 API 진입 주소를 http://localhost:{ports['local-gateway']} 로 두면 됨. 로그: {RUN_DIR / 'logs'}")


def cmd_stop(_: argparse.Namespace) -> None:
    if not RUN_DIR.exists():
        print("실행 기록이 없음(.temp/local-run). 먼저 start 했는지 확인하세요")
        return
    subprocess.run([sys.executable, str(run_backend_script()), "--config-dir", str(RUN_DIR), "--stop"], check=False)


def cmd_status(_: argparse.Namespace) -> None:
    if not RUN_DIR.exists():
        print("실행 기록이 없음(.temp/local-run)")
        return
    ports = {p.parent.parent.name: next(e.get("value") for e in ET.parse(p).getroot().iter("env") if e.get("name") == "SERVER_PORT")
             for p in sorted(RUN_DIR.glob("*/.run/*.run.xml"))}
    for name, url in endpoints(ports).items():
        print(f"  {name:<18} port={ports[name]:<5} {'UP' if healthy(url) else 'DOWN'}")


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="wishmoa 로컬 통합 실행기", epilog=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    start = sub.add_parser("start", help="서비스 3개 + 프록시 + (대역) 시작")
    start.add_argument("--kakao", choices=("auto", "stub", "real"), default="auto")
    start.set_defaults(func=cmd_start)
    sub.add_parser("stop", help="전부 중지").set_defaults(func=cmd_stop)
    sub.add_parser("status", help="상태 확인").set_defaults(func=cmd_status)
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
