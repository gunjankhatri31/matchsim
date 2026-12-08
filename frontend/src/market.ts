import { useEffect, useState } from "react";
import type { Book, Side, Trade, WsMessage } from "./types";

// Locally this falls back to the local API. On Vercel, VITE_API_URL points to Render.
export const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";
const WS_URL = API_URL.replace(/^http/, "ws") + "/ws";
const EMPTY_BOOK: Book = { best_bid: null, best_ask: null, bids: [], asks: [] };
const MAX_HISTORY = 500;

export interface OrderRequest {
  side: Side;
  type: "limit" | "market";
  price?: number;
  quantity: number;
}

export async function placeOrder(order: OrderRequest): Promise<{ order_id: number; trades: Trade[] }> {
  const res = await fetch(`${API_URL}/orders`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(order),
  });
  if (!res.ok) {
    const body: { detail?: unknown } = await res.json().catch(() => ({}));
    throw new Error(typeof body.detail === "string" ? body.detail : "Check the values and try again");
  }
  return res.json();
}

export async function cancelOrder(orderId: number): Promise<boolean> {
  const res = await fetch(`${API_URL}/orders/${orderId}`, { method: "DELETE" });
  return res.ok;
}

// Keeps the book and trade history in sync with the server.
// History is oldest first. The server's snapshot seeds it on connect.
export function useMarket() {
  const [book, setBook] = useState<Book>(EMPTY_BOOK);
  const [history, setHistory] = useState<Trade[]>([]);
  const [connected, setConnected] = useState(false);

  useEffect(() => {
    let ws: WebSocket | null = null;
    let retryTimer: number | undefined;
    let closed = false;

    const connect = () => {
      ws = new WebSocket(WS_URL);
      ws.onopen = () => setConnected(true);
      ws.onmessage = (event) => {
        const msg: WsMessage = JSON.parse(event.data);
        setBook(msg.book);
        if (msg.type === "snapshot") {
          setHistory(msg.trades.slice(-MAX_HISTORY));
        } else if (msg.trades.length > 0) {
          setHistory((prev) => [...prev, ...msg.trades].slice(-MAX_HISTORY));
        }
      };
      ws.onclose = () => {
        setConnected(false);
        if (!closed) retryTimer = window.setTimeout(connect, 2000);
      };
    };

    connect();
    return () => {
      closed = true;
      window.clearTimeout(retryTimer);
      ws?.close();
    };
  }, []);

  return { book, history, connected };
}