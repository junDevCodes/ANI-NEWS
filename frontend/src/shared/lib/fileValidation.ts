/**
 * 파일 유효성 검증 유틸리티
 * 채팅 첨부파일의 MIME 타입 및 크기를 검증한다.
 */

// ============================================
// 허용 타입 및 크기 상수
// ============================================

/** 허용 이미지 MIME 타입 */
const IMAGE_MIME_TYPES = [
  "image/jpeg",
  "image/png",
  "image/gif",
  "image/webp",
] as const;

/** 허용 PDF MIME 타입 */
const PDF_MIME_TYPES = ["application/pdf"] as const;

/** 허용 텍스트 MIME 타입 */
const TEXT_MIME_TYPES = [
  "text/plain",
  "text/csv",
  "text/markdown",
  "application/json",
] as const;

/** 모든 허용 MIME 타입 */
export const ALLOWED_MIME_TYPES = [
  ...IMAGE_MIME_TYPES,
  ...PDF_MIME_TYPES,
  ...TEXT_MIME_TYPES,
] as const;

/** 타입별 최대 크기 (바이트) */
const MAX_SIZE_IMAGE = 10 * 1024 * 1024; // 10MB
const MAX_SIZE_PDF = 20 * 1024 * 1024; // 20MB
const MAX_SIZE_TEXT = 5 * 1024 * 1024; // 5MB

/** 메시지당 최대 파일 수 */
export const MAX_FILES_PER_MESSAGE = 5;

/** 파일 입력 accept 속성용 문자열 */
export const FILE_INPUT_ACCEPT = ALLOWED_MIME_TYPES.join(",");

// ============================================
// 검증 함수
// ============================================

export interface FileValidationResult {
  valid: boolean;
  error?: string;
}

/** 파일이 이미지인지 확인 */
export function isImageFile(mimeType: string): boolean {
  return IMAGE_MIME_TYPES.includes(mimeType as (typeof IMAGE_MIME_TYPES)[number]);
}

/** 파일이 PDF인지 확인 */
export function isPdfFile(mimeType: string): boolean {
  return PDF_MIME_TYPES.includes(mimeType as (typeof PDF_MIME_TYPES)[number]);
}

/** 파일이 텍스트인지 확인 */
export function isTextFile(mimeType: string): boolean {
  return TEXT_MIME_TYPES.includes(mimeType as (typeof TEXT_MIME_TYPES)[number]);
}

/** 타입별 최대 크기 반환 */
function getMaxSize(mimeType: string): number {
  if (isImageFile(mimeType)) return MAX_SIZE_IMAGE;
  if (isPdfFile(mimeType)) return MAX_SIZE_PDF;
  if (isTextFile(mimeType)) return MAX_SIZE_TEXT;
  return 0;
}

/** 단일 파일 유효성 검증 */
export function validateFile(file: File): FileValidationResult {
  // MIME 타입 검증
  if (!ALLOWED_MIME_TYPES.includes(file.type as (typeof ALLOWED_MIME_TYPES)[number])) {
    return {
      valid: false,
      error: `지원하지 않는 파일 형식입니다: ${file.type || "알 수 없음"}`,
    };
  }

  // 크기 검증
  const maxSize = getMaxSize(file.type);
  if (file.size > maxSize) {
    return {
      valid: false,
      error: `파일 크기가 초과되었습니다 (최대 ${formatFileSize(maxSize)})`,
    };
  }

  return { valid: true };
}

// ============================================
// 포맷 함수
// ============================================

/** 바이트를 사람이 읽기 쉬운 단위로 변환 */
export function formatFileSize(bytes: number): string {
  if (bytes === 0) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  const i = Math.floor(Math.log(bytes) / Math.log(1024));
  const size = bytes / Math.pow(1024, i);
  return `${size.toFixed(i > 0 ? 1 : 0)} ${units[i]}`;
}
