/**
 * 날씨 API 서비스 모듈
 *
 * Open-Meteo API를 사용하여 현재 날씨 정보를 조회합니다.
 * API 키 없이 무료로 사용 가능합니다.
 */

import type { WeatherInfo } from "@/entities/explore/model/types";

// ============================================
// 상수 정의
// ============================================

/** 서울 기본 좌표 (위치 권한 거부 시 사용) */
const DEFAULT_LAT = 37.5665;
const DEFAULT_LON = 126.978;
const DEFAULT_CITY = "서울";

/** Open-Meteo API 엔드포인트 */
const FORECAST_URL = "https://api.open-meteo.com/v1/forecast";
const REVERSE_GEOCODE_URL = "https://nominatim.openstreetmap.org/reverse";

/** 위치 획득 타임아웃 (ms) */
const GEOLOCATION_TIMEOUT = 5000;

// ============================================
// WMO 날씨 코드 매핑
// ============================================

interface WeatherCodeInfo {
  condition: string;
  icon: string;
}

/** WMO 날씨 코드 → 한국어 상태 + Material Symbols 아이콘 매핑 */
const WMO_CODE_MAP: Record<number, WeatherCodeInfo> = {
  0: { condition: "맑음", icon: "sunny" },
  1: { condition: "대체로 맑음", icon: "partly_cloudy_day" },
  2: { condition: "구름 조금", icon: "partly_cloudy_day" },
  3: { condition: "흐림", icon: "cloud" },
  45: { condition: "안개", icon: "foggy" },
  48: { condition: "안개(서리)", icon: "foggy" },
  51: { condition: "이슬비(약)", icon: "rainy" },
  53: { condition: "이슬비(보통)", icon: "rainy" },
  55: { condition: "이슬비(강)", icon: "rainy" },
  56: { condition: "빙결 이슬비(약)", icon: "weather_snowy" },
  57: { condition: "빙결 이슬비(강)", icon: "weather_snowy" },
  61: { condition: "비(약)", icon: "rainy" },
  63: { condition: "비(보통)", icon: "rainy" },
  65: { condition: "비(강)", icon: "rainy" },
  66: { condition: "빙결비(약)", icon: "weather_snowy" },
  67: { condition: "빙결비(강)", icon: "weather_snowy" },
  71: { condition: "눈(약)", icon: "weather_snowy" },
  73: { condition: "눈(보통)", icon: "weather_snowy" },
  75: { condition: "눈(강)", icon: "weather_snowy" },
  77: { condition: "싸라기눈", icon: "weather_snowy" },
  80: { condition: "소나기(약)", icon: "rainy" },
  81: { condition: "소나기(보통)", icon: "rainy" },
  82: { condition: "소나기(강)", icon: "rainy" },
  85: { condition: "눈소나기(약)", icon: "weather_snowy" },
  86: { condition: "눈소나기(강)", icon: "weather_snowy" },
  95: { condition: "뇌우", icon: "thunderstorm" },
  96: { condition: "뇌우(우박 약)", icon: "thunderstorm" },
  99: { condition: "뇌우(우박 강)", icon: "thunderstorm" },
};

/**
 * WMO 날씨 코드를 한국어 상태와 아이콘으로 변환합니다.
 */
function resolveWeatherCode(code: number): WeatherCodeInfo {
  return WMO_CODE_MAP[code] ?? { condition: "알 수 없음", icon: "cloud" };
}

// ============================================
// 위치 획득
// ============================================

interface GeoPosition {
  lat: number;
  lon: number;
}

/**
 * 브라우저 Geolocation API로 사용자 위치를 획득합니다.
 * 실패 시 서울 기본 좌표를 반환합니다.
 */
function getUserPosition(): Promise<GeoPosition> {
  return new Promise((resolve) => {
    if (!navigator.geolocation) {
      resolve({ lat: DEFAULT_LAT, lon: DEFAULT_LON });
      return;
    }

    navigator.geolocation.getCurrentPosition(
      (pos) => {
        resolve({ lat: pos.coords.latitude, lon: pos.coords.longitude });
      },
      () => {
        // 권한 거부 또는 오류 → 서울 기본값
        resolve({ lat: DEFAULT_LAT, lon: DEFAULT_LON });
      },
      { timeout: GEOLOCATION_TIMEOUT, enableHighAccuracy: false },
    );
  });
}

/**
 * Nominatim 역지오코딩으로 도시명을 획득합니다.
 */
async function reverseGeocode(lat: number, lon: number): Promise<string> {
  try {
    const params = new URLSearchParams({
      lat: lat.toString(),
      lon: lon.toString(),
      format: "json",
      "accept-language": "ko",
      zoom: "10",
    });

    const response = await fetch(`${REVERSE_GEOCODE_URL}?${params}`, {
      headers: { "User-Agent": "ANI-News-Intelligence/1.0" },
    });
    if (!response.ok) return DEFAULT_CITY;

    const data = await response.json();
    const address = data.address;
    // 도시명 우선순위: city → town → county → state
    return (
      address?.city ??
      address?.town ??
      address?.county ??
      address?.state ??
      DEFAULT_CITY
    );
  } catch {
    return DEFAULT_CITY;
  }
}

// ============================================
// Open-Meteo API 호출
// ============================================

interface OpenMeteoResponse {
  current: {
    temperature_2m: number;
    weather_code: number;
  };
  daily: {
    temperature_2m_max: number[];
    temperature_2m_min: number[];
  };
}

/**
 * Open-Meteo Forecast API를 호출하여 날씨 데이터를 가져옵니다.
 */
async function fetchForecast(
  lat: number,
  lon: number,
): Promise<OpenMeteoResponse> {
  const params = new URLSearchParams({
    latitude: lat.toString(),
    longitude: lon.toString(),
    current: "temperature_2m,weather_code",
    daily: "temperature_2m_max,temperature_2m_min",
    timezone: "auto",
    forecast_days: "1",
  });

  const response = await fetch(`${FORECAST_URL}?${params}`);
  if (!response.ok) {
    throw new Error(`Open-Meteo API 오류: ${response.status}`);
  }

  return await response.json();
}

// ============================================
// 공개 API
// ============================================

/**
 * 사용자 위치 기반 현재 날씨 정보를 조회합니다.
 *
 * 1. 브라우저 위치 획득 (실패 시 서울 기본값)
 * 2. 역지오코딩으로 도시명 획득
 * 3. Open-Meteo API로 날씨 데이터 조회
 * 4. WeatherInfo 형태로 반환
 */
export async function fetchWeatherData(): Promise<WeatherInfo> {
  // 위치 획득
  const position = await getUserPosition();

  // 병렬로 도시명 + 날씨 데이터 조회
  const [city, forecast] = await Promise.all([
    reverseGeocode(position.lat, position.lon),
    fetchForecast(position.lat, position.lon),
  ]);

  // WMO 코드 → 한국어 상태/아이콘 변환
  const weatherCode = forecast.current.weather_code;
  const { condition, icon } = resolveWeatherCode(weatherCode);

  return {
    location: city,
    temperature: Math.round(forecast.current.temperature_2m),
    condition,
    conditionIcon: icon,
    high: Math.round(forecast.daily.temperature_2m_max[0]),
    low: Math.round(forecast.daily.temperature_2m_min[0]),
  };
}
