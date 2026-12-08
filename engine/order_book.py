"""Limit order book with price-time priority.

Prices and quantities are integers, so matching is exact (no float rounding).
Better prices fill first. Orders at the same price fill in arrival order (FIFO).
"""
import heapq
from collections import deque
from dataclasses import dataclass

BUY = "buy"
SELL = "sell"


@dataclass(eq=False)  # compare orders by identity so deque.remove() finds the exact order
class Order:
    order_id: int
    side: str
    price: int | None  # None for market orders, which never rest in the book
    quantity: int


@dataclass(frozen=True)
class Trade:
    buy_order_id: int
    sell_order_id: int
    price: int  # always the resting (passive) order's price
    quantity: int


class _BookSide:
    """One side of the book: a FIFO queue per price, plus a heap to find the best price."""

    def __init__(self, is_bid):
        self.is_bid = is_bid
        self.levels = {}  # price -> deque of Order, oldest first
        self._heap = []  # prices, negated for bids so the best (highest) price is on top

    def _heap_key(self, price):
        return -price if self.is_bid else price

    def add(self, order):
        queue = self.levels.get(order.price)
        if queue is None:
            queue = self.levels[order.price] = deque()
            heapq.heappush(self._heap, self._heap_key(order.price))
        queue.append(order)

    def best_price(self):
        # Levels emptied by fills or cancels are removed lazily, when they reach the top.
        while self._heap:
            price = -self._heap[0] if self.is_bid else self._heap[0]
            if self.levels.get(price):
                return price
            heapq.heappop(self._heap)
            self.levels.pop(price, None)
        return None

    def prices_in_order(self):
        prices = [p for p, queue in self.levels.items() if queue]
        return sorted(prices, reverse=self.is_bid)


class OrderBook:
    def __init__(self):
        self._bids = _BookSide(is_bid=True)
        self._asks = _BookSide(is_bid=False)
        self._resting = {}  # order_id -> Order, for orders still in the book

    def submit_limit(self, order_id, side, price, quantity):
        """Match against the opposite side, then rest any unfilled quantity. Returns trades."""
        self._check_new_order(side, quantity, price)
        if order_id in self._resting:
            raise ValueError(f"order {order_id} is already resting in the book")
        taker = Order(order_id, side, price, quantity)
        trades = self._match(taker, limit_price=price)
        if taker.quantity > 0:
            self._side_for(side).add(taker)
            self._resting[order_id] = taker
        return trades

    def submit_market(self, order_id, side, quantity):
        """Fill against the best available prices. Any unfilled quantity is discarded."""
        self._check_new_order(side, quantity, price=None)
        taker = Order(order_id, side, None, quantity)
        return self._match(taker, limit_price=None)

    def cancel(self, order_id):
        order = self._resting.pop(order_id, None)
        if order is None:
            return False
        self._side_for(order.side).levels[order.price].remove(order)
        return True

    def best_bid(self):
        return self._bids.best_price()

    def best_ask(self):
        return self._asks.best_price()

    def depth(self, levels=10):
        """Total resting quantity per price, best prices first."""
        return {
            "bids": self._aggregate(self._bids, levels),
            "asks": self._aggregate(self._asks, levels),
        }

    def _side_for(self, side):
        return self._bids if side == BUY else self._asks

    def _match(self, taker, limit_price):
        trades = []
        opposite = self._asks if taker.side == BUY else self._bids
        while taker.quantity > 0:
            best = opposite.best_price()
            if best is None:
                break
            if limit_price is not None:
                if taker.side == BUY and best > limit_price:
                    break
                if taker.side == SELL and best < limit_price:
                    break
            queue = opposite.levels[best]
            maker = queue[0]
            fill = min(taker.quantity, maker.quantity)
            taker.quantity -= fill
            maker.quantity -= fill
            if taker.side == BUY:
                trades.append(Trade(taker.order_id, maker.order_id, best, fill))
            else:
                trades.append(Trade(maker.order_id, taker.order_id, best, fill))
            if maker.quantity == 0:
                queue.popleft()
                del self._resting[maker.order_id]
        return trades

    @staticmethod
    def _aggregate(side, levels):
        result = []
        for price in side.prices_in_order()[:levels]:
            total = sum(o.quantity for o in side.levels[price])
            result.append((price, total))
        return result

    @staticmethod
    def _check_new_order(side, quantity, price):
        if side not in (BUY, SELL):
            raise ValueError(f"side must be 'buy' or 'sell', not {side!r}")
        if not isinstance(quantity, int) or quantity <= 0:
            raise ValueError("quantity must be a positive integer")
        if price is not None and (not isinstance(price, int) or price <= 0):
            raise ValueError("price must be a positive integer")