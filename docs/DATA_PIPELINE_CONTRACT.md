# 데이터 파이프라인 ↔ 백엔드 API 계약서

> **버전**: v1.0.0
> **작성일**: 2026-02-11
> **당사자**: 백엔드 팀 ↔ 데이터 엔지니어링 팀
> **상태**: 초안 (양 팀 검토 후 확정)

---

## 1. 개요

본 문서는 데이터 엔지니어링 팀이 적재하는 Elasticsearch 인덱스와 백엔드 팀이 수행하는
검색 쿼리 간의 인터페이스 계약을 정의한다. 양 팀은 이 계약을 기준으로 독립적으로
개발하되, 매핑 변경 시 반드시 사전 합의한다.

### 1.1 연동 아키텍처

```
[데이터 엔지니어링 팀]                    [백엔드 팀]
RSS/크롤링 → Kafka → Consumer            Django DRF
          ↓                                  ↓
    ┌─────────────────┐            ┌─────────────────┐
    │  Elasticsearch   │◄──────────│  SearchService   │
    │  인덱스: news    │  REST API │  (직접 조회)      │
    │  (적재 담당)     │           │  (조회 담당)      │
    └─────────────────┘            └─────────────────┘
```

- **공유 자원**: Docker Compose `search` profile의 Elasticsearch 클러스터
- **인덱스명**: `news`
- **통신 방식**: 백엔드가 ES REST API를 직접 호출 (중간 서비스 없음)

---

## 2. ES 인덱스 매핑 계약

### 2.1 필수 필드 (백엔드 검색에 반드시 필요)

| 필드명 | ES 타입 | 분석기 | 설명 | 예시 |
|--------|---------|--------|------|------|
| `title` | `text` | `korean` (Nori) | 기사 제목 | `"삼성전자 1분기 실적 발표"` |
| `summary` | `text` | `korean` (Nori) | 기사 요약 (200~500자) | `"삼성전자가 올해 1분기..."` |
| `content` | `text` | `korean` (Nori) | 기사 전문 | (전체 본문) |
| `url` | `keyword` | - | 원문 URL (**UNIQUE**) | `"https://news.example.com/123"` |
| `keywords` | `keyword` (array) | - | 키워드 태그 목록 | `["삼성전자", "실적", "반도체"]` |
| `category_name` | `keyword` | - | 카테고리 코드 | `"economy"` |
| `source_name` | `keyword` | - | 출처명 | `"한국경제"` |
| `write_date` | `date` | - | 작성일시 | `"2026-02-11"` 또는 `"2026-02-11 14:30:00"` |
| `embedding` | `dense_vector` | - | 텍스트 임베딩 (1536차원, cosine) | `[0.01, -0.02, ...]` |

### 2.2 선택 필드 (없어도 동작하지만 UX 향상)

| 필드명 | ES 타입 | 설명 | 기본값 (없을 때) |
|--------|---------|------|-----------------|
| `image_url` | `keyword` | 대표 이미지 URL | 빈 문자열 |
| `writer` | `keyword` | 기자명 | `"작성자 미상"` |
| `view_count` | `integer` | 조회수 | `0` |
| `like_count` | `integer` | 좋아요 수 | `0` |

### 2.3 카테고리 코드 목록 (합의)

| 코드 | 한국어명 |
|------|----------|
| `IT_science` | IT/과학 |
| `economy` | 경제 |
| `society` | 사회 |
| `politics` | 정치 |
| `world` | 세계 |
| `culture` | 문화 |
| `sports` | 스포츠 |
| `entertainment` | 연예 |
| `opinion` | 오피니언 |
| `lifestyle` | 생활/문화 |

> **주의**: 백엔드 `articles.Category` 테이블의 `code` 필드와 정확히 일치해야 한다.

### 2.4 날짜 형식

`write_date` 필드는 다음 형식을 허용한다:
- `yyyy-MM-dd HH:mm:ss` (권장)
- `yyyy-MM-dd`
- epoch_millis

---

## 3. 데이터 품질 요구사항

### 3.1 필수 제약조건

| 필드 | 제약 | 설명 |
|------|------|------|
| `title` | NOT NULL, 최소 5자, 최대 300자 | 빈 제목 적재 금지 |
| `url` | NOT NULL, UNIQUE | 동일 URL 중복 적재 금지 |
| `content` | NOT NULL, 최소 100자 | 본문 없는 기사 적재 금지 |
| `category_name` | NOT NULL, 유효한 카테고리 코드 | 섹션 2.3의 코드 목록 중 하나 |
| `write_date` | NOT NULL, 미래 날짜 금지 | 작성일시 필수 |

### 3.2 권장 제약조건

| 필드 | 권장사항 | 비고 |
|------|----------|------|
| `summary` | 200~500자 요약 | 없으면 백엔드에서 `content[:300]` 사용 |
| `embedding` | 1536차원 float 배열 | 없으면 벡터 검색 제외 (텍스트 검색만) |
| `keywords` | 1~10개 키워드 | 빈 배열 허용 |
| `source_name` | 출처명 기재 | 없으면 `"출처 불명"` 표시 |

