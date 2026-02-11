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
export interface ArticleSummary {
  id: number;
  title: string;
  summary: string;
  writer: string;
  writeDate: string;
  category: ArticleCategory;
  imageUrl?: string;
  source: NewsSource;
  keywords: string[];
  viewCount: number;
  likeCount: number;
}

// Article Detail
export interface ArticleDetail extends ArticleSummary {
  content: string;
  url: string;
  isLiked: boolean;
  relatedStocks?: any[]; // Will be updated to RelatedStock[] after resolving circular dep or moving types
}
