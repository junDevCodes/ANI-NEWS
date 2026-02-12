/**
 * 채팅 첨부파일 상태 관리 Composable
 * 파일 추가/삭제, 미리보기 URL 관리, 유효성 검증을 담당한다.
 */
import type { PendingAttachment } from "@/entities/chat/model/types";
import {
  MAX_FILES_PER_MESSAGE,
  validateFile,
} from "@/shared/lib/fileValidation";
import { computed, onBeforeUnmount, ref } from "vue";

// ============================================
// Composable 정의
// ============================================

export function useChatAttachments() {
  /** 전송 대기 중인 첨부파일 목록 */
  const attachments = ref<PendingAttachment[]>([]);

  /** 첨부파일 존재 여부 */
  const hasAttachments = computed(() => attachments.value.length > 0);

  /**
   * 파일 추가
   * 유효성 검증 후 통과한 파일만 목록에 추가한다.
   */
  function addFiles(files: File[]): void {
    for (const file of files) {
      // 최대 파일 수 초과 시 무시
      if (attachments.value.length >= MAX_FILES_PER_MESSAGE) break;

      const validation = validateFile(file);
      const id = `attach-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;

      // 이미지일 경우 미리보기 URL 생성
      let previewUrl: string | undefined;
      if (file.type.startsWith("image/")) {
        previewUrl = URL.createObjectURL(file);
      }

      attachments.value.push({
        id,
        file,
        mimeType: file.type,
        size: file.size,
        previewUrl,
        error: validation.valid ? undefined : validation.error,
      });
    }
  }

  /** 특정 파일 제거 */
  function removeFile(id: string): void {
    const idx = attachments.value.findIndex((a) => a.id === id);
    if (idx === -1) return;

    const item = attachments.value[idx];
    // 미리보기 URL 메모리 해제
    if (item.previewUrl) {
      URL.revokeObjectURL(item.previewUrl);
    }
    attachments.value.splice(idx, 1);
  }

  /** 모든 첨부파일 제거 */
  function clearAttachments(): void {
    for (const item of attachments.value) {
      if (item.previewUrl) {
        URL.revokeObjectURL(item.previewUrl);
      }
    }
    attachments.value = [];
  }

  /** 유효한 파일만 반환 (에러 없는 파일) */
  function getValidFiles(): File[] {
    return attachments.value
      .filter((a) => !a.error)
      .map((a) => a.file);
  }

  // 컴포넌트 해제 시 메모리 정리
  onBeforeUnmount(() => {
    clearAttachments();
  });

  return {
    attachments,
    hasAttachments,
    addFiles,
    removeFile,
    clearAttachments,
    getValidFiles,
  };
}
