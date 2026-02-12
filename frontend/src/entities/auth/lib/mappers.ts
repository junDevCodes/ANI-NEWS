import type { LoginResponse, User, UserRole } from "@/entities/user/model/types";
import { isRecord, pickInteger, pickString } from "@/shared/lib/normalization";

export function normalizeAuthPayload(payload: unknown): LoginResponse | null {
  if (!isRecord(payload)) {
    return null;
  }

  const data = isRecord(payload.data) ? payload.data : payload;
  const rawUser = isRecord(data.user) ? data.user : null;
  if (!rawUser) {
    return null;
  }

  const id = pickInteger(rawUser, "id");
  const email = pickString(rawUser, "email");
  const username =
    pickString(rawUser, "username", "nickname") ?? email?.split("@")[0] ?? null;
  const createdAt =
    pickString(rawUser, "createdAt", "created_at", "date_joined") ??
    new Date(0).toISOString();

  // 역할: 유효하지 않은 값은 'user'로 fallback
  const rawRole = pickString(rawUser, "role");
  const role: UserRole = rawRole === "admin" ? "admin" : "user";

  const tokens = isRecord(data.tokens) ? data.tokens : data;
  const accessToken = pickString(tokens, "accessToken", "access_token");
  const refreshToken = pickString(tokens, "refreshToken", "refresh_token");

  if (!id || !email || !username || !accessToken || !refreshToken) {
    return null;
  }

  const user: User = {
    id,
    email,
    username,
    role,
    createdAt,
    profileImageUrl:
      pickString(rawUser, "profileImageUrl", "profile_image_url") ?? undefined,
  };

  return {
    message: pickString(payload, "message") ?? "ok",
    data: {
      user,
      accessToken,
      refreshToken,
    },
  };
}
