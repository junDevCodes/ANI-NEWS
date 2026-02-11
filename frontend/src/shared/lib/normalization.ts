type UnknownRecord = Record<string, unknown>;

export function isRecord(value: unknown): value is UnknownRecord {
  return typeof value === "object" && value !== null;
}

export function pickString(
  record: UnknownRecord,
  ...keys: string[]
): string | null {
  for (const key of keys) {
    const value = record[key];
    if (typeof value === "string") {
      const trimmed = value.trim();
      if (trimmed.length > 0) {
        return trimmed;
      }
    }
  }
  return null;
}

export function toFiniteNumber(value: unknown): number | null {
  if (typeof value === "number" && Number.isFinite(value)) {
    return value;
  }

  if (typeof value === "string" && value.trim().length > 0) {
    const parsed = Number(value);
    if (Number.isFinite(parsed)) {
      return parsed;
    }
  }

  return null;
}

export function pickNumber(
  record: UnknownRecord,
  ...keys: string[]
): number | null {
  for (const key of keys) {
    const value = toFiniteNumber(record[key]);
    if (value !== null) {
      return value;
    }
  }
  return null;
}

export function pickInteger(
  record: UnknownRecord,
  ...keys: string[]
): number | null {
  const numberValue = pickNumber(record, ...keys);
  if (numberValue === null || !Number.isInteger(numberValue)) {
    return null;
  }
  return numberValue;
}

export function isSafeHttpUrl(value: string | null): boolean {
  if (!value) {
    return false;
  }

  try {
    const parsed = new URL(value);
    return parsed.protocol === "http:" || parsed.protocol === "https:";
  } catch {
    return false;
  }
}

export function toSafeAssetUrl(value: string | null): string | null {
  if (!value) {
    return null;
  }

  if (value.startsWith("/")) {
    const baseUrl = import.meta.env.VITE_API_BASE_URL;
    if (typeof baseUrl === "string" && baseUrl.length > 0) {
      try {
        return new URL(value, baseUrl).toString();
      } catch {
        return null;
      }
    }

    if (typeof window !== "undefined") {
      return `${window.location.origin}${value}`;
    }

    return null;
  }

  return isSafeHttpUrl(value) ? value : null;
}

export function getApiErrorMessage(error: unknown): string {
  if (!isRecord(error)) {
    return "알 수 없는 오류가 발생했습니다.";
  }

  const response = isRecord(error.response) ? error.response : null;
  const data = response && isRecord(response.data) ? response.data : null;

  // 구체적인 에러 상세(details)가 있으면 우선 표시
  if (
    data &&
    isRecord(data.error) &&
    Array.isArray(data.error.details) &&
    data.error.details.length > 0
  ) {
    const first = data.error.details[0];
    if (
      isRecord(first) &&
      typeof first.message === "string" &&
      first.message.length > 0
    ) {
      return first.message;
    }
    if (typeof first === "string" && first.length > 0) {
      return first;
    }
  }

  if (
    data &&
    isRecord(data.error) &&
    typeof data.error.message === "string" &&
    data.error.message.length > 0
  ) {
    return data.error.message;
  }

  if (data && typeof data.message === "string" && data.message.length > 0) {
    return data.message;
  }

  if (data && isRecord(data.details)) {
    const first = Object.values(data.details)[0];
    if (
      Array.isArray(first) &&
      first.length > 0 &&
      typeof first[0] === "string"
    ) {
      return first[0];
    }
  }

  if (typeof error.message === "string" && error.message.length > 0) {
    return error.message;
  }

  return "알 수 없는 오류가 발생했습니다.";
}
