import type { Book, Level, Trade } from "./types";

const W = 600;
const H = 220;
const PAD = { top: 16, right: 16, bottom: 28, left: 64 };
const INNER_W = W - PAD.left - PAD.right;
const INNER_H = H - PAD.top - PAD.bottom;

function cumulative(levels: Level[]): number[] {
  let total = 0;
  return levels.map(([, q]) => (total += q));
}

export function StatsBar({ book, history }: { book: Book; history: Trade[] }) {
  const prices = history.map((t) => t.price);
  const stats = [
    { label: "Last", value: prices.length ? prices[prices.length - 1] : null },
    { label: "High", value: prices.length ? Math.max(...prices) : null },
    { label: "Low", value: prices.length ? Math.min(...prices) : null },
    { label: "Volume", value: history.reduce((sum, t) => sum + t.quantity, 0) },
    { label: "Best bid", value: book.best_bid },
    { label: "Best ask", value: book.best_ask },
  ];
  return (
    <>
      <div className="stats">
        {stats.map((s) => (
          <div className="stat" key={s.label}>
            <span className="stat-label">{s.label}</span>
            <span className="stat-value">{s.value ?? "—"}</span>
          </div>
        ))}
      </div>
      <p className="muted stats-note">High, low and volume cover the last {history.length} trades</p>
    </>
  );
}

export function PriceChart({ trades }: { trades: Trade[] }) {
  if (trades.length < 2) return <p className="muted">Waiting for at least two trades</p>;

  const prices = trades.map((t) => t.price);
  const min = Math.min(...prices);
  const max = Math.max(...prices);
  const span = max - min || 1;
  const x = (i: number) => PAD.left + (i / (trades.length - 1)) * INNER_W;
  const y = (p: number) => PAD.top + (1 - (p - min) / span) * INNER_H;
  const last = trades[trades.length - 1];

  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="chart" role="img" aria-label="Trade prices over time">
      <line x1={PAD.left} x2={W - PAD.right} y1={PAD.top} y2={PAD.top} className="grid" />
      <line x1={PAD.left} x2={W - PAD.right} y1={H - PAD.bottom} y2={H - PAD.bottom} className="grid" />
      <text x={PAD.left - 8} y={PAD.top + 4} textAnchor="end" className="axis">{max}</text>
      <text x={PAD.left - 8} y={H - PAD.bottom + 4} textAnchor="end" className="axis">{min}</text>
      <polyline className="line" points={trades.map((t, i) => `${x(i)},${y(t.price)}`).join(" ")} />
      <circle className="dot" cx={x(trades.length - 1)} cy={y(last.price)} r={4} />
    </svg>
  );
}

export function DepthChart({ book }: { book: Book }) {
  const bids = [...book.bids].sort((a, b) => b[0] - a[0]); // best bid first
  const asks = [...book.asks].sort((a, b) => a[0] - b[0]); // best ask first
  if (bids.length === 0 && asks.length === 0) return <p className="muted">The book is empty</p>;

  const allPrices = [...bids, ...asks].map(([p]) => p);
  const minP = Math.min(...allPrices);
  const maxP = Math.max(...allPrices);
  const span = maxP - minP || 1;
  const bidTotals = cumulative(bids);
  const askTotals = cumulative(asks);
  const maxQty = Math.max(1, ...bidTotals, ...askTotals);

  const x = (p: number) => PAD.left + ((p - minP) / span) * INNER_W;
  const y = (q: number) => PAD.top + (1 - q / maxQty) * INNER_H;
  const base = H - PAD.bottom;

  // Each side is a filled area that grows outward from the spread.
  const bidArea = bids.length
    ? [
        `${x(bids[bids.length - 1][0])},${base}`,
        ...bids.map(([p], i) => `${x(p)},${y(bidTotals[i])}`).reverse(),
        `${x(bids[0][0])},${base}`,
      ].join(" ")
    : "";
  const askArea = asks.length
    ? [
        `${x(asks[0][0])},${base}`,
        ...asks.map(([p], i) => `${x(p)},${y(askTotals[i])}`),
        `${x(asks[asks.length - 1][0])},${base}`,
      ].join(" ")
    : "";

  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="chart" role="img" aria-label="Cumulative depth of the book">
      <line x1={PAD.left} x2={W - PAD.right} y1={base} y2={base} className="grid" />
      {bidArea && <polygon className="bid-area" points={bidArea} />}
      {askArea && <polygon className="ask-area" points={askArea} />}
      <text x={PAD.left} y={H - 8} className="axis">{minP}</text>
      <text x={W - PAD.right} y={H - 8} textAnchor="end" className="axis">{maxP}</text>
      <text x={PAD.left - 8} y={PAD.top + 4} textAnchor="end" className="axis">{maxQty}</text>
    </svg>
  );
}