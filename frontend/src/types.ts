export type Side = "buy" | "sell";
export type Level = [price: number, quantity: number];

export interface Book {
  best_bid: number | null;
  best_ask: number | null;
  bids: Level[];
  asks: Level[];
}

export interface Trade {
  buy_order_id: number;
  sell_order_id: number;
  price: number;
  quantity: number;
}

export interface WsMessage {
  type: "snapshot" | "update";
  book: Book;
  trades: Trade[];
}