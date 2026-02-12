import {
  normalizeAccessToken,
  normalizeRefreshToken,
} from "@/shared/lib/auth-tokens";
import { logInfo, logWarn } from "@/shared/lib/logger";
import { getApiErrorMessage } from "@/shared/lib/normalization";
import axios, {
  type AxiosError,
  type AxiosInstance,
  type AxiosResponse,
  type InternalAxiosRequestConfig,
} from "axios";

const BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api/v1";
const TOKEN_REFRESH_URL = "/auth/token/refresh";
const ACCESS_TOKEN_KEY = "ani-access-token";
const REFRESH_TOKEN_KEY = "ani-refresh-token";
const USER_KEY = "ani-user";

const PUBLIC_ENDPOINTS = new Set<string>([
  "/auth/login",
  "/auth/register",
  "/auth/google",
  "/auth/token/refresh",
]);

interface RetriableRequestConfig extends InternalAxiosRequestConfig {
  _retry?: boolean;
}

export const apiClient: AxiosInstance = axios.create({
  baseURL: BASE_URL,
  timeout: 30000,
  headers: {
    "Content-Type": "application/json",
  },
});

function getStorageItem(key: string): string | null {
  if (typeof window === "undefined") {
    return null;
  }
  return window.localStorage.getItem(key);
}

function setStorageItem(key: string, value: string): void {
  if (typeof window === "undefined") {
    return;
  }
  window.localStorage.setItem(key, value);
}

function removeStorageItem(key: string): void {
  if (typeof window === "undefined") {
    return;
  }
  window.localStorage.removeItem(key);
}

function getAccessToken(): string | null {
  return getStorageItem(ACCESS_TOKEN_KEY);
}

function getRefreshToken(): string | null {
  return getStorageItem(REFRESH_TOKEN_KEY);
}

function clearAuthStorage(): void {
  removeStorageItem(ACCESS_TOKEN_KEY);
  removeStorageItem(REFRESH_TOKEN_KEY);
  removeStorageItem(USER_KEY);
}

function normalizeUrl(url?: string): string {
  if (!url) {
    return "";
  }

  if (url.startsWith("http://") || url.startsWith("https://")) {
    try {
      return new URL(url).pathname;
    } catch {
      return "";
    }
  }

  return url;
}

function isPublicEndpoint(url?: string): boolean {
  const normalized = normalizeUrl(url);
  for (const endpoint of PUBLIC_ENDPOINTS) {
    if (normalized.startsWith(endpoint)) {
      return true;
    }
  }
  return false;
}

apiClient.interceptors.request.use(
  (config: InternalAxiosRequestConfig) => {
    const accessToken = getAccessToken();
    if (accessToken && !isPublicEndpoint(config.url)) {
      config.headers.Authorization = `Bearer ${accessToken}`;
    }
    return config;
  },
  (error: AxiosError) => Promise.reject(error),
);

let isRefreshing = false;
let refreshSubscribers: Array<(token: string | null) => void> = [];

function addRefreshSubscriber(callback: (token: string | null) => void): void {
  refreshSubscribers.push(callback);
}

function flushRefreshSubscribers(token: string | null): void {
  refreshSubscribers.forEach((callback) => callback(token));
  refreshSubscribers = [];
}

async function requestTokenRefresh(): Promise<string | null> {
  const refreshToken = getRefreshToken();
  if (!refreshToken) {
    return null;
  }

  try {
    const cleanBaseUrl = BASE_URL.replace(/\/+$/, "");
    const response = await axios.post(`${cleanBaseUrl}${TOKEN_REFRESH_URL}`, {
      refresh_token: refreshToken,
    });

    const refreshed = normalizeAccessToken(response.data);
    if (!refreshed) {
      return null;
    }

    setStorageItem(ACCESS_TOKEN_KEY, refreshed);

    // 토큰 로테이션 대응: 새 refresh_token도 저장
    const newRefreshToken = normalizeRefreshToken(response.data);
    if (newRefreshToken) {
      setStorageItem(REFRESH_TOKEN_KEY, newRefreshToken);
    }

    return refreshed;
  } catch {
    return null;
  }
}

apiClient.interceptors.response.use(
  (response: AxiosResponse) => response,
  async (error: AxiosError) => {
    const originalRequest = error.config as RetriableRequestConfig | undefined;
    const requestUrl = normalizeUrl(originalRequest?.url);

    if (
      !originalRequest ||
      normalizeUrl(originalRequest.url) === TOKEN_REFRESH_URL
    ) {
      return Promise.reject(error);
    }

    if (error.response?.status !== 401 || originalRequest._retry) {
      return Promise.reject(error);
    }

    originalRequest._retry = true;

    if (isRefreshing) {
      return new Promise((resolve, reject) => {
        addRefreshSubscriber((token) => {
          if (!token) {
            reject(error);
            return;
          }

          originalRequest.headers = originalRequest.headers ?? {};
          originalRequest.headers.Authorization = `Bearer ${token}`;
          resolve(apiClient(originalRequest));
        });
      });
    }

    isRefreshing = true;
    const newToken = await requestTokenRefresh();
    isRefreshing = false;
    flushRefreshSubscribers(newToken);

    if (!newToken) {
      clearAuthStorage();
      logWarn("토큰 갱신 실패로 인증 정보를 초기화합니다.", {
        url: requestUrl,
        reason: getApiErrorMessage(error),
      });
      // Pinia 스토어에 인증 만료를 알려 reactive 상태를 동기화한다.
      // (client ↔ authStore 순환 의존 방지를 위해 커스텀 이벤트 사용)
      if (typeof window !== "undefined") {
        window.dispatchEvent(new CustomEvent("auth:token-expired"));
      }
      return Promise.reject(error);
    }

    logInfo("토큰을 갱신하고 요청을 재시도합니다.", { url: requestUrl });
    originalRequest.headers = originalRequest.headers ?? {};
    originalRequest.headers.Authorization = `Bearer ${newToken}`;
    return apiClient(originalRequest);
  },
);

export { getApiErrorMessage };
export default apiClient;
