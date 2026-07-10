from xms_dns._http_log import _redact_form_body, format_request, format_response


def test_redact_form_body_masks_password():
    body = "Login=admin%23example.test&Passwd=secret&conexion=siempre"
    redacted = _redact_form_body(body)
    assert "Passwd=" in redacted
    assert "secret" not in redacted
    assert "***" in redacted or "%2A%2A%2A" in redacted


def test_format_request_includes_method_and_url():
    import httpx

    request = httpx.Request("GET", "https://xms.test/cgi-bin/xms3.cgi?Operacion=Dominios")
    formatted = format_request(request)
    assert ">>> GET https://xms.test/cgi-bin/xms3.cgi?Operacion=Dominios" in formatted


def test_format_response_includes_status_and_body():
    import httpx

    request = httpx.Request("GET", "https://xms.test/cgi-bin/xms3.cgi")
    response = httpx.Response(200, text="<html>ok</html>", request=request)
    formatted = format_response(response)
    assert "<<< 200 GET https://xms.test/cgi-bin/xms3.cgi" in formatted
    assert "<html>ok</html>" in formatted
