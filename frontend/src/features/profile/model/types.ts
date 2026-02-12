/**
 * 프로필 관련 타입 정의
 */

/** 백엔드 응답 데이터 형태 */
export interface ProfileResponse {
  success: boolean;
  data: {
    id: number;
    email: string;
    nickname: string;
    role: "user" | "admin";
    date_joined: string;
    custom_instructions: string;
    response_language: "ko" | "en" | "auto";
  };
  meta: {
    request_id: string;
    timestamp: string;
  };
  message: string;
}

/** 프로필 상태 */
export interface ProfileState {
  data: ProfileResponse["data"] | null;
  isLoading: boolean;
  error: string | null;
}
