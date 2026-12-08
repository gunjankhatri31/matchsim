import pytest
from fastapi.testclient import TestClient

import api.main as main
from engine.order_book import OrderBook


@pytest.fixture
def client():
    main.book = OrderBook()  # fresh book for every test
    main.recent_trades.clear()
    with TestClient(main.app) as c:
        yield c


def test_limit_order_rests_and_shows_in_book(client):
    r = client.post("/orders", json={"side": "buy", "price": 100, "quantity": 10})
    assert r.status_code == 201
    book = client.get("/book").json()
    assert book["best_bid"] == 100
    assert book["bids"] == [[100, 10]]


def test_crossing_order_returns_trade(client):
    client.post("/orders", json={"side": "sell", "price": 99, "quantity": 5})
    r = client.post("/orders", json={"side": "buy", "price": 101, "quantity": 5})
    trades = r.json()["trades"]
    assert len(trades) == 1
    assert trades[0]["price"] == 99
    assert client.get("/trades").json()[-1]["quantity"] == 5


def test_cancel_removes_order(client):
    order_id = client.post("/orders", json={"side": "buy", "price": 100, "quantity": 10}).json()["order_id"]
    assert client.delete(f"/orders/{order_id}").status_code == 200
    assert client.get("/book").json()["best_bid"] is None
    assert client.delete(f"/orders/{order_id}").status_code == 404


def test_limit_order_without_price_is_rejected(client):
    r = client.post("/orders", json={"side": "buy", "quantity": 10})
    assert r.status_code == 422


def test_websocket_sends_snapshot_then_update(client):
    with client.websocket_connect("/ws") as ws:
        assert ws.receive_json()["type"] == "snapshot"
        client.post("/orders", json={"side": "buy", "price": 100, "quantity": 10})
        update = ws.receive_json()
        assert update["type"] == "update"
        assert update["book"]["best_bid"] == 100