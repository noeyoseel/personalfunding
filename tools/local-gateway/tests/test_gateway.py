import json

from local_gateway.gateway import Gateway, GatewayResponse, UpstreamError
from tests.conftest import MEMBER_ID, WEB_ORIGIN, make_settings, make_token, request

OTHER_MEMBER_ID = "00000000-0000-0000-0001-000000000999"


def authed(keys, **extra) -> dict:
    return {"Authorization": f"Bearer {make_token(keys[0])}", **extra}


def test_valid_jwt_is_routed_with_member_id_header(gateway, upstream, keys):
    response = gateway.handle(request("GET", "/api/v1/fundings/abc", authed(keys), query="a=1"))
    assert response.status == 200
    call = upstream.calls[0]
    assert call.base_url == "http://f" and call.path_and_query == "/api/v1/fundings/abc?a=1"
    assert call.headers["X-Member-Id"] == MEMBER_ID
    assert not any(k.lower() == "authorization" for k in call.headers)  # 서비스는 X-Member-Id만 신뢰함


def test_list_my_fundings_get_is_forwarded_with_member_id(gateway, upstream, keys):
    """D-09: GET /api/v1/fundings(목록)는 같은 경로의 POST와 함께 funding으로 전달되고 X-Member-Id가 붙음."""
    response = gateway.handle(request("GET", "/api/v1/fundings", authed(keys)))
    assert response.status == 200
    call = upstream.calls[0]
    assert (call.base_url, call.method, call.path_and_query) == ("http://f", "GET", "/api/v1/fundings")
    assert call.headers["X-Member-Id"] == MEMBER_ID


def test_list_my_fundings_without_token_is_401(gateway, upstream):
    response = gateway.handle(request("GET", "/api/v1/fundings"))
    assert response.status == 401 and json.loads(response.body)["code"] == "UNAUTHORIZED"
    assert upstream.calls == []


def test_forged_member_id_is_overwritten(gateway, upstream, keys):
    gateway.handle(request("GET", "/api/v1/fundings/abc", authed(keys, **{"x-member-id": OTHER_MEMBER_ID})))
    headers = upstream.calls[0].headers
    assert [v for k, v in headers.items() if k.lower() == "x-member-id"] == [MEMBER_ID]


def test_forged_member_id_is_dropped_on_public_route(gateway, upstream):
    gateway.handle(request("GET", "/api/v1/invitations/tok", {"X-Member-Id": OTHER_MEMBER_ID}))
    assert not any(k.lower() == "x-member-id" for k in upstream.calls[0].headers)


def test_forged_internal_token_is_dropped(gateway, upstream, keys):
    gateway.handle(request("GET", "/api/v1/fundings/abc", authed(keys, **{"X-Internal-Token": "x", "X-Operator-Id": "y"})))
    names = {k.lower() for k in upstream.calls[0].headers}
    assert "x-internal-token" not in names and "x-operator-id" not in names


def test_forged_forwarded_for_is_replaced_by_socket_address(gateway, upstream):
    gateway.handle(request("GET", "/api/v1/invitations/tok", {"X-Forwarded-For": "6.6.6.6"}, client_ip="10.1.1.1"))
    assert upstream.calls[0].headers["X-Forwarded-For"] == "10.1.1.1"


def test_protected_route_without_token_is_401_and_not_forwarded(gateway, upstream):
    response = gateway.handle(request("GET", "/api/v1/fundings/abc"))
    assert response.status == 401 and json.loads(response.body)["code"] == "UNAUTHORIZED"
    assert upstream.calls == []


def test_protected_route_with_forged_member_id_only_is_401(gateway, upstream):
    response = gateway.handle(request("GET", "/api/v1/fundings/abc", {"X-Member-Id": MEMBER_ID}))
    assert response.status == 401 and upstream.calls == []


def test_expired_token_is_401(gateway, keys):
    headers = {"Authorization": f"Bearer {make_token(keys[0], expires_in=-5)}"}
    assert gateway.handle(request("DELETE", "/api/v1/members/me", headers)).status == 401


