<div align="center">

# matchsim

### A matching engine simulator with a live order book

Price-time priority matching, real-time WebSocket updates, randomized invariant tests, and a deployed frontend and API.

**[Live demo](https://matchsim-zeta.vercel.app)** · **[API docs](https://matchsim-api.onrender.com/docs)** · **[Run it locally](#run-it-locally)**

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)
![PyTorch](https://img.shields.io/badge/PyTorch-EE4C2C?logo=pytorch&logoColor=white)
![Tests](https://img.shields.io/badge/tests-20%20passing-brightgreen)

</div>

> The API runs on a free host that sleeps after 15 minutes without traffic. The first visit can take 30 to 60 seconds. Orders are stored in memory, so the book resets when the server restarts.

---

## Overview

matchsim simulates how a stock exchange pairs buyers and sellers. Orders arrive, the engine matches them by price and then by arrival time, and every change is pushed to connected browsers in real time.

The goal was to build the core matching logic from scratch, test it thoroughly, and deploy it as a working system. matchsim is a simulator, not a real exchange.

![matchsim trading interface](docs/screenshot.png)

---

## What this project demonstrates

| Area | Where it shows up |
|---|---|
| Data structures | FIFO queue per price level, a heap for the best price, and a dictionary for resting orders by ID |
| Correctness | 20 automated tests, including randomized checks that the book never crosses and quantity is conserved |
| Concurrency | An async lock makes each order atomic and keeps broadcasts in order |
| Real-time systems | A WebSocket feed that sends a snapshot on connect, then live updates |
| Full-stack delivery | FastAPI backend, React and TypeScript frontend, deployed on Render and Vercel |
| ML evaluation | An MLP baseline on the FI-2010 benchmark, judged by macro-F1 against a majority-class baseline |

---

## How it works

```mermaid
flowchart LR
    UI["React frontend<br/>(Vercel)"] -- "POST /orders<br/>DELETE /orders/id" --> API["FastAPI server<br/>(Render)"]
    API -- "WebSocket: book and trades" --> UI
    API --> LOCK["asyncio lock"]
    LOCK --> BOOK["OrderBook<br/>price-time priority"]
```

An order arrives over HTTP. The server takes a lock, so only one order is processed at a time. The engine matches the order against the opposite side of the book, records any trades, and broadcasts the new state to every connected client.

---

## Engineering decisions

| Decision | Reason | Trade-off |
|---|---|---|
| Integer prices (ticks) | Matching is exact, with no floating-point drift | Clients convert prices to ticks |
| FIFO queue per price level | Enforces time priority directly | Cancelling scans only the queue at that price |
| Heap for the best bid and ask | Finds the best price without scanning every level | Empty levels are removed lazily |
| Trades at the resting order's price | Matches exchange convention | An aggressive order can get a better price than it asked for |
| Lock around each order and its broadcast | Orders are atomic, and clients see updates in order | A slow client can delay matching |
| Full book snapshot in each update | Clients can't drift out of sync | More data per message than a delta would send |
| In-memory state | Simple, fast, and easy to test | Orders are lost on restart |

### Matching rules

- **Priority:** better prices fill first. At the same price, earlier orders fill first.
- **Limit orders:** match at their limit price or better. Any unfilled quantity rests in the book.
- **Market orders:** match at the best available prices. Any unfilled quantity is discarded.
- **Cancellation:** removes a resting order by ID. Returns `404` if the order has already filled or been cancelled.
- **Validation:** prices and quantities must be positive whole numbers.

---

## Verification

```bash
python -m pytest tests -v
```

| Suite | Tests | What it checks |
|---|---|---|
| Engine | 15 | Price and time priority, partial fills, cancellation, limit and market rules, validation, duplicate IDs, and a randomized test over 2,000 orders |
| API | 5 | Placing and cancelling orders, crossing trades, validation, and the WebSocket snapshot followed by live updates |

**Throughput:** `python bench.py` submits 200,000 random limit orders to one order book.

- **Result:** **568,746 orders/sec** on one core (Intel Core i7-1250U, Python 3.13.3)
- **Scope:** this measures matching logic only. It excludes HTTP and WebSocket overhead.

---

## Machine learning experiment

This is a separate offline experiment on the [FI-2010](https://etsin.fairdata.fi/dataset/73eb48d7-4dbc-4a10-a52a-da745b47a649) limit order book benchmark. It is not connected to the matching engine.

**Task:** predict whether the mid-price will move upward, stay stationary, or move downward 10 events ahead. Each sample has 144 features from the order book.

**Setup:** fold 1, horizon 10. The training data has 39,512 samples. Its last 20% is held out for validation, as in the FI-2010 papers. The test set has 38,397 samples.

**Model:** a 144 → 128 → 64 → 3 MLP with dropout, trained with class-weighted cross-entropy and early stopping on validation macro-F1.

| Model | Macro-F1 | Accuracy |
|---|---|---|
| Majority-class baseline (always "stationary") | 0.248 | 0.591 |
| **MLP (this project)** | **0.410** | 0.425 |

Stationary is the majority class, making up 59% of the test set. Class weighting trades some accuracy for much better results on the rarer upward and downward classes, which