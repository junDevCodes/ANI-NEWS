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
