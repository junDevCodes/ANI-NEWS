/**
 * 프로필 관련 타입 정의
 */

/** 백엔드 응답 데이터 형태 */
export interface ProfileData {
  id: number;
  email: string;
  nickname: string;
  role: "user" | "admin";
  date_joined: string;
}

/** 프로필 상태 */
export interface ProfileState {
  data: ProfileData | null;
  isLoading: boolean;
  error: string | null;
}
