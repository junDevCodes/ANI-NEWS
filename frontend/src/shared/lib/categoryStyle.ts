import type { ArticleCategory } from "@/entities/article/model/types";

export interface CategoryStyle {
  icon: string;
  gradient: string;
}

const CATEGORY_MAP: Record<string, CategoryStyle> = {
  경제:       { icon: "trending_up",         gradient: "from-blue-500 to-blue-700" },
  산업:       { icon: "factory",             gradient: "from-blue-600 to-slate-700" },
  스포츠:     { icon: "sports_soccer",       gradient: "from-emerald-500 to-teal-700" },
  IT_과학:    { icon: "memory",              gradient: "from-violet-500 to-purple-700" },
  정치:       { icon: "account_balance",     gradient: "from-indigo-500 to-indigo-800" },
  사회일반:   { icon: "groups",              gradient: "from-slate-500 to-slate-700" },
  국제:       { icon: "public",              gradient: "from-cyan-500 to-blue-700" },
  건강:       { icon: "favorite",            gradient: "from-rose-400 to-rose-600" },
  교육:       { icon: "school",              gradient: "from-amber-400 to-amber-600" },
  문화:       { icon: "palette",             gradient: "from-pink-400 to-pink-600" },
  사건사고:   { icon: "warning",             gradient: "from-red-500 to-red-700" },
  여성복지:   { icon: "volunteer_activism",  gradient: "from-pink-500 to-rose-600" },
  여행레저:   { icon: "flight",              gradient: "from-teal-400 to-teal-600" },
  연예:       { icon: "movie",               gradient: "from-fuchsia-500 to-fuchsia-700" },
  지역:       { icon: "location_on",         gradient: "from-emerald-400 to-emerald-600" },
  취미:       { icon: "interests",           gradient: "from-orange-400 to-orange-600" },
  라이프스타일: { icon: "self_improvement",   gradient: "from-violet-400 to-violet-600" },
};

const DEFAULT_STYLE: CategoryStyle = {
  icon: "article",
  gradient: "from-slate-400 to-slate-600",
};

export function getCategoryStyle(category?: ArticleCategory | string): CategoryStyle {
  if (!category) return DEFAULT_STYLE;
  return CATEGORY_MAP[category] ?? DEFAULT_STYLE;
}
