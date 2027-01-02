import pytest
from starlette.websockets import WebSocketDisconnect


def test_websocket_accepts_a_valid_auth_message(client, make_user):
    alice = make_user("alice")
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "auth", "token": alice["token"]})
        assert ws.receive_json() == {"type": "ready"}


def test_websocket_rejects_a_wrong_token(client):
    with pytest.raises(WebSocketDisconnect) as excinfo:
        with client.websocket_connect("/ws") as ws:
            ws.send_json({"type": "auth", "token": "khong-phai-token"})
            ws.receive_text()
    assert excinfo.value.code == 4401


def test_websocket_rejects_a_message_that_is_not_auth(client, make_user):
    alice = make_user("alice")
    with pytest.raises(WebSocketDisconnect) as excinfo:
        with client.websocket_connect("/ws") as ws:
            ws.send_json({"type": "hello", "token": alice["token"]})
            ws.receive_text()
    assert excinfo.value.code == 4401


def test_token_in_the_url_is_not_used(client, make_user):
    alice = make_user("alice")
    with pytest.raises(WebSocketDisconnect) as excinfo:
        with client.websocket_connect(f"/ws?token={alice['token']}") as ws:
            ws.send_json({"type": "ping"})
            ws.receive_text()
    assert excinfo.value.code == 4401
