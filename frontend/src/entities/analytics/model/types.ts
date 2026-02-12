export interface AnalyticsSummary {
  monthlyArticleCount: number;
  topCategory: string | null;
  totalReadingMinutes: number;
  readingStreak: number;
}

export interface InterestDistributionItem {
  category: string;
  ratio: number;
  color: string;
}

export interface TimelineItem {
  id: number;
  title: string;
  category: string;
  readDurationMinutes: number;
  viewedAt: string;
  thumbnailUrl?: string | null;
}

export interface KeywordCloudItem {
  keyword: string;
  weight: number;
  color?: string;
}

export interface AnalyticsOverview {
  summary: AnalyticsSummary;
  interestDistribution: InterestDistributionItem[];
  timeline: TimelineItem[];
  keywordCloud: KeywordCloudItem[];
}
