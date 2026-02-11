import type { ExploreArticle } from "@/features/explore/model/types";
import {
  isRecord,
  pickInteger,
  pickNumber,
  pickString,
  toSafeAssetUrl,
} from "@/shared/lib/normalization";

export function normalizeExploreArticles(payload: unknown): ExploreArticle[] {
  if (!isRecord(payload)) {
    return [];
  }

  const data = payload.data;
  const collection = Array.isArray(data)
    ? data
    : isRecord(data) && Array.isArray(data.items)
      ? data.items
      : [];

  return collection
    .map((item): ExploreArticle | null => {
      if (!isRecord(item)) {
        return null;
      }

      const attrs = isRecord(item.attributes) ? item.attributes : item;
      const rels = isRecord(item.relationships) ? item.relationships : item;

      const id = pickInteger(item, "id") ?? pickInteger(attrs, "id");
      const title = pickString(attrs, "title");
      if (!id || !title) {
        return null;
      }

      const imageUrl = pickString(attrs, "imageUrl", "image_url");
      const sourceLogoUrl = isRecord(rels.source)
        ? pickString(rels.source, "logo_url", "logoUrl")
        : pickString(attrs, "sourceLogoUrl", "source_logo_url");

      let categoryName: string | null = null;
      if (isRecord(rels.category)) {
        categoryName = pickString(rels.category, "name", "code");
      }
      if (!categoryName) {
        categoryName = pickString(attrs, "category");
      }

      return {
        id,
        title,
        summary: pickString(attrs, "summary") ?? undefined,
        imageUrl:
          toSafeAssetUrl(imageUrl) ??
          "https://placehold.co/640x360?text=No+Image",
        sourceLogoUrl: toSafeAssetUrl(sourceLogoUrl) ?? undefined,
        sourceCount:
          pickNumber(attrs, "sourceCount", "source_count", "like_count") ?? 0,
        publishedAt:
          pickString(attrs, "publishedAt", "published_at", "write_date") ??
          "방금 전",
        category: (categoryName as ExploreArticle["category"]) ?? undefined,
      };
    })
    .filter((item): item is ExploreArticle => item !== null);
}
