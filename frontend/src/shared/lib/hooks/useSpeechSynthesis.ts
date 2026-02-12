/**
 * 음성 합성 (TTS) Composable
 * Web Speech API SpeechSynthesis를 래핑하여 텍스트를 한국어 음성으로 읽어준다.
 */
import { onBeforeUnmount, ref } from "vue";

// ============================================
// 유틸리티
// ============================================

/** 마크다운 및 HTML 태그를 제거하여 읽기용 텍스트를 반환 */
function stripMarkdown(text: string): string {
  return text
    // HTML 태그 제거
    .replace(/<[^>]+>/g, "")
    // 마크다운 링크 → 텍스트만
    .replace(/\[([^\]]+)\]\([^)]+\)/g, "$1")
    // 마크다운 볼드/이탤릭
    .replace(/[*_]{1,3}([^*_]+)[*_]{1,3}/g, "$1")
    // 마크다운 코드
    .replace(/`{1,3}[^`]*`{1,3}/g, "")
    // 인용 참조 번호 [1][2]
    .replace(/\[\d+\]/g, "")
    // 여러 줄바꿈 → 단일
    .replace(/\n{2,}/g, "\n")
    .trim();
}

// ============================================
// Composable 정의
// ============================================

export function useSpeechSynthesis() {
  /** 브라우저 지원 여부 */
  const isSupported = ref(typeof window !== "undefined" && "speechSynthesis" in window);
  /** 읽기 중 여부 */
  const isSpeaking = ref(false);

  /** 텍스트를 음성으로 읽기 */
  function speak(text: string): void {
    if (!isSupported.value) return;

    // 기존 읽기 중지
    window.speechSynthesis.cancel();

    const cleaned = stripMarkdown(text);
    if (!cleaned) return;

    const utterance = new SpeechSynthesisUtterance(cleaned);
    utterance.lang = "ko-KR";
    utterance.rate = 1.0;
    utterance.pitch = 1.0;

    utterance.onstart = () => {
      isSpeaking.value = true;
    };
    utterance.onend = () => {
      isSpeaking.value = false;
    };
    utterance.onerror = () => {
      isSpeaking.value = false;
    };

    window.speechSynthesis.speak(utterance);
  }

  /** 읽기 중지 */
  function stop(): void {
    if (!isSupported.value) return;
    window.speechSynthesis.cancel();
    isSpeaking.value = false;
  }

  /** 읽기 토글 (읽기 중이면 중지, 아니면 시작) */
  function toggle(text: string): void {
    if (isSpeaking.value) {
      stop();
    } else {
      speak(text);
    }
  }

  // 컴포넌트 해제 시 정리
  onBeforeUnmount(() => {
    stop();
  });

  return {
    isSupported,
    isSpeaking,
    speak,
    stop,
    toggle,
  };
}
