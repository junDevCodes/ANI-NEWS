<script setup lang="ts">
import { logInfo } from "@/shared/lib/logger";
import { Icon, TheHeader, TheSideNav } from "@/shared/ui";
import { ref } from "vue";
import { useRouter } from "vue-router";

const router = useRouter();

// Mock data - 실제로는 API에서 가져올 데이터
const article = ref({
    id: 1,
    type: "article",
    attributes: {
        title: "AI 반도체 수요 급증, 삼성전자 HBM 생산 확대",
        summary: "삼성전자가 HBM(고대역폭메모리) 생산 라인을 확대하며 AI 반도체 수요에 대응한다.",
        writer: "김기자",
        write_date: "2026-02-05T00:00:00+00:00",
        image_url: "https://dummyimage.com/600x400/000/fff",
        view_count: 1521,
        like_count: 45,
        is_liked: false,
        content: "삼성전자는 AI 반도체 시장의 급격한 성장에 대응하기 위해 HBM 생산 설비를 대폭 확대한다고 발표했다. 업계에 따르면 글로벌 AI 칩 수요는 2025년 대비 40% 이상 증가할 것으로 전망된다.",
        original_url: "https://youtu.be/dQw4w9WgXcQ"
    },
    relationships: {
        category: {
            id: 2,
            code: "IT_과학",
            name: "IT/과학"
        },
        source: {
            id: 10,
            name: "전자신문",
            domain: "www.etnews.com",
            logo_url: ""
        },
        keywords: [
            { id: 1, name: "AI" },
            { id: 2, name: "반도체" },
            { id: 3, name: "삼성전자" }
        ],
        related_articles: [
            {
                id: 11,
                title: "네이버, 자체 AI 모델 하이퍼클로바X 업데이트 발표",
                write_date: "2026-02-01T00:00:00+00:00"
            },
            {
                id: 20,
                title: "카카오, 자율주행 택시 시범 운행 시작",
                write_date: "2026-01-27T01:00:00+00:00"
            }
        ]
    }
});

function handleNotificationClick(): void {
    logInfo("상세 페이지 알림 패널 요청");
}

function handleBackClick(): void {
    router.back();
}

function handleLikeClick(): void {
    article.value.attributes.is_liked = !article.value.attributes.is_liked;
    article.value.attributes.like_count += article.value.attributes.is_liked ? 1 : -1;
    logInfo("좋아요 토글", { articleId: article.value.id, isLiked: article.value.attributes.is_liked });
}

function handleKeywordClick(keywordId: number): void {
    logInfo("키워드 클릭", { keywordId });
}

function handleRelatedArticleClick(articleId: number): void {
    logInfo("관련 기사 클릭", { articleId });
}

function handleOriginalUrlClick(): void {
    window.open(article.value.attributes.original_url, '_blank');
}

function formatDate(dateString: string): string {
    const date = new Date(dateString);
    const now = new Date();
    const diffMs = now.getTime() - date.getTime();
    const diffHours = Math.floor(diffMs / (1000 * 60 * 60));
    const diffDays = Math.floor(diffHours / 24);

    if (diffHours < 24) {
        return `${diffHours}시간 전`;
    } else if (diffDays < 7) {
        return `${diffDays}일 전`;
    } else {
        return date.toLocaleDateString('ko-KR', { year: 'numeric', month: 'long', day: 'numeric' });
    }
}
</script>

