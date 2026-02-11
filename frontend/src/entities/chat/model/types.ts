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
  category?: string;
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
