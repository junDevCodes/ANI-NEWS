import { normalizeAuthPayload } from "@/entities/session/lib/mappers";
import { normalizeExploreArticles } from "@/features/explore/lib/mappers";
import { normalizeAccessToken } from "@/shared/lib/auth-tokens";
import { getApiErrorMessage } from "@/shared/lib/normalization";
import { describe, expect, it } from "vitest";

describe("serializers", () => {
  it("로그인 응답의 snake_case를 camelCase로 정규화해야 한다", () => {
    const payload = {
      message: "ok",
      data: {
        access_token: "access",
        refresh_token: "refresh",
        user: {
          id: 1,
          email: "test@example.com",
          nickname: "jun",
          created_at: "2026-02-05T00:00:00Z",
        },
      },
    };

    const normalized = normalizeAuthPayload(payload);
    expect(normalized?.data.accessToken).toBe("access");
    expect(normalized?.data.refreshToken).toBe("refresh");
    expect(normalized?.data.user.username).toBe("jun");
  });

  it("nickname이 비어도 이메일 앞부분으로 사용자명을 보정해야 한다", () => {
    const payload = {
      data: {
        access_token: "access",
        refresh_token: "refresh",
        user: {
          id: 10,
          email: "fallback@example.com",
          nickname: "",
          date_joined: "2026-02-06T00:00:00Z",
        },
      },
    };

    const normalized = normalizeAuthPayload(payload);
    expect(normalized?.data.user.username).toBe("fallback");
    expect(normalized?.data.user.createdAt).toBe("2026-02-06T00:00:00Z");
  });

  it("문자열 숫자 ID도 정수 ID로 허용해야 한다", () => {
    const payload = {
      data: {
        access_token: "access",
        refresh_token: "refresh",
        user: {
          id: "7",
          email: "test@example.com",
          username: "jun",
        },
      },
    };

    const normalized = normalizeAuthPayload(payload);
    expect(normalized?.data.user.id).toBe(7);
  });

  it("잘못된 로그인 응답은 null을 반환해야 한다", () => {
    const payload = { data: { access_token: "only-access" } };
    expect(normalizeAuthPayload(payload)).toBeNull();
  });

  it("액세스 토큰 추출은 snake_case/camelCase를 모두 지원해야 한다", () => {
    expect(normalizeAccessToken({ data: { access_token: "token-a" } })).toBe(
      "token-a",
    );
    expect(normalizeAccessToken({ data: { accessToken: "token-b" } })).toBe(
      "token-b",
    );
  });

  it("기사 응답을 ExploreArticle 배열로 정규화해야 한다", () => {
    const payload = {
      data: [
        {
          id: 1,
          title: "기사 제목",
          image_url: "https://example.com/image.png",
          source_logo_url: "https://example.com/logo.png",
          write_date: "2026-02-05T00:00:00Z",
          category: "경제",
        },
      ],
    };

    const normalized = normalizeExploreArticles(payload);
    expect(normalized).toHaveLength(1);
    expect(normalized[0].title).toBe("기사 제목");
    expect(normalized[0].imageUrl).toBe("https://example.com/image.png");
  });

  it("상대 경로 이미지 URL을 절대 URL로 변환해야 한다", () => {
    const payload = {
      data: [{ id: "3", title: "기사", image_url: "/media/article.png" }],
    };

    const normalized = normalizeExploreArticles(payload);
    expect(normalized).toHaveLength(1);
    expect(normalized[0].imageUrl).toContain("/media/article.png");
  });

  it("위험한 URL은 플레이스홀더로 대체해야 한다", () => {
    const payload = {
      data: [{ id: 1, title: "기사", image_url: "javascript:alert(1)" }],
    };

    const normalized = normalizeExploreArticles(payload);
    expect(normalized[0].imageUrl).toContain("placehold.co");
  });

  it("백엔드 표준 에러 포맷에서 사용자 메시지를 추출해야 한다", () => {
    const error = {
      response: {
        data: {
          success: false,
          error: {
            code: "AUTH_INVALID_CREDENTIALS",
            message: "이메일 또는 비밀번호가 올바르지 않습니다.",
            details: [],
          },
        },
      },
    };

    expect(getApiErrorMessage(error)).toBe(
      "이메일 또는 비밀번호가 올바르지 않습니다.",
    );
  });
});
