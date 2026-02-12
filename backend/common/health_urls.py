"""
헬스체크 API URL 패턴 및 뷰

04_API_DTO_SPECIFICATION.md §5.12에 정의된 헬스체크 엔드포인트를 구현합니다.

엔드포인트:
    GET /api/v1/health/       - 전체 서비스 상태 확인 (DB, ES 등)
    GET /api/v1/health/ready/ - 서비스 준비 상태 확인
    GET /api/v1/health/live/  - 서비스 생존 상태 확인 (Liveness Probe)

설정 방법 (config/urls.py):
    urlpatterns = [
        ...
        path('api/v1/health/', include('common.health_urls')),
    ]
"""

import time

from django.conf import settings
from django.db import connection
from django.urls import path
from django.utils import timezone
from drf_spectacular.utils import OpenApiExample, OpenApiResponse, extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView


@extend_schema(
    tags=['health'],
    summary='전체 서비스 상태 확인',
    description='PostgreSQL, Elasticsearch 연결 상태와 응답 시간을 확인합니다.',
    responses={
        200: OpenApiResponse(
            description='모든 서비스 정상',
            examples=[
                OpenApiExample(
                    '정상 응답',
                    value={
                        'status': 'healthy',
                        'version': '1.0.0',
                        'timestamp': '2026-02-12T10:30:00',
                        'services': {
                            'database': {'status': 'up', 'latency_ms': 5},
                            'elasticsearch': {'status': 'up', 'latency_ms': 12},
                        },
                    },
                ),
            ],
        ),
        503: OpenApiResponse(
            description='일부 서비스 장애',
            examples=[
                OpenApiExample(
                    '장애 응답',
                    value={
                        'status': 'unhealthy',
                        'version': '1.0.0',
                        'timestamp': '2026-02-12T10:30:00',
                        'services': {
                            'database': {'status': 'up', 'latency_ms': 5},
                            'elasticsearch': {'status': 'down', 'error': 'Connection refused'},
                        },
                    },
                ),
            ],
        ),
    },
)
class HealthCheckView(APIView):
    """
    전체 서비스 상태 확인 뷰

    데이터베이스, Elasticsearch 등 주요 서비스의
    연결 상태와 응답 시간을 확인합니다.

    응답 형식:
        {
            "status": "healthy" | "unhealthy",
            "version": "1.0.0",
            "timestamp": "2026-02-06T10:30:00Z",
            "services": {
                "database": {"status": "up", "latency_ms": 5},
                "elasticsearch": {"status": "up", "latency_ms": 12}
            }
        }
    """

    # 인증 없이 접근 가능
    permission_classes = [AllowAny]
    # 인증 클래스 비활성화 (토큰 검증 건너뛰기)
    authentication_classes = []

    def get(self, request):
        """전체 서비스 상태를 확인하고 JSON으로 반환합니다."""
        services = {}
        overall_healthy = True

        # 데이터베이스 상태 확인
        db_status = self._check_database()
        services['database'] = db_status
        if db_status['status'] != 'up':
            overall_healthy = False

        # Elasticsearch 상태 확인
        es_status = self._check_elasticsearch()
        services['elasticsearch'] = es_status
        if es_status['status'] != 'up':
            overall_healthy = False

        # 응답 구성
        response_data = {
            'status': 'healthy' if overall_healthy else 'unhealthy',
            'version': '1.0.0',
            'timestamp': timezone.now().isoformat(),
            'services': services,
        }

        # 하나라도 비정상이면 503 반환
        status_code = 200 if overall_healthy else 503
        return Response(response_data, status=status_code)

    def _check_database(self):
        """
        데이터베이스 연결 상태를 확인합니다.

        Returns:
            dict: {"status": "up"|"down", "latency_ms": int, "error": str(선택적)}
        """
        try:
            start = time.time()
            # 간단한 쿼리로 데이터베이스 연결 확인
            with connection.cursor() as cursor:
                cursor.execute('SELECT 1')
            latency_ms = round((time.time() - start) * 1000)
            return {
                'status': 'up',
                'latency_ms': latency_ms,
            }
        except Exception as e:
            return {
                'status': 'down',
                'error': str(e),
            }

    def _check_elasticsearch(self):
        """
        Elasticsearch 연결 상태를 확인합니다.

        Returns:
            dict: {"status": "up"|"down", "latency_ms": int, "error": str(선택적)}
        """
        try:
            # Elasticsearch 설정이 있는 경우에만 확인
            es_url = getattr(settings, 'ES_URL', None)
            if not es_url:
                return {
                    'status': 'not_configured',
                    'error': 'Elasticsearch URL이 설정되지 않았습니다.',
                }

            import requests

            start = time.time()
            response = requests.get(
                f'{es_url}/_cluster/health',
                timeout=5,
            )
            latency_ms = round((time.time() - start) * 1000)

            if response.status_code == 200:
                return {
                    'status': 'up',
                    'latency_ms': latency_ms,
                }
            else:
                return {
                    'status': 'down',
                    'error': f'HTTP {response.status_code}',
                }

        except ImportError:
            # requests 라이브러리가 없는 경우
            return {
                'status': 'not_configured',
                'error': 'requests 라이브러리가 설치되지 않았습니다.',
            }
        except Exception as e:
            return {
                'status': 'down',
                'error': str(e),
            }


