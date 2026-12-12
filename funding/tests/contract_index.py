"""설계 계약(test/design-contract/funding/*.spec.ts)의 it 목록을 번호로 뽑고 시험의 계약 표시와 대조하는 도구.

사용: python -m tests.contract_index [--table]  (--table이면 마크다운 대응표를 출력함)
시험 docstring의 "계약: 파일이름#번호, ..." 표시를 읽어 각 it가 어떤 시험으로 검증되는지 찾음.
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC_DIR = ROOT / "test" / "design-contract" / "funding"
TESTS_DIR = Path(__file__).resolve().parent
EXCLUDED_SPEC = "주인공몫채우기"  # FUND-080(주인공 몫 채우기)은 이번 범위에서 제외됨
_IT = re.compile(r"^\s*(?:it|test)\(\s*(['\"`])(.+?)\1\s*,", re.MULTILINE)
_MARK = re.compile(r"계약:\s*([^\n\"]+)")
_REF = re.compile(r"([가-힣A-Za-z0-9_]+)#(\d+)")


def spec_items() -> dict[str, list[str]]:
    """파일 이름(확장자 없음) → it 제목 목록(파일 안 순서)."""
    result: dict[str, list[str]] = {}
    for path in sorted(SPEC_DIR.glob("*.spec.ts")):
        name = path.name.removesuffix(".spec.ts")
        if name == EXCLUDED_SPEC:
            continue
        result[name] = [m.group(2) for m in _IT.finditer(path.read_text(encoding="utf-8"))]
    return result


def test_marks() -> dict[tuple[str, int], list[str]]:
    """(파일 이름, 번호) → 그 it를 검증하는 시험 이름 목록."""
    marks: dict[tuple[str, int], list[str]] = {}
    for path in sorted(TESTS_DIR.glob("test_*.py")):
        text = path.read_text(encoding="utf-8")
        for block in re.split(r"\n(?=\s*def test_)", text):
            head = re.match(r"\s*def (test_\w+)", block)
            if not head:
                continue
            for mark in _MARK.finditer(block):
                for spec, number in _REF.findall(mark.group(1)):
                    marks.setdefault((spec, int(number)), []).append(f"{path.name}::{head.group(1)}")
    return marks


def main() -> int:
    """대응표를 출력하고 빠진 it 수를 종료 코드로 돌려줌(0이면 전부 대응)."""
    items, marks = spec_items(), test_marks()
    total = covered = 0
    for spec, titles in items.items():
        for number, title in enumerate(titles, start=1):
            total += 1
            tests = marks.get((spec, number), [])
            covered += bool(tests)
            if "--table" in sys.argv:
                print(f"| {spec}#{number} | {title.replace('|', '/')} | {', '.join(tests) or '(없음)'} |")
            elif not tests:
                print(f"빠짐: {spec}#{number} {title}")
    print(f"it {total}개 중 대응 {covered}개", file=sys.stderr)
    return 0 if covered == total else 1


if __name__ == "__main__":
    sys.exit(main())
