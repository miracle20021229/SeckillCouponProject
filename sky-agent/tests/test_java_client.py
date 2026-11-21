import httpx
import pytest

from app.clients.java import JavaClient, JavaError, UnknownWriteOutcome


def test_reads_retry_but_get_reminder_never_retries():
    calls = []

    def handler(request):
        calls.append(request)
        raise httpx.ReadTimeout("timeout", request=request)

    client = JavaClient("http://java", transport=httpx.MockTransport(handler))
    with pytest.raises(JavaError):
        client.detail("jwt", 1)
    assert len(calls) == 2
    calls.clear()
    with pytest.raises(UnknownWriteOutcome):
        client.remind("jwt", 1)
    assert len(calls) == 1
    assert calls[0].headers["authentication"] == "jwt"


def test_envelope_and_null_detail():
    client = JavaClient(
        "http://java",
        transport=httpx.MockTransport(
            lambda r: httpx.Response(200, json={"code": 1, "data": None})
        ),
    )
    with pytest.raises(JavaError):
        client.detail("jwt", 1)


@pytest.mark.parametrize("payload", [{"code": 0, "msg": "denied"}, [], {"data": {}}])
def test_invalid_result_rejected(payload):
    client = JavaClient(
        "http://java", transport=httpx.MockTransport(lambda r: httpx.Response(200, json=payload))
    )
    with pytest.raises(JavaError):
        client.history("jwt")


def test_cancel_500_is_unknown_and_not_retried():
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(500)

    client = JavaClient("http://java", transport=httpx.MockTransport(handler))
    with pytest.raises(UnknownWriteOutcome):
        client.cancel("jwt", 10)
    assert len(calls) == 1
