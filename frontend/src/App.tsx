import { useState, type FormEvent } from "react";
import { cancelOrder, placeOrder, useMarket } from "./market";
import { DepthChart, PriceChart, StatsBar } from "./charts";
import type { Book, Side, Trade } from "./types";

interface OrderRecord {
  id: number;
  side: Side;
  type: "limit" | "market";
  price: number | null;
  quantity: number;
  cancelled: boolean;
}

export default function App() {
  const { book, history, connected } = useMarket();
  const [side, setSide] = useState<Side>("buy");
  const [type, setType] = useState<"limit" | "market">("limit");
  const [price, setPrice] = useState("");
  const [quantity, setQuantity] = useState("10");
  const [records, setRecords] = useState<OrderRecord[]>([]);
  const [notice, setNotice] = useState<{ ok: boolean; text: string } | null>(null);

  const fail = (text: string) => setNotice({ ok: false, text });

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    const qty = Number(quantity);
    const px = Number(price);
    if (!Number.isInteger(qty) || qty <= 0) return fail("Quantity must be a whole number above 0");
    if (type === "limit" && (!Number.isInteger(px) || px <= 0)) {
      return fail("Price must be a whole number above 0");
    }
    try {
      const result = await placeOrder({
        side,
        type,
        price: type === "limit" ? px : undefined,
        quantity: qty,
      });
      const filled = result.trades.reduce((sum, t) => sum + t.quantity, 0);
      const remaining = qty - filled;
      const rests = type === "limit" && remaining > 0;
      setRecords((prev) => [
        {
          id: result.order_id,
          side,
          type,
          price: type === "limit" ? px : null,
          quantity: qty,
          cancelled: false,
        },
        ...prev,
      ]);
      setNotice({
        ok: true,
        text: `Filled ${filled} of ${qty}${rests ? `, ${remaining} resting in the book` : ""}`,
      });
    } catch (err) {
      fail(err instanceof Error ? err.message : "Something went wrong");
    }
  }

  async function handleCancel(id: number) {
    try {
      const ok = await cancelOrder(id);
      if (ok) {
        setRecords((prev) => prev.map((r) => (r.id === id ? { ...r, cancelled: true } : r)));
      }
      setNotice({ ok, text: ok ? `Order ${id} cancelled` : `Order ${id} is no longer in the book` });
    } catch {
      fail("Could not reach the server");
    }
  }

  return (
    <main>
      <header>
        <h1>matchsim</h1>
        <span className={`status ${connected ? "on" : "off"}`}>
          {connected ? "live" : "reconnecting…"}
        </span>
      </header>

      <StatsBar book={book} history={history} />

      <div className="layout">
        <OrderBookView
          book={book}
          onPick={(p) => {
            setPrice(String(p));
            setType("limit");
          }}
        />

        <div className="stack">
          <section className="panel">
            <h2>Price</h2>
            <PriceChart trades={history.slice(-100)} />
          </section>
          <section className="panel">
            <h2>Depth</h2>
            <DepthChart book={book} />
          </section>
        </div>

        <section className="panel">
          <h2>Place order</h2>
          <form onSubmit={handleSubmit}>
            <div className="toggle">
              <button
                type="button"
                className={side === "buy" ? "active buy" : ""}
                onClick={() => setSide("buy")}
              >
                Buy
              </button>
              <button
                type="button"
                className={side === "sell" ? "active sell" : ""}
                onClick={() => setSide("sell")}
              >
                Sell
              </button>
            </div>

            <label>
              Type
              <select value={type} onChange={(e) => setType(e.target.value as "limit" | "market")}>
                <option value="limit">Limit</option>
                <option value="market">Market</option>
              </select>
            </label>

            {type === "limit" && (
              <label>
                Price (whole ticks)
                <input
                  inputMode="numeric"
                  value={price}
                  onChange={(e) => setPrice(e.target.value)}
                  placeholder="e.g. 100"
                />
              </label>
            )}

            <label>
              Quantity
              <input inputMode="numeric" value={quantity} onChange={(e) => setQuantity(e.target.value)} />
            </label>

            <button type="submit" className="submit">Submit</button>
          </form>

          {notice && <p className={`notice ${notice.ok ? "ok" : "err"}`}>{notice.text}</p>}
        </section>
      </div>

      <div className="layout layout-wide">
        <section className="panel">
          <h2>Trades</h2>
          <TradeTape trades={[...history].slice(-50).reverse()} />
        </section>

        <section className="panel">
          <h2>Your orders</h2>
          <OrderHistory records={records} history={history} onCancel={handleCancel} />
        </section>
      </div>
    </main>
  );
}