### 3.3 데이터 정합성 검증

백엔드는 `common/tests/test_es_mapping_contract.py`에서 매핑 계약 준수를 자동 검증한다:
- 인덱스 존재 확인
- 필수 필드 매핑 타입 일치
- 임베딩 벡터 차원 (1536) 확인
- 한국어 분석기 적용 확인

---

## 4. 백엔드 검색 쿼리 인터페이스

### 4.1 텍스트 검색 (multi_match)

백엔드가 사용하는 기본 검색 쿼리:

```json
{
  "query": {
    "bool": {
      "must": [{
        "multi_match": {
          "query": "삼성전자 실적",
          "fields": ["title^3", "content^1", "keywords^2"],
          "type": "best_fields",
          "fuzziness": "AUTO"
        }
      }],
      "filter": [
        {"term": {"category_name": "economy"}},
        {"range": {"write_date": {"gte": "2026-02-04"}}}
      ]
    }
  },
  "highlight": {
    "fields": {
      "title": {"pre_tags": ["<mark>"], "post_tags": ["</mark>"]},
      "content": {"fragment_size": 200, "number_of_fragments": 1}
    }
  },
  "size": 20
}
```

### 4.2 벡터 검색 (kNN)

```json
{
  "knn": {
    "field": "embedding",
    "query_vector": [0.01, -0.02, ...],
    "k": 20,
    "num_candidates": 100,
    "filter": {
      "term": {"category_name": "economy"}
    }
  },
  "size": 20
}
```

> **참고**: `embedding` 필드가 null인 문서는 kNN 검색에서 자동 제외된다.

### 4.3 하이브리드 검색 (RRF 스코어 퓨전)

백엔드는 텍스트 검색과 kNN 검색을 동시에 수행하고, Reciprocal Rank Fusion(RRF)으로
결과를 통합한다. 이는 별도의 ES 쿼리가 아닌 백엔드 애플리케이션 레벨에서 처리한다.

```
RRF_score(doc) = 1/(k + rank_text) + 1/(k + rank_knn)
(k = 60, MS 논문 권장값)
```

---

## 5. 데이터 신선도 SLA

| 항목 | SLA | 비고 |
|------|-----|------|
| 기사 적재 → ES 인덱싱 | **최대 5분** | 실시간에 가까운 수준 권장 |
| 기사 적재 → 임베딩 생성 | **최대 1시간** | 배치 처리 허용 |
| ES 인덱스 refresh_interval | **30초 이하** | 기본값 `1s` 유지 권장 |

---

## 6. 인덱스 관리 규칙

### 6.1 매핑 변경

- **필드 추가**: 자유 (백엔드 무시, 하위 호환 유지)
- **필드 삭제**: **금지** (백엔드 장애 유발)
- **필드 타입 변경**: **금지** (재인덱싱 필요, 사전 합의 필수)
- **분석기 변경**: **사전 합의 필수** (검색 결과에 직접 영향)

### 6.2 인덱스 재생성

인덱스를 삭제하고 재생성해야 하는 경우:
1. 백엔드 팀에 **최소 10분 전** 사전 통보
2. 재생성 중 백엔드 `SearchService`는 PostgreSQL 폴백으로 자동 전환
3. 재생성 완료 후 백엔드 팀에 완료 통보

### 6.3 데이터 삭제

- 기사 삭제 시 ES에서도 해당 문서 삭제 (orphan 방지)
- 대량 삭제(100건 이상) 시 사전 통보

---

## 7. 모니터링 및 장애 대응

### 7.1 헬스 체크

백엔드의 `/api/v1/health/es` 엔드포인트가 ES 클러스터 상태를 확인한다:
- `green`: 정상
- `yellow`: 경고 (replica 부족, 동작에는 문제 없음)
- `red`: 장애 → PostgreSQL 폴백 활성화

### 7.2 장애 시나리오

| 상황 | 백엔드 동작 | 데이터팀 조치 |
|------|------------|-------------|
| ES 다운 | PostgreSQL 폴백 자동 전환 | ES 클러스터 복구 |
| 매핑 불일치 | 검증 테스트 실패 알림 | 매핑 수정 후 재인덱싱 |
| 임베딩 미적재 | 텍스트 검색만 수행 | 임베딩 배치 재실행 |
| 데이터 중복 | 검색 결과에 중복 표시 | URL 기반 중복 제거 |

---

## 부록: 환경별 ES 설정

| 환경 | ES URL | 인덱스명 | 비고 |
|------|--------|----------|------|
| 로컬 개발 | `http://localhost:9200` | `news` | Docker Compose `search` 프로필 |
| 테스트 | Mock | - | ES 연결 없이 테스트 |
| 스테이징 | (TBD) | `news` | 클라우드 ES |
| 프로덕션 | (TBD) | `news` | 클라우드 ES |
