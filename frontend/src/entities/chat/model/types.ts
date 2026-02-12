import { ArticleSummary } from "@/entities/article/model/types";

/** 첨부파일 메타데이터 (서버 저장용) */
export interface ChatAttachment {
  name: string;
  mimeType: string;
  size: number;
  thumbnailBase64?: string;
}

/** 전송 대기 중인 첨부파일 (프론트엔드 로컬 상태) */
export interface PendingAttachment {
  id: string;
  file: File;
  mimeType: string;
  size: number;
  previewUrl?: string;
  error?: string;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  timestamp: string;
  references?: ChatReference[];
  referencedArticles?: ArticleSummary[];
  /** 메시지에 첨부된 파일 메타데이터 */
  attachments?: ChatAttachment[];
}

export interface ChatSession {
  id: number;
  title: string;
  messageCount: number;
  createdAt: string;
  updatedAt: string;
}

export interface ChatReference {
  title: string;
  url: string;
  /** 내부 기사 ID (내부 링크용) */
  articleId?: number;
  category?: string;
  source?: string;
  rank?: number;
}

/** RAG 파이프라인 상태 (SSE status 이벤트용) */
export type PipelineStep = 'intent_analysis' | 'searching' | 'articles_found' | 'generating' | 'idle';

export interface PipelineStatus {
  step: PipelineStep;
  keywords?: string[];
  category?: string;
  count?: number;
}

export interface ChatSessionDetail extends ChatSession {
  isActive: boolean;
  messages: ChatMessage[];
}

export interface ChatMessageRequest {
  message: string;
  session_id?: number | null;
  context?: string;
}