def test_public_routes_need_no_token(gateway, upstream):
    assert gateway.handle(request("POST", "/api/v1/members/auth/kakao", body=b"{}")).status == 200
    assert gateway.handle(request("GET", "/api/v1/invitations/tok")).status == 200
    assert gateway.handle(request("GET", "/api/v1/share/previews/tok")).status == 200
    assert [c.base_url for c in upstream.calls] == ["http://m", "http://f", "http://s"]


def test_internal_and_unknown_paths_are_404(gateway, upstream):
    for path in ("/internal/v1/fundings/active", "/api/v1/nothing", "/"):
        assert gateway.handle(request("GET", path)).status == 404
    assert upstream.calls == []


def test_health_is_answered_by_gateway(gateway, upstream):
    assert gateway.handle(request("GET", "/health")).status == 200 and upstream.calls == []


def test_receiver_route_is_rate_limited_per_ip_and_path(gateway, upstream):
    path = "/api/v1/invitations/tok/receiver"
    assert [gateway.handle(request("GET", path)).status for _ in range(10)] == [200] * 10
    blocked = gateway.handle(request("GET", path))
    assert blocked.status == 429 and json.loads(blocked.body)["code"] == "TOO_MANY_REQUESTS"
    assert any(k == "Retry-After" for k, _ in blocked.headers)
    assert len(upstream.calls) == 10  # 막힌 요청은 서비스까지 가지 않음
    assert gateway.handle(request("GET", path, client_ip="10.0.0.2")).status == 200  # 다른 IP는 영향 없음


def test_rate_limit_can_be_turned_off(keys, upstream):
    gateway = Gateway(make_settings(keys[1], rate_limit_enabled=False), upstream)
    assert all(gateway.handle(request("GET", "/api/v1/invitations/tok/receiver")).status == 200 for _ in range(15))


def test_oversized_body_is_413(gateway, upstream, keys):
    response = gateway.handle(request("POST", "/api/v1/share/photos", authed(keys), body=b"x" * 2048))
    assert response.status == 413 and upstream.calls == []


def test_upstream_failure_maps_to_502_and_504(keys):
    def unreachable(call):
        raise UpstreamError(timeout=False)

    def slow(call):
        raise UpstreamError(timeout=True)

    assert Gateway(make_settings(keys[1]), unreachable).handle(request("GET", "/api/v1/invitations/t")).status == 502
    assert Gateway(make_settings(keys[1]), slow).handle(request("GET", "/api/v1/invitations/t")).status == 504


def test_cors_headers_only_for_allowed_origin_and_upstream_cors_removed(gateway):
    ok = gateway.handle(request("GET", "/api/v1/invitations/t", {"Origin": WEB_ORIGIN}))
    values = [v for k, v in ok.headers if k == "Access-Control-Allow-Origin"]
    assert values == [WEB_ORIGIN]  # 서비스가 붙인 * 는 지워지고 프록시 값만 남음
    other = gateway.handle(request("GET", "/api/v1/invitations/t", {"Origin": "http://evil.example"}))
    assert not any(k.lower().startswith("access-control-") for k, _ in other.headers)
    assert not any(k.lower() == "server" for k, _ in other.headers)


def test_preflight_allowed_and_denied(gateway, upstream):
    ok = gateway.handle(request("OPTIONS", "/api/v1/fundings", {"Origin": WEB_ORIGIN,
                                                                "Access-Control-Request-Headers": "authorization,content-type"}))
    headers = dict(ok.headers)
    assert ok.status == 204 and headers["Access-Control-Max-Age"] == "7200"
    assert headers["Access-Control-Allow-Headers"] == "authorization,content-type"
    assert gateway.handle(request("OPTIONS", "/api/v1/fundings", {"Origin": "http://evil.example"})).status == 403
    assert upstream.calls == []


def test_upstream_response_is_passed_through(gateway, upstream, keys):
    upstream.response = GatewayResponse(201, [("Content-Type", "application/json"), ("Cache-Control", "no-store")], b'{"a":1}')
    response = gateway.handle(request("POST", "/api/v1/fundings", authed(keys), body=b"{}"))
    assert response.status == 201 and response.body == b'{"a":1}'
    assert ("Cache-Control", "no-store") in response.headers
