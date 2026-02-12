export interface ApiResponse<T> {
  message: string;
  data: T;
  _links?: HateoasLinks;
  _meta?: any;
}

export interface HateoasLinks {
  self: string;
  next?: string | null;
  prev?: string | null;
  [key: string]: string | null | undefined;
}

export interface PaginationInfo {
  totalCount: number;
  totalPages: number;
  currentPage: number;
  limit: number;
  hasNext: boolean;
  nextCursor?: string;
}

export interface PaginatedResponse<T> {
  message: string;
  data: {
    items: T[];
    pagination: PaginationInfo;
  };
  _links?: HateoasLinks;
  _meta?: any;
}

export interface ApiError {
  message: string;
  code: string;
  details?: Record<string, string[]>;
}
