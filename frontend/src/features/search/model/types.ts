export interface SearchState {
  query: string;
  isLoading: boolean;
  isStreaming: boolean;
  error: string | null;
}

export interface SuggestionTag {
  id: string;
  label: string;
  icon: string;
  iconColor: string;
}
