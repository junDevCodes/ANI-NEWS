/**
 * 채팅 스토어
 * AI 채팅 세션 및 메시지 상태를 관리한다.
 */
import {
  deleteChatSession,
  fetchChatSessionDetail,
  fetchChatSessions,
} from "@/entities/chat/api/chatApi";
import type {
  ChatAttachment,
  ChatMessage,
  ChatReference,
  ChatSession,
  PipelineStatus,
  PipelineStep,
} from "@/entities/chat/model/types";
import { batchSummarizeArticles } from "@/entities/article/api/articleApi";
import { getApiErrorMessage } from "@/shared/api/client";
import { useSSEStream } from "@/shared/lib/hooks/useSSEStream";
import { logError, logInfo, logWarn } from "@/shared/lib/logger";
import { defineStore } from "pinia";
import { computed, ref } from "vue";

const MAX_STREAMING_LENGTH = 20_000;
/** 멀티모달(파일 업로드) SSE 타임아웃 (120초 — 대용량 파일 업로드 고려) */
const MULTIMODAL_TIMEOUT_MS = 120_000;

interface SSEEventData {
  token?: string;
  session_id?: number;
  sessionId?: number;
  title?: string;
  url?: string;
  article_id?: number;
  category?: string;
  source?: string;
  rank?: number;
  error?: string;
  message?: string;
  // status 이벤트 필드
  step?: PipelineStep;
  keywords?: string[];
  count?: number;
  // done 이벤트 필드
  intent?: string;
  articles_count?: number;
  // attachments 이벤트 필드
  files?: Array<{
    name?: string;
    mime_type?: string;
    size?: number;
    thumbnail_base64?: string;
  }>;
}

