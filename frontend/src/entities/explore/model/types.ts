import { ArticleCategory } from "@/entities/article/model/types";

export interface ExploreTab {
  id: string;
  label: string;
  hasDropdown?: boolean;
}

export interface WeatherInfo {
  location: string;
  temperature: number;
  condition: string;
  conditionIcon: string;
  high: number;
  low: number;
}

export interface ExploreArticle {
  id: number;
  title: string;
  summary?: string;
  imageUrl: string;
  sourceLogoUrl?: string;
  publishedAt: string;
  category?: ArticleCategory;
  isLiked: boolean;
  likeCount: number;
}
