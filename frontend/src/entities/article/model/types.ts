// News Source
export interface NewsSource {
  id: number;
  name: string;
  logoUrl?: string;
}

export type ArticleCategory =
  | "전체"
  | "IT_과학"
  | "건강"
  | "경제"
  | "교육"
  | "국제"
  | "라이프스타일"
  | "문화"
  | "사건사고"
  | "사회일반"
  | "산업"
  | "스포츠"
  | "여성복지"
  | "여행레저"
  | "연예"
  | "정치"
  | "지역"
  | "취미";

// Article Summary
// Article Summary
export interface ArticleSummary {
  id: number;
  title: string;
  writer: string;
  write_date: string;
  category_name: string;
  category: string; // "생활문화" (string in JSON example) vs ArticleCategory enum? JSON says string.
  content: string;
  url: string;
  image_url: string;
  keywords: string[];
  title_highlight: string | null;
  content_highlight: string | null;
  relevance_score?: number;
}

// Article Detail
export interface ArticleDetail extends ArticleSummary {
  content: string;
  url: string;
  isLiked: boolean;
  relatedStocks?: any[]; // Will be updated to RelatedStock[] after resolving circular dep or moving types
}

// ============================================
// AI Summary Structured Types
// ============================================

export interface AiSummaryKeyFact {
  label: string;
  value: string;
  change: 'up' | 'down' | 'neutral';
}

export interface AiSummaryStructured {
  headline: string;
  summary: string;
  key_facts: AiSummaryKeyFact[];
  key_points: string[];
}

// ============================================
// API Response Types (Backend Structure)
// ============================================

/**
 * 뉴스 상세 API 응답 타입
 * 백엔드 응답 구조를 그대로 정의 (snake_case)
 */
export interface ArticleDetailApiResponse {
  success: boolean;
  data: {
    id: number;
    type: string;
    attributes: {
      title: string;
      summary: string;
      writer: string;
      write_date: string;
      image_url: string;
      view_count: number;
      like_count: number;
      is_liked: boolean;
      content: string;
      original_url: string;
      ai_summary: string | null;
    };
    relationships: {
      category: {
        id: number;
        code: string;
        name: string;
      };
      source: {
        id: number;
        name: string;
        domain: string;
        logo_url: string;
      };
      keywords: Array<{
        id: number;
        name: string;
      }>;
      related_articles: Array<{
        id: number;
        title: string;
        write_date: string;
      }>;
    };
  };
  meta: {
    request_id: string;
    timestamp: string;
  };
  attributes: {
    ai_summary: string | null;
  }
}
