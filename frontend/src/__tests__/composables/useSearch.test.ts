/**
 * useSearch Composable 테스트
 */
import { SUGGESTION_TAGS } from "@/features/search/model/searchStore";
import { useSearch } from "@/features/search/model/useSearch";
import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it } from "vitest";

describe("useSearch", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
  });

  describe("초기 상태", () => {
    it("query가 빈 문자열이어야 한다", () => {
      const { query } = useSearch();
      expect(query.value).toBe("");
    });

    it("isLoading이 false여야 한다", () => {
      const { isLoading } = useSearch();
      expect(isLoading.value).toBe(false);
    });

    it("isStreaming이 false여야 한다", () => {
      const { isStreaming } = useSearch();
      expect(isStreaming.value).toBe(false);
    });

    it("error가 null이어야 한다", () => {
      const { error } = useSearch();
      expect(error.value).toBeNull();
    });

    it("isQueryEmpty가 true여야 한다", () => {
      const { isQueryEmpty } = useSearch();
      expect(isQueryEmpty.value).toBe(true);
    });

    it("isSearchDisabled가 true여야 한다", () => {
      const { isSearchDisabled } = useSearch();
      expect(isSearchDisabled.value).toBe(true);
    });

    it("messages가 빈 배열이어야 한다", () => {
      const { messages } = useSearch();
      expect(messages.value).toHaveLength(0);
    });

    it("suggestionTags가 정의되어야 한다", () => {
      const { suggestionTags } = useSearch();
      expect(suggestionTags).toBeDefined();
      expect(suggestionTags).toEqual(SUGGESTION_TAGS);
    });
  });

  describe("query v-model", () => {
    it("query 값을 설정할 수 있어야 한다", () => {
      const { query } = useSearch();
      query.value = "테스트 검색어";
      expect(query.value).toBe("테스트 검색어");
    });

    it("query 변경 시 isQueryEmpty가 업데이트되어야 한다", () => {
      const { query, isQueryEmpty } = useSearch();
      expect(isQueryEmpty.value).toBe(true);

      query.value = "검색어";
      expect(isQueryEmpty.value).toBe(false);
    });

    it("query 변경 시 isSearchDisabled가 업데이트되어야 한다", () => {
      const { query, isSearchDisabled } = useSearch();
      expect(isSearchDisabled.value).toBe(true);

      query.value = "검색어";
      expect(isSearchDisabled.value).toBe(false);
    });
  });

  describe("handleKeyDown", () => {
    it("Enter 키 입력을 처리할 수 있어야 한다", () => {
      const { handleKeyDown } = useSearch();
      expect(typeof handleKeyDown).toBe("function");
    });
  });

  describe("startNewChat", () => {
    it("새 대화를 시작할 수 있어야 한다", () => {
      const { query, startNewChat } = useSearch();
      query.value = "이전 검색어";

      startNewChat();

      expect(query.value).toBe("");
    });
  });

  describe("textareaRef", () => {
    it("textareaRef가 정의되어야 한다", () => {
      const { textareaRef } = useSearch();
      expect(textareaRef).toBeDefined();
      expect(textareaRef.value).toBeNull();
    });
  });
});
