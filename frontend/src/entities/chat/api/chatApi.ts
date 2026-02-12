/**
 * 채팅 API 서비스 모듈
 *
 * 채팅 세션 목록, 상세, 삭제 관련 REST API를 호출합니다.
 * SSE 스트리밍은 chatStore에서 useSSEStream을 직접 사용합니다.
 */

import type {
  ChatMessage,
  ChatSession,
  ChatSessionDetail,
} from "@/entities/chat/model/types";
import { apiClient } from "@/shared/api/client";

// ============================================
// snake_case → camelCase 정규화
// ============================================

interface RawSession {
  id: number;
  title: string;
  message_count?: number;
  messageCount?: number;
  created_at?: string;
  createdAt?: string;
  updated_at?: string;
  updatedAt?: string;
  is_active?: boolean;
  isActive?: boolean;
  messages?: RawMessage[];
}

interface RawAttachment {
  name?: string;
  mime_type?: string;
  mimeType?: string;
  size?: number;
  thumbnail_base64?: string;
  thumbnailBase64?: string;
}

interface RawMessage {
  id?: string | number;
  role: "user" | "assistant";
  content: string;
  timestamp?: string;
  created_at?: string;
  createdAt?: string;
  referenced_articles?: RawReference[];
  referencedArticles?: RawReference[];
  attachments?: RawAttachment[];
}

interface RawReference {
  id: number;
  title: string;
  url?: string;
  summary?: string;
  writer?: string;
  write_date?: string;
  writeDate?: string;
  category?: string;
  image_url?: string;
  imageUrl?: string;
  source?: { id: number; name: string };
  keywords?: string[];
  view_count?: number;
  viewCount?: number;
  like_count?: number;
  likeCount?: number;
}

/** 세션 정규화 */
function normalizeSession(raw: RawSession): ChatSession {
  return {
    id: raw.id,
    title: raw.title,
    messageCount: raw.message_count ?? raw.messageCount ?? 0,
    createdAt: raw.created_at ?? raw.createdAt ?? "",
    updatedAt: raw.updated_at ?? raw.updatedAt ?? "",
  };
}

/** 메시지 정규화 */
function normalizeMessage(raw: RawMessage): ChatMessage {
  const articles = raw.referenced_articles ?? raw.referencedArticles ?? [];
  // 첨부파일 snake_case → camelCase 정규화
  const attachments = (raw.attachments ?? []).map((a) => ({
    name: a.name ?? "",
    mimeType: a.mime_type ?? a.mimeType ?? "",
    size: a.size ?? 0,
    thumbnailBase64: a.thumbnail_base64 ?? a.thumbnailBase64,
  }));

  return {
    id: String(
      raw.id ?? `msg-${Date.now()}-${Math.random().toString(36).slice(2, 9)}`,
    ),
    role: raw.role,
    content: raw.content,
    timestamp:
      raw.timestamp ??
      raw.created_at ??
      raw.createdAt ??
      new Date().toISOString(),
    references: articles
      .filter((a) => typeof a.url === "string" && a.url.length > 0)
      .map((a) => ({
        title: a.title,
        url: a.url as string,
        category: a.category,
      })),
    referencedArticles: articles.map((a) => ({
      id: a.id,
      title: a.title,
      writer: a.writer ?? "Unknown",
      write_date: a.write_date ?? a.writeDate ?? new Date().toISOString(),
      category_name: a.category ?? "전체",
      category: a.category ?? "전체",
      content: a.summary ?? "", // Use summary as content snippet
      url: a.url ?? "",
      image_url: a.image_url ?? a.imageUrl ?? "",
      keywords: a.keywords ?? [],
      title_highlight: null,
      content_highlight: null,
      relevance_score: 0,
    })),
    attachments: attachments.length > 0 ? attachments : undefined,
  };
}

/** 세션 상세 정규화 */
function normalizeSessionDetail(raw: RawSession): ChatSessionDetail {
  return {
    ...normalizeSession(raw),
    isActive: raw.is_active ?? raw.isActive ?? true,
    messages: (raw.messages ?? []).map(normalizeMessage),
  };
}

// ============================================
// API 함수
// ============================================

/** 채팅 세션 목록 조회 */
export async function fetchChatSessions(): Promise<ChatSession[]> {
  const response = await apiClient.get("/chat/sessions");
  const rawData = response.data?.data ?? response.data ?? [];
  const sessions: RawSession[] = Array.isArray(rawData)
    ? rawData
    : (rawData.items ?? []);
  return sessions.map(normalizeSession);
}

/** 채팅 세션 상세 조회 */
export async function fetchChatSessionDetail(
  sessionId: number,
): Promise<ChatSessionDetail> {
  const response = await apiClient.get(`/chat/sessions/${sessionId}`);
  const raw: RawSession = response.data?.data ?? response.data;
  return normalizeSessionDetail(raw);
}

/** 채팅 세션 삭제 */
export async function deleteChatSession(sessionId: number): Promise<void> {
  await apiClient.delete(`/chat/sessions/${sessionId}/delete`);
}