@extend_schema(
    tags=['health'],
    summary='서비스 준비 상태 확인 (Readiness Probe)',
    description='DB 연결이 정상일 때만 ready 상태를 반환합니다. K8s readinessProbe 용도.',
    responses={
        200: OpenApiResponse(
            description='서비스 준비 완료',
            examples=[
                OpenApiExample(
                    '준비 완료',
                    value={'status': 'ready', 'timestamp': '2026-02-12T10:30:00'},
                ),
            ],
        ),
        503: OpenApiResponse(
            description='서비스 미준비 (DB 연결 실패 등)',
            examples=[
                OpenApiExample(
                    '미준비',
                    value={
                        'status': 'not_ready',
                        'timestamp': '2026-02-12T10:30:00',
                        'error': 'could not connect to server',
                    },
                ),
            ],
        ),
    },
)
class ReadinessCheckView(APIView):
    """
    서비스 준비 상태 확인 뷰 (Readiness Probe)

    쿠버네티스 등 오케스트레이션 환경에서 서비스가
    요청을 처리할 준비가 되었는지 확인합니다.
    데이터베이스 연결이 정상일 때만 "ready" 상태를 반환합니다.
    """

    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        """서비스 준비 상태를 확인하고 JSON으로 반환합니다."""
        try:
            # 데이터베이스 연결 확인 (핵심 의존성)
            with connection.cursor() as cursor:
                cursor.execute('SELECT 1')

            return Response(
                {
                    'status': 'ready',
                    'timestamp': timezone.now().isoformat(),
                },
                status=200,
            )

        except Exception as e:
            return Response(
                {
                    'status': 'not_ready',
                    'timestamp': timezone.now().isoformat(),
                    'error': str(e),
                },
                status=503,
            )


@extend_schema(
    tags=['health'],
    summary='서비스 생존 상태 확인 (Liveness Probe)',
    description='애플리케이션 프로세스가 살아있으면 항상 200을 반환합니다. K8s livenessProbe 용도.',
    responses={
        200: OpenApiResponse(
            description='서비스 생존 확인',
            examples=[
                OpenApiExample(
                    '생존 확인',
                    value={'status': 'alive', 'timestamp': '2026-02-12T10:30:00'},
                ),
            ],
        ),
    },
)
class LivenessCheckView(APIView):
    """
    서비스 생존 상태 확인 뷰 (Liveness Probe)

    쿠버네티스 등 오케스트레이션 환경에서 서비스 프로세스가
    살아있는지 확인합니다.
    애플리케이션이 응답할 수 있으면 항상 200을 반환합니다.
    """

    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        """서비스 생존 상태를 반환합니다 (항상 200)."""
        return Response(
            {
                'status': 'alive',
                'timestamp': timezone.now().isoformat(),
            },
            status=200,
        )


# ============================================================
# URL 패턴 정의
# ============================================================

# config/urls.py에서 include('common.health_urls')로 사용
# 예: path('api/v1/health/', include('common.health_urls'))
app_name = 'health'

urlpatterns = [
    # 전체 서비스 상태 확인
    path('', HealthCheckView.as_view(), name='health'),
    # 서비스 준비 상태 확인
    path('ready/', ReadinessCheckView.as_view(), name='readiness'),
    # 서비스 생존 상태 확인
    path('live/', LivenessCheckView.as_view(), name='liveness'),
]
