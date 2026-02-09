# ANI News Intelligence - 테스트 커버리지 리포트

> **최종 갱신일**: 2026-02-06
> **총 테스트 수**: **551개** (백엔드 450 + 데이터파이프라인 101)

---

## 백엔드 테스트 (450개)

### accounts 앱 (46개)
| 테스트 파일 | 테스트 수 | 설명 |
|---|---|---|
| test_models.py | 15 | User, PasswordHistory 모델 |
| test_serializers.py | 14 | 인증 시리얼라이저 |
| test_views.py | 17 | 로그인, 로그아웃, 토큰 갱신 |

### articles 앱 (92개)
| 테스트 파일 | 테스트 수 | 설명 |
|---|---|---|
| test_models.py | 39 | Article, Category, Keyword, Interaction 모델 |
| test_serializers.py | 22 | 목록/상세/검색/생성 시리얼라이저 |
| test_views.py | 28 | CRUD, 좋아요, 검색 뷰 |
| test_api.py | 3 | 기존 API 호환성 |

### chat 앱 (40개)
| 테스트 파일 | 테스트 수 | 설명 |
|---|---|---|
| test_models.py | 18 | ChatSession, ChatMessage 모델 |
| test_serializers.py | 11 | 세션/메시지 시리얼라이저 |
| test_views.py | 8 | 세션 CRUD, SSE 스트리밍 |
| test_api.py | 3 | 기존 API 호환성 |

### market 앱 (25개)
| 테스트 파일 | 테스트 수 | 설명 |
|---|---|---|
| test_models.py | 15 | Stock, StockPrice, ArticleStock, MarketIndex |
| test_views.py | 10 | 시장 지수, 트렌딩 종목, 종목 상세 |

### dashboard 앱 (11개)
| 테스트 파일 | 테스트 수 | 설명 |
|---|---|---|
| test_views.py | 11 | 대시보드, 통계 뷰 |

### common 앱 (236개)
| 테스트 파일 | 테스트 수 | 설명 |
|---|---|---|
| test_exceptions.py | 30 | 커스텀 예외 클래스 |
| test_response.py | 12 | 표준 응답 래퍼 |
| test_pagination.py | 16 | 페이지네이션 |
| test_middleware.py | 2 | 미들웨어 |
| test_factories.py | 5 | 팩토리 검증 |
| test_collect_news.py | 8 | 뉴스 수집 커맨드 |
| test_sync_elasticsearch.py | 11 | ES 동기화 커맨드 |
| test_generate_embeddings.py | 10 | 임베딩 생성 커맨드 |
| test_audit.py | 15 | 감사 로깅 트리거 |
| test_rate_limiting.py | 21 | Rate Limiting |
| test_api_contract.py | 33 | API 계약 검증 (프론트 ↔ 백) |
| test_security.py | 28 | OWASP Top 10 보안 |
| test_query_optimization.py | 7 | 쿼리 최적화 (N+1 방지) |
| test_e2e_scenarios.py | 14 | 통합 E2E 시나리오 |
| test_cache.py | 18 | 캐싱 전략 (HIT/무효화/fallback) |
| test_warm_cache.py | 6 | 캐시 워밍 커맨드 |

---

## 데이터 파이프라인 테스트 (101개)

### producer (15개)
| 테스트 파일 | 테스트 수 | 설명 |
|---|---|---|
| test_rss_producer.py | 15 | URL 중복제거, RSS 파싱, Kafka 프로듀서 |

### consumer (12개)
| 테스트 파일 | 테스트 수 | 설명 |
|---|---|---|
| test_news_consumer.py | 12 | ProcessResult, 3개 저장소 분산 저장 |

### batch (38개)
| 테스트 파일 | 테스트 수 | 설명 |
|---|---|---|
| test_embedding_service.py | 17 | OpenAI 임베딩 배치 생성 |
| test_spark_daily_report.py | 21 | Spark 일간 리포트 |

### dags (36개)
| 테스트 파일 | 테스트 수 | 설명 |
|---|---|---|
| test_dag_definitions.py | 36 | Airflow DAG 정의 검증 |

---

## 테스트 카테고리별 분포

```
단위 테스트     : 310개 (56%) - 모델, 시리얼라이저, 서비스
통합 테스트     : 144개 (26%) - 뷰, 커맨드, 파이프라인, 캐싱
계약 테스트     :  33개 ( 6%) - 프론트-백엔드 인터페이스
보안 테스트     :  28개 ( 5%) - OWASP Top 10
E2E 테스트      :  14개 ( 3%) - 사용자 시나리오
성능 테스트     :   7개 ( 1%) - 쿼리 최적화 검증
DAG 정의 테스트 :  15개 ( 3%) - Airflow 워크플로우
```

---

## 부하 테스트 (Locust)

| 파일 | 설명 |
|---|---|
| tests/load/locustfile.py | 100명 동시 사용자 5분 부하 테스트 |

시나리오:
- **AnonymousNewsUser** (70%): 기사 목록/검색, 시장 지수, 트렌딩 종목
- **AuthenticatedNewsUser** (30%): 대시보드, 좋아요, 채팅 세션

목표: P95 < 200ms, P99 < 500ms, 에러율 < 1%

```bash
# Locust 실행 (웹 UI)
pip install locust
locust -f backend/tests/load/locustfile.py --host=http://localhost:8000

# 헤드리스 모드
locust -f backend/tests/load/locustfile.py \
    --host=http://localhost:8000 \
    --users 100 --spawn-rate 10 --run-time 5m \
    --headless --csv=load_test_result
```

---

## 실행 방법

```bash
# 백엔드 전체 테스트
cd backend
DJANGO_SETTINGS_MODULE=config.settings.testing python manage.py test -v 2

# 데이터 파이프라인 전체 테스트
cd data-pipeline
python -m pytest -v

# 특정 앱 테스트
DJANGO_SETTINGS_MODULE=config.settings.testing python manage.py test articles -v 2

# 특정 테스트 파일
DJANGO_SETTINGS_MODULE=config.settings.testing python manage.py test common.tests.test_security -v 2
```
