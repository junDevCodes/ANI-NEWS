/**
 * 암호화폐 API 서비스 모듈
 *
 * Blockchain.info Ticker API를 사용하여 BTC 가격을 조회합니다.
 * API 키 없이 무료로 사용 가능하며, ?cors=true로 CORS를 지원합니다.
 */

import type { CryptoPrice } from "@/entities/explore/model/types";

// ============================================
// 상수 정의
// ============================================

/** Blockchain.info Ticker 엔드포인트 */
const TICKER_URL = "https://blockchain.info/ticker";

// ============================================
// API 호출
// ============================================

interface BlockchainTickerEntry {
  "15m": number;
  last: number;
  buy: number;
  sell: number;
  symbol: string;
}

type BlockchainTickerResponse = Record<string, BlockchainTickerEntry>;

/**
 * Blockchain.info에서 BTC 가격(KRW, USD)을 조회합니다.
 *
 * 15분 지연 데이터이며, 24시간 변동률은 제공되지 않아
 * 15분 전 가격과 현재 가격의 차이로 근사합니다.
 */
export async function fetchCryptoPrices(): Promise<CryptoPrice[]> {
  const response = await fetch(`${TICKER_URL}?cors=true`);
  if (!response.ok) {
    throw new Error(`Blockchain.info API 오류: ${response.status}`);
  }

  const data: BlockchainTickerResponse = await response.json();

  const results: CryptoPrice[] = [];

  // BTC
  const krwEntry = data["KRW"];
  const usdEntry = data["USD"];

  if (krwEntry && usdEntry) {
    // 15분 전 가격과 현재 가격으로 변동률 근사
    const changePercent =
      krwEntry["15m"] !== 0
        ? ((krwEntry.last - krwEntry["15m"]) / krwEntry["15m"]) * 100
        : 0;

    results.push({
      symbol: "BTC",
      name: "비트코인",
      priceKrw: Math.round(krwEntry.last),
      priceUsd: Math.round(usdEntry.last * 100) / 100,
      changePercent: Math.round(changePercent * 100) / 100,
      icon: "currency_bitcoin",
    });
  }

  return results;
}
