export interface RelatedStock {
  symbol: string;
  name: string;
  price: number;
  changePercent: number;
  sentiment: "positive" | "negative" | "neutral";
  sentimentScore?: number;
}

export interface MarketIndex {
  symbol: string;
  name: string;
  price: number;
  changePercent: number;
  currency: string;
  marketStatus: "open" | "closed" | "pre-market" | "after-hours";
}