export const useChatStore = defineStore("chat", () => {
  const inputMessage = ref("");
  const currentSessionId = ref<number | null>(null);
  const messages = ref<ChatMessage[]>([]);
  const sessions = ref<ChatSession[]>([]);
  const streamingContent = ref("");
  const streamingReferences = ref<ChatReference[]>([]);
  const isLoading = ref(false);
  const isStreaming = ref(false);
  const isSessionsLoading = ref(false);
  const error = ref<string | null>(null);
  // RAG 파이프라인 상태 추적
  const pipelineStatus = ref<PipelineStatus>({ step: 'idle' });

  let activeRequestId = 0;
  const finalizedRequestIds = new Set<number>();
  const sse = useSSEStream();

  const canSend = computed(
    () =>
      inputMessage.value.trim().length > 0 &&
      !isLoading.value &&
      !isStreaming.value,
  );
  const hasMessages = computed(() => messages.value.length > 0);
  const isBusy = computed(() => isLoading.value || isStreaming.value);

  async function loadSessions(): Promise<void> {
    isSessionsLoading.value = true;
    try {
      sessions.value = await fetchChatSessions();
    } catch (err) {
      logError("세션 목록 로드 실패", { reason: getApiErrorMessage(err) });
    } finally {
      isSessionsLoading.value = false;
    }
  }

  async function loadSession(sessionId: number): Promise<void> {
    if (!Number.isInteger(sessionId) || sessionId <= 0) {
      error.value = "유효하지 않은 세션 ID입니다.";
      return;
    }

    isLoading.value = true;
    error.value = null;

    try {
      const detail = await fetchChatSessionDetail(sessionId);
      currentSessionId.value = detail.id;
      messages.value = detail.messages;
      streamingContent.value = "";
      streamingReferences.value = [];
      logInfo("세션 로드 완료", {
        sessionId,
        messageCount: detail.messages.length,
      });
    } catch (err) {
      error.value = getApiErrorMessage(err);
      logError("세션 로드 실패", { sessionId, reason: error.value });
    } finally {
      isLoading.value = false;
    }
  }

  function startNewChat(): void {
    if (isStreaming.value) {
      logWarn("스트리밍 중 새 대화 시작 요청으로 연결을 종료합니다.");
      sse.abort();
    }

    activeRequestId += 1;
    currentSessionId.value = null;
    messages.value = [];
    streamingContent.value = "";
    streamingReferences.value = [];
    error.value = null;
    isLoading.value = false;
    isStreaming.value = false;
    isSessionsLoading.value = false;
    inputMessage.value = "";
    pipelineStatus.value = { step: 'idle' };
  }

  async function removeSession(sessionId: number): Promise<void> {
    try {
      await deleteChatSession(sessionId);
      sessions.value = sessions.value.filter((s) => s.id !== sessionId);

      if (currentSessionId.value === sessionId) {
        startNewChat();
      }

      logInfo("세션 삭제 완료", { sessionId });
    } catch (err) {
      logError("세션 삭제 실패", {
        sessionId,
        reason: getApiErrorMessage(err),
      });
    }
  }

  async function sendMessageWithContent(rawContent: string): Promise<void> {
    const content = rawContent.trim();
    if (!content || isBusy.value) return;

    isLoading.value = true;
    error.value = null;
    streamingContent.value = "";
    streamingReferences.value = [];
    pipelineStatus.value = { step: 'idle' };
    activeRequestId += 1;
    const requestId = activeRequestId;

    messages.value.push({
      id: generateMessageId(),
      role: "user",
      content,
      timestamp: new Date().toISOString(),
    });

    inputMessage.value = "";

    try {
      await sse.start(
        "/chat/messages",
        {
          message: content,
          stream: true,
          session_id: currentSessionId.value,
        },
        {
          onEvent(eventName: string, payload: string): boolean {
            if (requestId !== activeRequestId) return true;
            return handleSSEEvent(eventName, payload, requestId);
          },
          onError(err: Error): void {
            if (requestId !== activeRequestId) return;
            error.value = err.message;
            logError("채팅 스트리밍 오류", { reason: err.message });
          },
          onStreamStart(): void {
            if (requestId !== activeRequestId) return;
            isLoading.value = false;
            isStreaming.value = true;
          },
          onStreamEnd(): void {
            if (requestId !== activeRequestId) return;
            finalizeAssistantMessage(requestId);
          },
        },
      );
    } catch (err) {
      if (requestId !== activeRequestId) return;
      error.value = getApiErrorMessage(err);
      logError("채팅 메시지 전송 실패", { reason: error.value });
    } finally {
      if (requestId === activeRequestId) {
        isLoading.value = false;
        isStreaming.value = false;
      }
    }
  }

  async function sendMessage(): Promise<void> {
    await sendMessageWithContent(inputMessage.value);
  }

  async function sendMessageWithFiles(rawContent: string, files: File[]): Promise<void> {
    const content = rawContent.trim();
    if ((!content && files.length === 0) || isBusy.value) return;

    isLoading.value = true;
    error.value = null;
    streamingContent.value = "";
    streamingReferences.value = [];
    pipelineStatus.value = { step: "idle" };
    activeRequestId += 1;
    const requestId = activeRequestId;

    // 첨부파일 메타데이터 구성 (로컬 메시지용)
    const attachmentsMeta: ChatAttachment[] = files.map((f) => ({
      name: f.name,
      mimeType: f.type,
      size: f.size,
    }));

    messages.value.push({
      id: generateMessageId(),
      role: "user",
      content: content || "(첨부파일 분석 요청)",
      timestamp: new Date().toISOString(),
      attachments: attachmentsMeta,
    });

    inputMessage.value = "";

    // FormData 구성
    const formData = new FormData();
    formData.append("message", content);
    if (currentSessionId.value !== null) {
      formData.append("session_id", String(currentSessionId.value));
    }
    for (const file of files) {
      formData.append("files", file);
    }

    try {
      await sse.start(
        "/chat/messages/multimodal",
        formData,
        {
          onEvent(eventName: string, payload: string): boolean {
            if (requestId !== activeRequestId) return true;
            return handleSSEEvent(eventName, payload, requestId);
          },
          onError(err: Error): void {
            if (requestId !== activeRequestId) return;
            error.value = err.message;
            logError("멀티모달 채팅 스트리밍 오류", { reason: err.message });
          },
          onStreamStart(): void {
            if (requestId !== activeRequestId) return;
            isLoading.value = false;
            isStreaming.value = true;
          },
          onStreamEnd(): void {
            if (requestId !== activeRequestId) return;
            finalizeAssistantMessage(requestId);
          },
        },
        MULTIMODAL_TIMEOUT_MS,
      );
    } catch (err) {
      if (requestId !== activeRequestId) return;
      error.value = getApiErrorMessage(err);
      logError("멀티모달 채팅 전송 실패", { reason: error.value });
    } finally {
      if (requestId === activeRequestId) {
        isLoading.value = false;
        isStreaming.value = false;
      }
    }
  }

  function handleSSEEvent(
    eventName: string,
    payload: string,
    requestId: number,
  ): boolean {
    if (requestId !== activeRequestId) return true;

    let data: SSEEventData = {};
    try {
      data = JSON.parse(payload) as SSEEventData;
    } catch {
      data = { token: payload };
    }

    if (eventName === "error") {
      error.value =
        data.message ?? data.error ?? "AI 응답 처리 중 오류가 발생했습니다.";
      return true;
    }

    if (eventName === "session_created") {
      const sessionId = data.session_id ?? data.sessionId;
      if (typeof sessionId === "number" && Number.isFinite(sessionId)) {
        currentSessionId.value = sessionId;
      }
    }

    // RAG 파이프라인 상태 이벤트 핸들링
    if (eventName === "status" && data.step) {
      pipelineStatus.value = {
        step: data.step,
        keywords: data.keywords,
        category: data.category,
        count: data.count,
      };
    }

    // 서버에서 생성한 썸네일을 마지막 사용자 메시지에 반영
    if (eventName === "attachments" && data.files) {
      const lastUserMsg = [...messages.value].reverse().find((m) => m.role === "user");
      if (lastUserMsg && lastUserMsg.attachments) {
        const serverFiles = data.files;
        for (const att of lastUserMsg.attachments) {
          const match = serverFiles.find(
            (sf) => sf.name === att.name && (sf.mime_type ?? "") === att.mimeType,
          );
          if (match?.thumbnail_base64 && !att.thumbnailBase64) {
            att.thumbnailBase64 = match.thumbnail_base64;
          }
        }
      }
    }

    if (eventName === "reference" && data.title && data.url) {
      streamingReferences.value.push({
        title: data.title,
        url: data.url,
        articleId: data.article_id,
        category: data.category,
        source: data.source,
        rank: data.rank,
      });
    }

    if (typeof data.token === "string") {
      const remaining = MAX_STREAMING_LENGTH - streamingContent.value.length;
      if (remaining > 0) {
        streamingContent.value += data.token.slice(0, remaining);
      } else {
        logWarn("스트리밍 응답이 최대 길이를 초과했습니다.");
      }
    }

    const sessionId = data.session_id ?? data.sessionId;
    if (
      typeof sessionId === "number" &&
      Number.isFinite(sessionId) &&
      !currentSessionId.value
    ) {
      currentSessionId.value = sessionId;
    }

    if (eventName === "done") {
      finalizeAssistantMessage(requestId);
      return true;
    }

    return false;
  }

  function finalizeAssistantMessage(requestId: number): void {
    if (requestId !== activeRequestId) return;
    if (finalizedRequestIds.has(requestId)) return;

    finalizedRequestIds.add(requestId);
    if (finalizedRequestIds.size > 100) {
      finalizedRequestIds.clear();
      finalizedRequestIds.add(requestId);
    }

    if (streamingContent.value.trim().length > 0) {
      messages.value.push({
        id: generateMessageId(),
        role: "assistant",
        content: streamingContent.value,
        timestamp: new Date().toISOString(),
        references: [...streamingReferences.value],
      });
    }

    // 참조 기사 백그라운드 요약 트리거
    const refArticleIds = streamingReferences.value
      .map((r) => r.articleId)
      .filter((id): id is number => typeof id === "number");
    if (refArticleIds.length > 0) {
      batchSummarizeArticles(refArticleIds);
    }

    streamingContent.value = "";
    streamingReferences.value = [];
    pipelineStatus.value = { step: 'idle' };
    isStreaming.value = false;
    void loadSessions();
  }

  function generateMessageId(): string {
    return `msg-${Date.now()}-${Math.random().toString(36).slice(2, 9)}`;
  }

  return {
    inputMessage,
    currentSessionId,
    messages,
    sessions,
    streamingContent,
    streamingReferences,
    isLoading,
    isStreaming,
    isSessionsLoading,
    error,
    pipelineStatus,
    canSend,
    hasMessages,
    isBusy,
    loadSessions,
    loadSession,
    startNewChat,
    removeSession,
    sendMessageWithContent,
    sendMessage,
    sendMessageWithFiles,
    abort: () => sse.abort(),
  };
});
