import { ArticleCategory } from "@/entities/article/model/types";

export interface ExploreTab {
  id: string;
  label: string;
  hasDropdown?: boolean;
}

export interface WeatherInfo {
  location: string;
  temperature: number;
  condition: string;
  conditionIcon: string;
  high: number;
  low: number;
}

export interface ExploreArticle {
  id: number;
  title: string;
  summary?: string;
  imageUrl?: string;
  sourceLogoUrl?: string;
  publishedAt: string;
  category?: ArticleCategory;
  isLiked: boolean;
  likeCount: number;
}

/** 환율 정보 (Frankfurter API) */
export interface ExchangeRate {
  /** 통화 코드 (KRW, JPY, EUR, CNY) */
  currency: string;
  /** 한국어 통화명 (원, 엔, 유로, 위안) */
  name: string;
  /** 국기 이모지 */
  flag: string;
  /** 1 USD 기준 환율 */
  rate: number;
  /** 전일 대비 변동률 (%) */
  changePercent: number;
  /** 기준 통화 */
  baseCurrency: string;
  /** 갱신 날짜 (YYYY-MM-DD) */
  updatedAt: string;
}

/** 암호화폐 가격 (Blockchain.info API) */
export interface CryptoPrice {
  /** 심볼 (BTC) */
  symbol: string;
  /** 한국어 이름 */
  name: string;
  /** 원화 가격 */
  priceKrw: number;
  /** 달러 가격 */
  priceUsd: number;
  /** 변동률 (%) */
  changePercent: number;
  /** Material Symbols 아이콘명 */
  icon: string;
}
