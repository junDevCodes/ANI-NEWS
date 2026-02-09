import type { LoginResponse, User, ExploreArticle } from '@/types'

type UnknownRecord = Record<string, unknown>

function isRecord(value: unknown): value is UnknownRecord {
  return typeof value === 'object' && value !== null
}

function pickString(record: UnknownRecord, ...keys: string[]): string | null {
  for (const key of keys) {
    const value = record[key]
    if (typeof value === 'string') {
      const trimmed = value.trim()
      if (trimmed.length > 0) {
        return trimmed
      }
    }
  }
  return null
}

function toFiniteNumber(value: unknown): number | null {
  if (typeof value === 'number' && Number.isFinite(value)) {
    return value
  }

  if (typeof value === 'string' && value.trim().length > 0) {
    const parsed = Number(value)
    if (Number.isFinite(parsed)) {
      return parsed
    }
  }

  return null
}

function pickNumber(record: UnknownRecord, ...keys: string[]): number | null {
  for (const key of keys) {
    const value = toFiniteNumber(record[key])
    if (value !== null) {
      return value
    }
  }
  return null
}

function pickInteger(record: UnknownRecord, ...keys: string[]): number | null {
  const numberValue = pickNumber(record, ...keys)
  if (numberValue === null || !Number.isInteger(numberValue)) {
    return null
  }
  return numberValue
}

export function normalizeAuthPayload(payload: unknown): LoginResponse | null {
  if (!isRecord(payload)) {
    return null
  }

  const data = isRecord(payload.data) ? payload.data : payload
  const rawUser = isRecord(data.user) ? data.user : null
  if (!rawUser) {
    return null
  }

  const id = pickInteger(rawUser, 'id')
  const email = pickString(rawUser, 'email')
  const username = pickString(rawUser, 'username', 'nickname') ?? email?.split('@')[0] ?? null
  const createdAt = pickString(rawUser, 'createdAt', 'created_at', 'date_joined') ?? new Date(0).toISOString()

  const tokens = isRecord(data.tokens) ? data.tokens : data
  const accessToken = pickString(tokens, 'accessToken', 'access_token')
  const refreshToken = pickString(tokens, 'refreshToken', 'refresh_token')

  if (!id || !email || !username || !accessToken || !refreshToken) {
    return null
  }

  const user: User = {
    id,
    email,
    username,
    createdAt,
    profileImageUrl: pickString(rawUser, 'profileImageUrl', 'profile_image_url') ?? undefined
  }

  return {
    message: pickString(payload, 'message') ?? 'ok',
    data: {
      user,
      accessToken,
      refreshToken
    }
  }
}

export function normalizeAccessToken(payload: unknown): string | null {
  if (!isRecord(payload)) {
    return null
  }

  const data = isRecord(payload.data) ? payload.data : payload
  const tokens = isRecord(data.tokens) ? data.tokens : data
  return pickString(tokens, 'accessToken', 'access_token')
}

export function normalizeRefreshToken(payload: unknown): string | null {
  if (!isRecord(payload)) {
    return null
  }

  const data = isRecord(payload.data) ? payload.data : payload
  const tokens = isRecord(data.tokens) ? data.tokens : data
  return pickString(tokens, 'refreshToken', 'refresh_token')
}

function isSafeHttpUrl(value: string | null): boolean {
  if (!value) {
    return false
  }

  try {
    const parsed = new URL(value)
    return parsed.protocol === 'http:' || parsed.protocol === 'https:'
  } catch {
    return false
  }
}

function toSafeAssetUrl(value: string | null): string | null {
  if (!value) {
    return null
  }

  if (value.startsWith('/')) {
    const baseUrl = import.meta.env.VITE_API_BASE_URL
    if (typeof baseUrl === 'string' && baseUrl.length > 0) {
      try {
        return new URL(value, baseUrl).toString()
      } catch {
        return null
      }
    }

    if (typeof window !== 'undefined') {
      return `${window.location.origin}${value}`
    }

    return null
  }

  return isSafeHttpUrl(value) ? value : null
}

export function normalizeExploreArticles(payload: unknown): ExploreArticle[] {
  if (!isRecord(payload)) {
    return []
  }

  const data = payload.data
  const collection = Array.isArray(data)
    ? data
    : isRecord(data) && Array.isArray(data.items)
      ? data.items
      : []

  return collection
    .map((item): ExploreArticle | null => {
      if (!isRecord(item)) {
        return null
      }

      const attrs = isRecord(item.attributes) ? item.attributes : item
      const rels = isRecord(item.relationships) ? item.relationships : item

      const id = pickInteger(item, 'id') ?? pickInteger(attrs, 'id')
      const title = pickString(attrs, 'title')
      if (!id || !title) {
        return null
      }

      const imageUrl = pickString(attrs, 'imageUrl', 'image_url')
      const sourceLogoUrl = isRecord(rels.source)
        ? pickString(rels.source, 'logo_url', 'logoUrl')
        : pickString(attrs, 'sourceLogoUrl', 'source_logo_url')

      let categoryName: string | null = null
      if (isRecord(rels.category)) {
        categoryName = pickString(rels.category, 'name', 'code')
      }
      if (!categoryName) {
        categoryName = pickString(attrs, 'category')
      }

      return {
        id,
        title,
        summary: pickString(attrs, 'summary') ?? undefined,
        imageUrl: toSafeAssetUrl(imageUrl) ?? 'https://placehold.co/640x360?text=No+Image',
        sourceLogoUrl: toSafeAssetUrl(sourceLogoUrl) ?? undefined,
        sourceCount: pickNumber(attrs, 'sourceCount', 'source_count', 'like_count') ?? 0,
        publishedAt: pickString(attrs, 'publishedAt', 'published_at', 'write_date') ?? '방금 전',
        category: (categoryName as ExploreArticle['category']) ?? undefined
      }
    })
    .filter((item): item is ExploreArticle => item !== null)
}

export function getApiErrorMessage(error: unknown): string {
  if (!isRecord(error)) {
    return '알 수 없는 오류가 발생했습니다.'
  }

  const response = isRecord(error.response) ? error.response : null
  const data = response && isRecord(response.data) ? response.data : null

  // 구체적인 에러 상세(details)가 있으면 우선 표시
  if (data && isRecord(data.error) && Array.isArray(data.error.details) && data.error.details.length > 0) {
    const first = data.error.details[0]
    if (isRecord(first) && typeof first.message === 'string' && first.message.length > 0) {
      return first.message
    }
    if (typeof first === 'string' && first.length > 0) {
      return first
    }
  }

  if (data && isRecord(data.error) && typeof data.error.message === 'string' && data.error.message.length > 0) {
    return data.error.message
  }

  if (data && typeof data.message === 'string' && data.message.length > 0) {
    return data.message
  }

  if (data && isRecord(data.details)) {
    const first = Object.values(data.details)[0]
    if (Array.isArray(first) && first.length > 0 && typeof first[0] === 'string') {
      return first[0]
    }
  }

  if (typeof error.message === 'string' && error.message.length > 0) {
    return error.message
  }

  return '알 수 없는 오류가 발생했습니다.'
}