<template>
    <div
        class="mesh-bg font-sans h-screen overflow-y-hidden text-slate-900 dark:text-slate-100 flex flex-col transition-colors duration-150">
        <TheHeader @notification-click="handleNotificationClick" />

        <main class="flex-1 overflow-y-auto">
            <div class="max-w-[900px] mx-auto px-6 lg:px-10 py-8">
                <!-- 뒤로 가기 버튼 -->
                <button @click="handleBackClick"
                    class="flex items-center gap-2 mb-6 text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white transition-colors group">
                    <Icon name="arrow_back" class="text-xl group-hover:-translate-x-1 transition-transform" />
                    <span class="text-sm font-medium">뒤로 가기</span>
                </button>

                <!-- 카테고리 배지 -->
                <div class="mb-4">
                    <span
                        class="inline-flex items-center px-3 py-1 rounded-full text-xs font-semibold bg-primary/10 text-primary">
                        {{ article.relationships.category.name }}
                    </span>
                </div>

                <!-- 제목 -->
                <h1 class="text-4xl font-bold tracking-tight text-slate-900 dark:text-white leading-tight mb-6">
                    {{ article.attributes.title }}
                </h1>

                <!-- 메타 정보 -->
                <div
                    class="flex items-center justify-between mb-8 pb-6 border-b border-slate-200/50 dark:border-white/5">
                    <div class="flex items-center gap-4">
                        <!-- 출처 정보 -->
                        <div class="flex items-center gap-2">
                            <div v-if="article.relationships.source.logo_url"
                                class="w-8 h-8 rounded-full bg-slate-100 dark:bg-slate-800 flex items-center justify-center overflow-hidden">
                                <img :src="article.relationships.source.logo_url"
                                    :alt="article.relationships.source.name" class="w-full h-full object-cover" />
                            </div>
                            <div v-else
                                class="w-8 h-8 rounded-full bg-slate-100 dark:bg-slate-800 flex items-center justify-center">
                                <span class="material-symbols-outlined text-slate-400 text-sm">article</span>
                            </div>
                            <div class="flex flex-col">
                                <span class="text-sm font-semibold text-slate-900 dark:text-white">{{
                                    article.relationships.source.name }}</span>
                                <span class="text-xs text-slate-500">{{ article.attributes.writer }}</span>
                            </div>
                        </div>

                        <!-- 구분선 -->
                        <div class="w-px h-8 bg-slate-200 dark:bg-slate-700"></div>

                        <!-- 날짜 및 조회수 -->
                        <div class="flex items-center gap-4 text-xs text-slate-500">
                            <div class="flex items-center gap-1">
                                <span class="material-symbols-outlined text-xs">schedule</span>
                                <span>{{ formatDate(article.attributes.write_date) }}</span>
                            </div>
                            <div class="flex items-center gap-1">
                                <span class="material-symbols-outlined text-xs">visibility</span>
                                <span>{{ article.attributes.view_count.toLocaleString() }}</span>
                            </div>
                        </div>
                    </div>

                    <!-- 액션 버튼 -->
                    <div class="flex items-center gap-3">
                        <button @click="handleLikeClick"
                            class="flex items-center gap-1 px-3 py-1.5 rounded-full transition-colors" :class="article.attributes.is_liked
                                ? 'bg-red-50 dark:bg-red-900/20 text-red-500'
                                : 'bg-slate-100 dark:bg-slate-800 text-slate-400 hover:text-red-500'">
                            <span class="material-symbols-outlined text-lg"
                                :class="{ 'fill-current': article.attributes.is_liked }">
                                favorite
                            </span>
                            <span class="text-sm font-medium">{{ article.attributes.like_count }}</span>
                        </button>
                        <button
                            class="p-2 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-400 hover:text-slate-900 dark:hover:text-white transition-colors">
                            <span class="material-symbols-outlined text-lg">share</span>
                        </button>
                        <button
                            class="p-2 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-400 hover:text-slate-900 dark:hover:text-white transition-colors">
                            <span class="material-symbols-outlined text-lg">more_horiz</span>
                        </button>
                    </div>
                </div>

                <!-- 대표 이미지 -->
                <div v-if="article.attributes.image_url" class="mb-8 rounded-2xl overflow-hidden shadow-lg">
                    <img :src="article.attributes.image_url" :alt="article.attributes.title"
                        class="w-full h-auto object-cover" />
                </div>

                <!-- 요약 -->
                <div v-if="article.attributes.summary"
                    class="mb-8 p-6 rounded-xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
                    <p class="text-lg leading-relaxed text-slate-700 dark:text-slate-300 font-medium">
                        {{ article.attributes.summary }}
                    </p>
                </div>

                <!-- 본문 -->
                <div class="mb-10 prose prose-slate dark:prose-invert max-w-none">
                    <p class="text-base leading-relaxed text-slate-700 dark:text-slate-300 whitespace-pre-line">
                        {{ article.attributes.content }}
                    </p>
                </div>

                <!-- 키워드 -->
                <div v-if="article.relationships.keywords.length > 0" class="mb-8">
                    <h3 class="text-sm font-semibold text-slate-500 dark:text-slate-400 mb-3">관련 키워드</h3>
                    <div class="flex flex-wrap gap-2">
                        <button v-for="keyword in article.relationships.keywords" :key="keyword.id"
                            @click="handleKeywordClick(keyword.id)"
                            class="px-4 py-2 rounded-full bg-slate-100 dark:bg-slate-800 text-sm font-medium text-slate-700 dark:text-slate-300 hover:bg-primary/10 hover:text-primary transition-colors">
                            #{{ keyword.name }}
                        </button>
                    </div>
                </div>

                <!-- 원문 보기 -->
                <div
                    class="mb-10 p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-900/50">
                    <button @click="handleOriginalUrlClick"
                        class="flex items-center gap-2 text-sm font-medium text-primary hover:underline">
                        <span class="material-symbols-outlined text-lg">open_in_new</span>
                        <span>원문 기사 보기 ({{ article.relationships.source.domain }})</span>
                    </button>
                </div>

                <!-- 관련 기사 -->
                <div v-if="article.relationships.related_articles.length > 0"
                    class="pt-8 border-t border-slate-200/50 dark:border-white/5">
                    <h2 class="text-2xl font-bold text-slate-900 dark:text-white mb-6">관련 기사</h2>
                    <div class="space-y-4">
                        <article v-for="relatedArticle in article.relationships.related_articles"
                            :key="relatedArticle.id" @click="handleRelatedArticleClick(relatedArticle.id)"
                            class="group cursor-pointer p-4 rounded-xl hover:bg-slate-50 dark:hover:bg-slate-900 transition-colors">
                            <h3
                                class="text-lg font-semibold text-slate-900 dark:text-white group-hover:text-primary transition-colors mb-2">
                                {{ relatedArticle.title }}
                            </h3>
                            <div class="flex items-center gap-2 text-xs text-slate-400">
                                <span class="material-symbols-outlined text-xs">schedule</span>
                                <span>{{ formatDate(relatedArticle.write_date) }}</span>
                            </div>
                        </article>
                    </div>
                </div>
            </div>
        </main>

        <TheSideNav />
    </div>
</template>
