"""Measure single-core throughput of the matching engine.

Run from the matchsim folder:
    python bench.py
"""
import random
import time

from engine.order_book import BUY, SELL, OrderBook

N = 200_000
rng = random.Random(0)
orders = [
    (i, rng.choice([BUY, SELL]), rng.randint(9_000, 11_000), rng.randint(1, 50))
    for i in range(1, N + 1)
]

book = OrderBook()
trades = 0
start = time.perf_counter()
for order_id, side, price, qty in orders:
    trades += len(book.submit_limit(order_id, side, price, qty))
elapsed = time.perf_counter() - start

print(f"{N:,} orders in {elapsed:.2f}s -> {N / elapsed:,.0f} orders/sec")
print(f"{trades:,} trades generated")