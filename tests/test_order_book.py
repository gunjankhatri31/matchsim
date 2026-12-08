import random

import pytest

from engine.order_book import BUY, SELL, OrderBook


def test_empty_book_has_no_best_prices():
    book = OrderBook()
    assert book.best_bid() is None
    assert book.best_ask() is None


def test_non_crossing_limit_order_rests_without_trading():
    book = OrderBook()
    trades = book.submit_limit(1, BUY, 100, 10)
    assert trades == []
    assert book.best_bid() == 100
    assert book.best_ask() is None


def test_crossing_order_trades_at_resting_price():
    book = OrderBook()
    book.submit_limit(1, SELL, 99, 5)
    trades = book.submit_limit(2, BUY, 101, 5)
    assert len(trades) == 1
    assert trades[0].price == 99  # the resting order's price, not the incoming one
    assert trades[0].quantity == 5
    assert trades[0].buy_order_id == 2
    assert trades[0].sell_order_id == 1
    assert book.best_ask() is None


def test_better_price_fills_first():
    book = OrderBook()
    book.submit_limit(1, SELL, 101, 5)
    book.submit_limit(2, SELL, 100, 5)
    trades = book.submit_market(3, BUY, 3)
    assert [t.price for t in trades] == [100]


def test_earlier_order_at_same_price_fills_first():
    book = OrderBook()
    book.submit_limit(1, SELL, 100, 5)
    book.submit_limit(2, SELL, 100, 5)
    trades = book.submit_market(3, BUY, 5)
    assert [t.sell_order_id for t in trades] == [1]
    trades = book.submit_market(4, BUY, 5)
    assert [t.sell_order_id for t in trades] == [2]


def test_partial_fill_leaves_remainder_resting():
    book = OrderBook()
    book.submit_limit(1, SELL, 100, 10)
    trades = book.submit_limit(2, BUY, 100, 4)
    assert trades[0].quantity == 4
    assert book.depth() == {"bids": [], "asks": [(100, 6)]}


def test_unfilled_remainder_of_incoming_limit_order_rests():
    book = OrderBook()
    book.submit_limit(1, SELL, 100, 4)
    trades = book.submit_limit(2, BUY, 100, 10)
    assert sum(t.quantity for t in trades) == 4
    assert book.depth() == {"bids": [(100, 6)], "asks": []}


def test_limit_price_is_respected():
    book = OrderBook()
    book.submit_limit(1, SELL, 101, 10)
    trades = book.submit_limit(2, BUY, 100, 10)
    assert trades == []
    assert book.best_bid() == 100
    assert book.best_ask() == 101


def test_market_order_remainder_is_discarded():
    book = OrderBook()
    book.submit_limit(1, SELL, 100, 4)
    trades = book.submit_market(2, BUY, 10)
    assert sum(t.quantity for t in trades) == 4
    assert book.best_bid() is None
    assert book.best_ask() is None


def test_cancel_removes_resting_order():
    book = OrderBook()
    book.submit_limit(1, BUY, 100, 10)
    assert book.cancel(1) is True
    assert book.best_bid() is None
    assert book.cancel(1) is False


def test_cancel_keeps_priority_of_other_orders():
    book = OrderBook()
    for oid in (1, 2, 3):
        book.submit_limit(oid, SELL, 100, 5)
    book.cancel(2)
    trades = book.submit_market(4, BUY, 10)
    assert [t.sell_order_id for t in trades] == [1, 3]


@pytest.mark.parametrize("quantity", [0, -5])
def test_non_positive_quantity_is_rejected(quantity):
    with pytest.raises(ValueError):
        OrderBook().submit_limit(1, BUY, 100, quantity)


def test_duplicate_resting_order_id_is_rejected():
    book = OrderBook()
    book.submit_limit(1, BUY, 100, 10)
    with pytest.raises(ValueError):
        book.submit_limit(1, BUY, 99, 10)


def test_random_activity_never_crosses_and_conserves_quantity():
    rng = random.Random(42)
    book = OrderBook()
    submitted = {BUY: 0, SELL: 0}
    traded = 0
    for oid in range(1, 2001):
        side = rng.choice([BUY, SELL])
        quantity = rng.randint(1, 20)
        price = rng.randint(95, 105)
        trades = book.submit_limit(oid, side, price, quantity)
        submitted[side] += quantity
        traded += sum(t.quantity for t in trades)
        bid, ask = book.best_bid(), book.best_ask()
        if bid is not None and ask is not None:
            assert bid < ask, "book is crossed"
    depth = book.depth(levels=10_000)
    assert submitted[BUY] - traded == sum(q for _, q in depth["bids"])
    assert submitted[SELL] - traded == sum(q for _, q in depth["asks"])