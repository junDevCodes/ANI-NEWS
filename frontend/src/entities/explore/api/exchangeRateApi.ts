/**
 * 환율 API 서비스 모듈
 *
 * Frankfurter API (ECB 데이터)를 사용하여 실시간 환율 정보를 조회합니다.
 * API 키 없이 무료로 사용 가능하며, CORS를 지원하여 프론트엔드에서 직접 호출합니다.
 */

import type { ExchangeRate } from "@/entities/explore/model/types";

// ============================================
// 상수 정의
// ============================================

/** Frankfurter API 엔드포인트 */
const API_URL = "https://api.frankfurter.dev/v1";

/** 조회할 통화 목록 (기준: USD) */
const TARGET_CURRENCIES = ["KRW", "JPY", "EUR", "CNY"];

/** 통화별 한국어 이름 */
const CURRENCY_NAMES: Record<string, string> = {
  KRW: "원",
  JPY: "엔",
  EUR: "유로",
  CNY: "위안",
};

/** 통화별 국기 이모지 */
const CURRENCY_FLAGS: Record<string, string> = {
  KRW: "🇰🇷",
  JPY: "🇯🇵",
  EUR: "🇪🇺",
  CNY: "🇨🇳",
};

// ============================================
// API 호출
// ============================================

interface FrankfurterResponse {
  amount: number;
  base: string;
  date: string;
  rates: Record<string, number>;
}

/**
 * Frankfurter API에서 최신 환율을 조회합니다.
 *
 * 기준 통화: USD
 * 대상 통화: KRW, JPY, EUR, CNY
 */
export async function fetchExchangeRates(): Promise<ExchangeRate[]> {
  const params = new URLSearchParams({
    base: "USD",
    symbols: TARGET_CURRENCIES.join(","),
  });

  const response = await fetch(`${API_URL}/latest?${params}`);
  if (!response.ok) {
    throw new Error(`Frankfurter API 오류: ${response.status}`);
  }

  const data: FrankfurterResponse = await response.json();

  // 전일 대비 변동률 계산을 위해 전일 환율도 조회
  const yesterday = getPreviousBusinessDay(data.date);
  let prevRates: Record<string, number> = {};

  try {
    const prevResponse = await fetch(
      `${API_URL}/${yesterday}?base=USD&symbols=${TARGET_CURRENCIES.join(",")}`,
    );
    if (prevResponse.ok) {
      const prevData: FrankfurterResponse = await prevResponse.json();
      prevRates = prevData.rates;
    }
  } catch {
    // 전일 데이터 조회 실패 시 변동률 0으로 표시
  }

  return TARGET_CURRENCIES.filter((currency) => data.rates[currency] != null).map(
    (currency) => {
      const rate = data.rates[currency];
      const prevRate = prevRates[currency];
      const changePercent =
        prevRate != null && prevRate !== 0
          ? ((rate - prevRate) / prevRate) * 100
          : 0;

      return {
        currency,
        name: CURRENCY_NAMES[currency] ?? currency,
        flag: CURRENCY_FLAGS[currency] ?? "",
        rate,
        changePercent: Math.round(changePercent * 100) / 100,
        baseCurrency: "USD",
        updatedAt: data.date,
      };
    },
  );
}

// ============================================
// 유틸리티
// ============================================

/**
 * 주어진 날짜의 이전 영업일을 반환합니다.
 * (토요일 → 금요일, 일요일 → 금요일, 월요일 → 금요일)
 *
 * UTC 명시적 사용: new Date("YYYY-MM-DD")는 UTC로 파싱되지만
 * getDay()/setDate()는 로컬 타임존을 사용하여 날짜가 어긋날 수 있으므로
 * Date.UTC + getUTCDay/setUTCDate로 일관되게 처리합니다.
 */
function getPreviousBusinessDay(dateStr: string): string {
  const [year, month, day] = dateStr.split("-").map(Number);
  const date = new Date(Date.UTC(year, month - 1, day));
  const dayOfWeek = date.getUTCDay();

  // 일요일(0) → 2일 전, 월요일(1) → 3일 전, 그 외 → 1일 전
  const daysBack = dayOfWeek === 0 ? 2 : dayOfWeek === 1 ? 3 : 1;
  date.setUTCDate(date.getUTCDate() - daysBack);

  return date.toISOString().split("T")[0];
}