function OrderBookView({ book, onPick }: { book: Book; onPick: (price: number) => void }) {
  const maxQty = Math.max(1, ...book.bids.map(([, q]) => q), ...book.asks.map(([, q]) => q));
  const asks = [...book.asks].reverse(); // highest ask at the top, best ask next to the spread
  const spread = book.best_bid !== null && book.best_ask !== null ? book.best_ask - book.best_bid : null;

  return (
    <section className="panel">
      <h2>Order book</h2>
      <div className="book-header">
        <span>Price</span>
        <span>Qty</span>
      </div>
      {asks.map(([p, q]) => (
        <Row key={`ask-${p}`} price={p} qty={q} side="sell" max={maxQty} onPick={onPick} />
      ))}
      <div className="spread">{spread === null ? "no spread yet" : `spread ${spread}`}</div>
      {book.bids.map(([p, q]) => (
        <Row key={`bid-${p}`} price={p} qty={q} side="buy" max={maxQty} onPick={onPick} />
      ))}
    </section>
  );
}

function Row({
  price,
  qty,
  side,
  max,
  onPick,
}: {
  price: number;
  qty: number;
  side: Side;
  max: number;
  onPick: (price: number) => void;
}) {
  return (
    <button type="button" className={`row ${side}`} onClick={() => onPick(price)}>
      <span className="bar" style={{ width: `${(qty / max) * 100}%` }} />
      <span className="price">{price}</span>
      <span className="qty">{qty}</span>
    </button>
  );
}

function TradeTape({ trades }: { trades: Trade[] }) {
  if (trades.length === 0) return <p className="muted">No trades yet</p>;
  return (
    <ul className="tape">
      {trades.map((t, i) => (
        <li key={`${t.buy_order_id}-${t.sell_order_id}-${i}`}>
          <span className="price">{t.price}</span>
          <span>{t.quantity}</span>
        </li>
      ))}
    </ul>
  );
}

function OrderHistory({
  records,
  history,
  onCancel,
}: {
  records: OrderRecord[];
  history: Trade[];
  onCancel: (id: number) => void;
}) {
  if (records.length === 0) return <p className="muted">No orders yet this session</p>;
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>#</th>
            <th>Side</th>
            <th>Type</th>
            <th>Price</th>
            <th>Filled</th>
            <th>Status</th>
            <th />
          </tr>
        </thead>
        <tbody>
          {records.map((r) => {
            const filled = filledFor(r.id, history);
            const status = statusOf(r, filled);
          const cancellable = r.type === "limit" && (status === "resting" || status === "partial");
            return (
              <tr key={r.id}>
                <td>{r.id}</td>
                <td className={`side-${r.side}`}>{r.side}</td>
                <td>{r.type}</td>
                <td>{r.price ?? "market"}</td>
                <td>
                  {filled} / {r.quantity}
                </td>
                <td>
                  <span className={`pill ${status}`}>{status}</span>
                </td>
                <td>{cancellable && <button onClick={() => onCancel(r.id)}>Cancel</button>}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

// Fills come from the live trade stream, so they stay correct after a partial fill by someone else.
function filledFor(id: number, trades: Trade[]): number {
  return trades.reduce(
    (sum, t) => (t.buy_order_id === id || t.sell_order_id === id ? sum + t.quantity : sum),
    0,
  );
}

function statusOf(r: OrderRecord, filled: number): string {
  if (r.cancelled) return "cancelled";
  if (filled >= r.quantity) return "filled";
  if (r.type === "market") return filled > 0 ? "partial" : "unfilled";
  return filled > 0 ? "partial" : "resting";
}