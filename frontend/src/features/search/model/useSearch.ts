/**
 * 검색 관리 Composable
 * AI 검색 입력 및 실행 로직
 */
import {
  SUGGESTION_TAGS,
  useSearchStore,
} from "@/features/search/model/searchStore";
import { computed, ref, watch } from "vue";

/**
 * 검색 기능 훅
 * @returns 검색 관련 상태 및 메서드
 */
export function useSearch() {
  const searchStore = useSearchStore();

  // ============================================
  // Local State
  // ============================================

  /** 텍스트 입력 참조 (자동 높이 조절용) */
  const textareaRef = ref<HTMLTextAreaElement | null>(null);

  // ============================================
  // Computed (Store 연결)
  // ============================================

  /** 현재 검색어 */
  const query = computed({
    get: () => searchStore.query,
    set: (value: string) => searchStore.setQuery(value),
  });

  /** 로딩 상태 */
  const isLoading = computed(() => searchStore.isLoading);

  /** 스트리밍 상태 */
  const isStreaming = computed(() => searchStore.isStreaming);

  /** 에러 메시지 */
  const error = computed(() => searchStore.error);

  /** 검색어가 비어있는지 여부 */
  const isQueryEmpty = computed(() => searchStore.isQueryEmpty);

  /** 검색 버튼 비활성화 여부 */
  const isSearchDisabled = computed(() => {
    return isQueryEmpty.value || isLoading.value || isStreaming.value;
  });

  /** 스트리밍 중인 응답 */
  const streamingResponse = computed(() => searchStore.streamingResponse);

  /** 대화 메시지 목록 */
  const messages = computed(() => searchStore.messages);

  /** 추천 태그 목록 */
  const suggestionTags = SUGGESTION_TAGS;

  // ============================================
  // Methods
  // ============================================

  /**
   * 검색 실행
   */
  async function handleSearch(): Promise<void> {
    if (isSearchDisabled.value) return;
    await searchStore.search(query.value);
    // 검색 후 입력창 초기화
    searchStore.clearQuery();
    resetTextareaHeight();
  }

  /**
   * 추천 태그 클릭 처리
   * @param tagLabel - 클릭된 태그의 라벨
   */
  async function handleTagClick(tagLabel: string): Promise<void> {
    searchStore.setQuery(tagLabel);
    await handleSearch();
  }

  /**
   * 엔터키 처리 (Shift+Enter는 줄바꿈)
   * @param event - 키보드 이벤트
   */
  function handleKeyDown(event: KeyboardEvent): void {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      handleSearch();
    }
  }

  /**
   * 텍스트 입력 시 높이 자동 조절
   */
  function adjustTextareaHeight(): void {
    if (textareaRef.value) {
      textareaRef.value.style.height = "auto";
      textareaRef.value.style.height = `${Math.min(textareaRef.value.scrollHeight, 200)}px`;
    }
  }

  /**
   * 텍스트 영역 높이 초기화
   */
  function resetTextareaHeight(): void {
    if (textareaRef.value) {
      textareaRef.value.style.height = "auto";
    }
  }

  /**
   * 새 대화 시작
   */
  function startNewChat(): void {
    searchStore.startNewSession();
    resetTextareaHeight();
  }

  // ============================================
  // Watchers
  // ============================================

  // 검색어 변경 시 높이 자동 조절
  watch(query, () => {
    adjustTextareaHeight();
  });

  return {
    // Refs
    textareaRef,
    // 상태
    query,
    isLoading,
    isStreaming,
    error,
    isQueryEmpty,
    isSearchDisabled,
    streamingResponse,
    messages,
    suggestionTags,
    // 메서드
    handleSearch,
    handleTagClick,
    handleKeyDown,
    adjustTextareaHeight,
    startNewChat,
  };
}
