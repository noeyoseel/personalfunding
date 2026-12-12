"""wishmoa 공개 사이트 배포 폴더(deploy/) 만들기 (2026-12-11)

작업용 원본을 고친 뒤 이 스크립트로 deploy/ 사본을 다시 만들고 Netlify에 올림.
원본은 내 컴퓨터에서 바로 열리도록 상대 경로를 쓰고, 사본에서는 배포 주소로만 바꿈.

  원본                                              배포 주소
  branding/landing-wishmoa-v4_20261211.html          /
  prototype-final/index.html                         /prototype/
  prototype-final/flow-script.html                   /prototype/flow-script.html
  branding/share-invite-minji_20261211.html          /i/minji/        (예시 초대 공유 페이지)
  branding/images/, branding/og/, 로고 SVG 2개        /images/, /og/, /
  branding/favicon/ (파비콘, favicon.ico는 / 에도 복사)  /favicon/, /favicon.ico
  branding/wishmoa-demo-example.js                   /wishmoa-demo-example.js (랜딩 · 예시 초대 공용 예시 값)

쓰는 법 (저장소 맨 위에서):
  python docs/plan/design/uiux/branding/build_deploy.py
  npx.cmd -y netlify-cli deploy --prod --dir "docs/plan/design/uiux/branding/deploy" --site <사이트 ID> --no-build
"""
import shutil
from pathlib import Path

BRANDING = Path(__file__).resolve().parent
UIUX = BRANDING.parent
PROTO = UIUX / "prototype-final"
DEPLOY = BRANDING / "deploy"


def build(src: Path, dst: Path, pairs):
    text = src.read_text(encoding="utf-8")
    for old, new in pairs:
        if old not in text:
            raise SystemExit(f"[멈춤] {src.name}에 바꿀 문구가 없음: {old}")
        text = text.replace(old, new)
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(text.encode("utf-8"))  # 줄바꿈은 원본 그대로
    print(f"만듦  {dst.relative_to(DEPLOY).as_posix():40s} <- {src.name}")


def main():
    build(BRANDING / "landing-wishmoa-v4_20261211.html", DEPLOY / "index.html", [
        ("../prototype-final/index.html?demo=invite#s15", "/prototype/?demo=invite#s15"),
        ("../prototype-final/flow-script.html", "/prototype/flow-script.html"),
        ('"../prototype-final/index.html"', '"/prototype/"'),
    ])
    build(PROTO / "index.html", DEPLOY / "prototype" / "index.html", [
        ("../branding/", "../"),
    ])
    build(PROTO / "flow-script.html", DEPLOY / "prototype" / "flow-script.html", [
        ("../branding/landing-wishmoa-v4_20261211.html", "/"),
        ("../branding/", "../"),
    ])
    build(BRANDING / "share-invite-minji_20261211.html", DEPLOY / "i" / "minji" / "index.html", [
        ('src="images/', 'src="/images/'),
        ('src="wishmoa-logoA_20261211.svg"', 'src="/wishmoa-logoA_20261211.svg"'),
        ("../prototype-final/index.html", "/prototype/"),
        ('href="favicon/', 'href="/favicon/'),
    ])
    for folder in ("images", "og", "favicon"):
        out = DEPLOY / folder
        if out.exists():
            shutil.rmtree(out)
        shutil.copytree(BRANDING / folder, out)
        print(f"복사  {folder}/ ({len(list(out.iterdir()))}개)")
    for svg in ("wishmoa-logoA_20261211.svg", "wishmoa-logoA-white_20261211.svg", "wishmoa-demo-example.js"):
        shutil.copy2(BRANDING / svg, DEPLOY / svg)
    shutil.copy2(BRANDING / "favicon" / "favicon.ico", DEPLOY / "favicon.ico")   # 브라우저가 기본으로 찾는 /favicon.ico
    print("끝. deploy/ 폴더를 올리면 됨")


if __name__ == "__main__":
    main()
