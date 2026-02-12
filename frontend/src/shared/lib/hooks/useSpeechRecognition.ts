/**
 * 음성 인식 (STT) Composable
 * Web Speech API SpeechRecognition을 래핑하여 한국어 음성을 텍스트로 변환한다.
 */
import { onBeforeUnmount, ref } from "vue";

// ============================================
// 타입 정의
// ============================================

/* eslint-disable @typescript-eslint/no-explicit-any */
/** SpeechRecognition 생성자 타입 (브라우저 벤더 프리픽스 포함) */
type SpeechRecognitionCtor = new () => any;

function getSpeechRecognitionConstructor(): SpeechRecognitionCtor | null {
  if (typeof window === "undefined") return null;
  const w = window as any;
  return w.SpeechRecognition ?? w.webkitSpeechRecognition ?? null;
}
/* eslint-enable @typescript-eslint/no-explicit-any */

// ============================================
// Composable 정의
// ============================================

export function useSpeechRecognition() {
  const Ctor = getSpeechRecognitionConstructor();

  /** 브라우저 지원 여부 */
  const isSupported = ref(Ctor !== null);
  /** 녹음 중 여부 */
  const isListening = ref(false);
  /** 인식된 텍스트 (중간 결과 포함) */
  const transcript = ref("");

  /* eslint-disable @typescript-eslint/no-explicit-any */
  let recognition: any = null;

  function initRecognition(): void {
    if (!Ctor || recognition) return;

    recognition = new Ctor();
    recognition.lang = "ko-KR";
    recognition.continuous = true;
    recognition.interimResults = true;

    recognition.onresult = (event: any) => {
      let finalText = "";
      let interimText = "";
      for (let i = 0; i < event.results.length; i++) {
        const result = event.results[i];
        if (result.isFinal) {
          finalText += result[0].transcript;
        } else {
          interimText += result[0].transcript;
        }
      }
      transcript.value = finalText + interimText;
    };

    recognition.onerror = () => {
      isListening.value = false;
    };

    recognition.onend = () => {
      isListening.value = false;
    };
  }
  /* eslint-enable @typescript-eslint/no-explicit-any */

  /** 음성 인식 시작/중지 토글 */
  function toggleListening(): void {
    if (!isSupported.value) return;

    if (isListening.value) {
      recognition?.stop();
      isListening.value = false;
    } else {
      initRecognition();
      transcript.value = "";
      recognition?.start();
      isListening.value = true;
    }
  }

  /** 음성 인식 중지 */
  function stopListening(): void {
    if (isListening.value) {
      recognition?.stop();
      isListening.value = false;
    }
  }

  // 컴포넌트 해제 시 정리
  onBeforeUnmount(() => {
    stopListening();
    recognition = null;
  });

  return {
    isSupported,
    isListening,
    transcript,
    toggleListening,
    stopListening,
  };
}
