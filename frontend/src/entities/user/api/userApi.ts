/**
 * 사용자 프로필 API 클라이언트
 */
import { apiClient } from "@/shared/api/client";
import type { ProfileResponse } from "@/features/profile/model/types";

/**
 * 현재 사용자 프로필 조회
 */
export async function fetchUserProfile(): Promise<ProfileResponse> {
  const response = await apiClient.get<ProfileResponse>("/auth/user");
  return response.data;
}

/**
 * 사용자 프로필 업데이트 (닉네임)
 */
export async function updateUserProfile(data: {
  nickname: string;
}): Promise<ProfileResponse> {
  const response = await apiClient.patch<ProfileResponse>("/auth/user", data);
  return response.data;
}

/** 설정 업데이트 요청 타입 */
export interface UpdateSettingsPayload {
  custom_instructions?: string;
  response_language?: "ko" | "en" | "auto";
}

/**
 * 사용자 설정 업데이트 (맞춤 지시사항, 응답 언어)
 */
export async function updateUserSettings(
  data: UpdateSettingsPayload,
): Promise<ProfileResponse> {
  const response = await apiClient.patch<ProfileResponse>("/auth/user", data);
  return response.data;
}
