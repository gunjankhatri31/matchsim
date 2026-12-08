"""HTTP and WebSocket API for the matching engine.

Run from the matchsim folder:
    python -m uvicorn api.main:app --reload --port 8000

Interactive docs: http://localhost:8000/docs
"""
import asyncio
import os
from collections import deque
from dataclasses import asdict
from itertools import count
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from engine.order_book import OrderBook

app = FastAPI(title="matchsim")
# Comma-separated list of frontend URLs allowed to call the API.
ALLOWED_ORIGINS = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:5173").split(",")]
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)

# One order book shared by every request. The lock makes each order
# atomic, so two requests can't interleave inside the matching logic.
book = OrderBook()
lock = asyncio.Lock()
next_order_id = count(1)
recent_trades = deque(maxlen=100)
clients = set()


class OrderIn(BaseModel):
    side: Literal["buy", "sell"]
    type: Literal["limit", "market"] = "limit"
    price: int | None = Field(default=None, gt=0, description="Integer price, required for limit orders")
    quantity: int = Field(gt=0)


def snapshot(levels=10):
    return {"best_bid": book.best_bid(), "best_ask": book.best_ask(), **book.depth(levels)}


def trades_to_dicts(trades):
    return [asdict(t) for t in trades]


async def broadcast(trades):
    message = {"type": "update", "book": snapshot(), "trades": trades_to_dicts(trades)}
    for ws in list(clients):
        try:
            await ws.send_json(message)
        except Exception:
            clients.discard(ws)


@app.post("/orders", status_code=201)
async def place_order(order: OrderIn):
    if order.type == "limit" and order.price is None:
        raise HTTPException(status_code=422, detail="limit orders need a price")
    async with lock:
        order_id = next(next_order_id)
        try:
            if order.type == "limit":
                trades = book.submit_limit(order_id, order.side, order.price, order.quantity)
            else:
                trades = book.submit_market(order_id, order.side, order.quantity)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        recent_trades.extend(trades)
        await broadcast(trades)
    return {"order_id": order_id, "trades": trades_to_dicts(trades)}


@app.delete("/orders/{order_id}")
async def cancel_order(order_id: int):
    async with lock:
        if not book.cancel(order_id):
            raise HTTPException(status_code=404, detail="order not found or already filled")
        await broadcast([])
    return {"cancelled": order_id}


@app.get("/book")
async def get_book(levels: int = Query(10, ge=1, le=50)):
    async with lock:
        return snapshot(levels)


@app.get("/trades")
async def get_trades():
    return trades_to_dicts(recent_trades)


@app.websocket("/ws")
async def websocket_feed(ws: WebSocket):
    await ws.accept()
    try:
        # Send the current state first, then register for live updates.
        # Holding the lock keeps the snapshot and the update stream in order.
        async with lock:
            await ws.send_json({
                "type": "snapshot",
                "book": snapshot(),
                "trades": trades_to_dicts(recent_trades),
            })
            clients.add(ws)
        while True:
            await ws.receive_text()  # clients only listen, so this just waits for disconnect
    except WebSocketDisconnect:
        pass
    finally:
        clients.discard(ws)