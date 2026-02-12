import { ArticleSummary } from "@/entities/article/model/types";

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  timestamp: string;
  references?: ChatReference[];
  referencedArticles?: ArticleSummary[];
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
