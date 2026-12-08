# matchsim

A stock exchange matching engine with a live order book, a React trading interface, and a machine learning baseline on real limit order book data.

**Live demo:** https://YOUR-APP.vercel.app
**API docs:** https://YOUR-API.onrender.com/docs

> The free hosting tier sleeps after 15 minutes without traffic. The first visit can take 30 to 60 seconds.

## Features

- Limit, market, and cancel orders with price-time priority
- Partial fills and resting orders
- Live order book, trade tape, and market stats over WebSockets
- Price chart, cumulative depth chart, and an order status table
- Unfilled quantity from market orders is discarded, as on a real exchange

## Architecture

```
Browser (React + TypeScript, Vercel)
   │  HTTP: place and cancel orders      WebSocket: live book and trades
   ▼                                              ▲
FastAPI server (Render) ──────────────────────────┘
   │
   ▼
OrderBook (engine/order_book.py)
   price-time priority · integer prices · cancel by order ID
```

## Design decisions

- **Integer prices.** Prices are whole ticks, so matching never suffers floating-point rounding.
- **Price-time priority.** Each price level is a FIFO queue, and a heap tracks the best bid and ask. Cancelling scans only one queue.
- **Trades execute at the resting order's price,** as on real exchanges.
- **Ordered updates.** An async lock wraps each order and its broadcast, so the book can't change mid-match and clients receive updates in order.

## Tests

Run the suite from the project root:

```bash
python -m pytest tests -v
```

**20 tests:**

- **15 engine tests:** empty book, resting orders, crossing at the resting price, price priority, time priority, partial fills, limit price respected, market remainder discarded, cancellation, cancellation preserving priority of other orders, input validation, duplicate IDs, and a randomized test that checks 2,000 random orders never cross the book and conserve quantity.
- **5 API tests:** order placement, crossing trades, cancellation, validation, and the WebSocket snapshot followed by live updates.

## Running locally

Backend:

```bash
python -m pip install -r requirements.txt
python -m uvicorn api.main:app --reload --port 8000
```

Frontend:

```bash
cd frontend
npm install
npm run dev
```

Then open http://localhost:5173.

## Performance

Single-core throughput: **[FILL IN] orders/sec** on [CPU model], measured with `python bench.py`.

## Machine learning: FI-2010 baseline

An offline experiment on the [FI-2010](https://etsin.fairdata.fi/dataset/73eb48d7-4dbc-4a10-a52a-da745b47a649) limit order book benchmark. A three-layer MLP predicts mid-price movement 10 events ahead.

Results for fold 1, horizon 10, on the test set of 38,397 samples (single run):

| Metric | Value |
|---|---|
| Accuracy | 0.425 |
| Macro-F1 | 0.410 |

The model sees one order book snapshot at a time, with no history, which limits accuracy. Windowed sequence models are the next step. The model is not yet connected to the matching engine.

To reproduce:

```bash
python ml/prepare_fi2010.py --fold 1 --horizon 10
python ml/train_mlp.py --fold 1 --horizon 10
```

The dataset is not included in this repository.

## Limitations

- **In-memory state:** orders are lost when the server restarts.
- **No authentication:** anyone can cancel any order by ID.
- **Single process:** the order book lives in one server's memory, so the design doesn't scale to multiple servers.
- **Order history is browser-only:** a page refresh clears it.
- **ML not connected:** the model is a separate experiment.

## Project structure

```
matchsim/
├── engine/          order book and matching logic
├── api/             FastAPI HTTP and WebSocket server
├── tests/           pytest suite
├── ml/              FI-2010 data preparation and MLP training
├── frontend/        React + TypeScript interface (Vite)
├── bench.py         throughput benchmark
└── requirements.txt
```