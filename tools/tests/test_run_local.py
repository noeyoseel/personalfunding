"""run-local.py가 만드는 실행 설정 복사본 변환 확인."""
import importlib.util
from pathlib import Path

_SPEC = importlib.util.spec_from_file_location("run_local", Path(__file__).resolve().parents[1] / "run-local.py")
run_local = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(run_local)


def test_service_urls_use_ipv4_loopback_but_other_values_are_kept():
    xml = ('<env name="FUNDING_BASE_URL" value="http://localhost:8082" />\n'
           '<env name="CORS_ALLOWED_ORIGINS" value="http://localhost:3000" />\n'
           '<env name="DB_DSN" value="postgresql://u@localhost:5432/db" />')
    out = run_local.ipv4_service_urls(xml)
    assert 'FUNDING_BASE_URL" value="http://127.0.0.1:8082"' in out
    assert 'CORS_ALLOWED_ORIGINS" value="http://localhost:3000"' in out and "u@localhost:5432" in out
