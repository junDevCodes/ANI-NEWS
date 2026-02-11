import { isRecord, pickString } from "@/shared/lib/normalization";

export function normalizeAccessToken(payload: unknown): string | null {
  if (!isRecord(payload)) {
    return null;
  }

  const data = isRecord(payload.data) ? payload.data : payload;
  const tokens = isRecord(data.tokens) ? data.tokens : data;
  return pickString(tokens, "accessToken", "access_token");
}

export function normalizeRefreshToken(payload: unknown): string | null {
  if (!isRecord(payload)) {
    return null;
  }

  const data = isRecord(payload.data) ? payload.data : payload;
  const tokens = isRecord(data.tokens) ? data.tokens : data;
  return pickString(tokens, "refreshToken", "refresh_token");
}
