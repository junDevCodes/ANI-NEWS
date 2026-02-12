"""
dashboard 뷰 모듈.

사용자 대시보드와 관리자 리포트 API를 정의한다.
"""

import logging
from datetime import datetime, timedelta

import requests
from django.conf import settings
from django.utils import timezone
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from common.cache import (
    TTL_ANALYTICS,
    analytics_overview_key,
    cache_get,
    cache_set,
)
from dashboard.permissions import IsAdminStaff
from common.response import error_response, success_response
from dashboard.models import DailyReportSnapshot, PeriodicReportSnapshot
from dashboard.serializers import (
    AdminDailyReportGenerateRequestSerializer,
    AdminDailyReportGenerateResponseSerializer,
    AdminReportGenerateRequestSerializer,
    AdminReportGenerateResponseSerializer,
    AnalyticsOverviewSerializer,
    DailyReportSnapshotSerializer,
    DashboardSerializer,
    PeriodicReportSnapshotSerializer,
)
from dashboard.report_services import AdminReportQueryService
from dashboard.services import AnalyticsOverviewService

logger = logging.getLogger("django")


def _format_serializer_errors(errors):
    """Serializer 오류를 공통 error_response 형식으로 변환한다."""
    details = []
    for field, messages in errors.items():
        if isinstance(messages, (list, tuple)):
            for message in messages:
                details.append({"field": str(field), "reason": str(message)})
        else:
            details.append({"field": str(field), "reason": str(messages)})
    return details


# ============================================================
# 모델 동적 로드 헬퍼
# ============================================================


def _get_article_model():
    """기사 모델을 동적으로 가져온다."""
    from django.apps import apps

    try:
        return apps.get_model("articles", "Article")
    except LookupError:
        return None


def _get_session_model():
    """채팅 세션 모델을 동적으로 가져온다."""
    from django.apps import apps

    try:
        return apps.get_model("chat", "ChatSession")
    except LookupError:
        return None


def _get_message_model():
    """채팅 메시지 모델을 동적으로 가져온다."""
    from django.apps import apps

    try:
        return apps.get_model("chat", "ChatMessage")
    except LookupError:
        return None


# ============================================================
# 대시보드 뷰
# ============================================================


@extend_schema_view(
    get=extend_schema(
        tags=["dashboard"],
        summary="대시보드 데이터 조회",
        description="사용자 맞춤 대시보드 데이터를 조회한다.",
    )
)
class DashboardView(APIView):
    """대시보드 API."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        """
        대시보드 데이터를 조회한다.

        사용자 기준으로 다음 데이터를 종합해 반환한다.
        - 카테고리 선호도(좋아요 기사 기반)
        - 키워드 선호도(좋아요 기사 키워드 빈도)
        - 읽기 이력(최근 7일)
        - 좋아요 기사(최근 10개)
        - 채팅 통계
        """
        user_id = request.user.id
        article_model = _get_article_model()

        # 카테고리 선호도
        category_preferences = {}
        if article_model and hasattr(article_model, "get_my_favorite_category"):
            try:
                category_preferences = article_model.get_my_favorite_category(user_id)
            except Exception as exc:
                logger.warning("카테고리 선호도 조회 오류: %s", exc)

        # 키워드 선호도
        keyword_preferences = {}
        if article_model and hasattr(article_model, "get_my_favorite_key_word"):
            try:
                keyword_preferences = article_model.get_my_favorite_key_word(user_id)
            except Exception as exc:
                logger.warning("키워드 선호도 조회 오류: %s", exc)

        # 읽기 이력(최근 7일)
        reading_history = {}
        if article_model and hasattr(article_model, "get_number_of_written_articles"):
            try:
                reading_history = article_model.get_number_of_written_articles(user_id)
            except Exception as exc:
                logger.warning("읽기 이력 조회 오류: %s", exc)

        # 좋아요 기사(최근 10개)
        liked_articles = []
        if article_model and hasattr(article_model, "get_favorite_articles"):
            try:
                liked_articles = article_model.get_favorite_articles(user_id)
            except Exception as exc:
                logger.warning("좋아요 기사 조회 오류: %s", exc)

        # 채팅 통계
        chat_stats = self._get_chat_stats(user_id)

        dashboard_data = {
            "category_preferences": category_preferences,
            "keyword_preferences": keyword_preferences,
            "reading_history": reading_history,
            "liked_articles": liked_articles,
            "chat_stats": chat_stats,
        }
        serializer = DashboardSerializer(dashboard_data)

        return success_response(
            data=serializer.data,
            message="사용자 취향에 최적화된 대시보드입니다.",
            request=request,
        )

    def _get_chat_stats(self, user_id: int) -> dict:
        """
        채팅 관련 통계를 조회한다.

        Args:
            user_id: 사용자 ID

        Returns:
            dict: 채팅 통계(total_sessions, total_messages)
        """
        chat_session_model = _get_session_model()
        chat_message_model = _get_message_model()

        stats = {
            "total_sessions": 0,
            "total_messages": 0,
        }

        if chat_session_model:
            try:
                sessions = chat_session_model.objects.filter(user_id=user_id)
                # soft delete 필터
                if hasattr(chat_session_model, "deleted_at"):
                    sessions = sessions.filter(deleted_at__isnull=True)
                stats["total_sessions"] = sessions.count()

                # 동일 쿼리셋으로 세션 ID를 가져와 메시지 수를 집계한다.
                if chat_message_model:
                    session_ids = sessions.values_list("id", flat=True)
                    stats["total_messages"] = chat_message_model.objects.filter(
                        session_id__in=session_ids
                    ).count()
            except Exception:
                pass

        return stats


# ============================================================
# 대시보드 통계 뷰
# ============================================================


@extend_schema_view(
    get=extend_schema(
        tags=["dashboard"],
        summary="대시보드 통계 조회",
        description="사용자의 요약 통계 데이터를 조회한다.",
    )
)
class DashboardStatsView(APIView):
    """대시보드 통계 API."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        """
        대시보드 요약 통계를 조회한다.

        전체 읽은 기사 수, 좋아요 수, 주요 관심 카테고리 및
        간략한 통계 데이터를 반환한다.
        """
        user_id = request.user.id
        article_model = _get_article_model()

        stats = {
            "total_read": 0,
            "total_liked": 0,
            "top_category": None,
            "top_keyword": None,
            "weekly_read_count": 0,
        }

        if not article_model:
            return success_response(data=stats, request=request)

        # 전체 읽은 기사 수/좋아요 수
        try:
            from django.apps import apps

            user_article_interaction = apps.get_model(
                "articles", "UserArticleInteraction"
            )
            stats["total_read"] = (
                user_article_interaction.objects.filter(
                    user_id=user_id,
                    interaction_type="read",
                )
                .values("article_id")
                .distinct()
                .count()
            )

            stats["total_liked"] = user_article_interaction.objects.filter(
                user_id=user_id,
                interaction_type="like",
            ).count()
        except (LookupError, Exception) as exc:
            logger.warning("상호작용 통계 조회 오류: %s", exc)

        # 주요 관심 카테고리
        if hasattr(article_model, "get_my_favorite_category"):
            try:
                categories = article_model.get_my_favorite_category(user_id)
                if categories:
                    stats["top_category"] = next(iter(categories))
            except Exception:
                pass

        # 주요 관심 키워드
        if hasattr(article_model, "get_my_favorite_key_word"):
            try:
                keywords = article_model.get_my_favorite_key_word(user_id)
                if keywords:
                    stats["top_keyword"] = next(iter(keywords))
            except Exception:
                pass

        # 주간 읽은 기사 수
        if hasattr(article_model, "get_number_of_written_articles"):
            try:
                weekly = article_model.get_number_of_written_articles(user_id)
                stats["weekly_read_count"] = sum(weekly.values())
            except Exception:
                pass

        return success_response(data=stats, request=request)


# ============================================================
# Analytics Overview 뷰
# ============================================================


@extend_schema_view(
    get=extend_schema(
        tags=["analytics"],
        summary="사용자 분석 개요 조회",
        description=(
            "인증된 사용자의 뉴스 소비 통계(요약, 관심 분포, 타임라인, "
            "키워드 클라우드)를 조회한다."
        ),
        responses={200: AnalyticsOverviewSerializer},
    )
)
class AnalyticsOverviewView(APIView):
    """
    Analytics Overview API.

    인증된 사용자의 뉴스 소비 통계를 집계해 반환한다.
    캐시 TTL: 15분
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        """분석 개요 데이터를 조회한다."""
        user_id = request.user.id

        # 캐시 조회
        cache_key = analytics_overview_key(user_id)
        cached = cache_get(cache_key)
        if cached is not None:
            return success_response(data=cached, request=request)

        # 서비스 호출
        service = AnalyticsOverviewService(user_id)
        overview = service.get_overview()

        serializer = AnalyticsOverviewSerializer(overview)
        data = serializer.data

        # 캐시 저장
        cache_set(cache_key, data, TTL_ANALYTICS)

        return success_response(data=data, request=request)


@extend_schema_view(
    get=extend_schema(
        tags=["dashboard"],
        summary="관리자 일일 리포트 조회",
        description="요청 날짜 기준 일일 리포트 JSON을 조회한다.",
        responses={200: DailyReportSnapshotSerializer},
    )
)
class AdminDailyReportView(APIView):
    """관리자 일일 리포트 조회 API."""

    permission_classes = [IsAdminStaff]

    def get(self, request):
        raw_date = str(request.query_params.get("date", "")).strip()
        if not raw_date:
            return error_response(
                code="VALIDATION_ERROR",
                message="date 파라미터가 필요합니다.",
                details=[{"field": "date", "reason": "required"}],
                request=request,
            )

        try:
            report_date = datetime.strptime(raw_date, "%Y-%m-%d").date()
        except ValueError:
            return error_response(
                code="VALIDATION_ERROR",
                message="date 형식은 YYYY-MM-DD 이어야 합니다.",
                details=[{"field": "date", "reason": "invalid_format"}],
                request=request,
            )

        snapshot = DailyReportSnapshot.objects.filter(report_date=report_date).first()
        if snapshot and isinstance(snapshot.payload, dict):
            report_payload = snapshot.payload
            updated_at = snapshot.updated_at
        else:
            report_payload = AdminReportQueryService().build_daily_report(report_date)
            updated_at = timezone.now()

        data = {
            "date": report_date,
            "exists": True,
            "report": report_payload,
            "updated_at": updated_at,
        }
        serializer = DailyReportSnapshotSerializer(data)
        return success_response(data=serializer.data, request=request)


@extend_schema_view(
    get=extend_schema(
        tags=["dashboard"],
        summary="관리자 기간 리포트 조회",
        description="요청 날짜 기준 주/월/년 리포트 JSON을 조회한다.",
        responses={200: PeriodicReportSnapshotSerializer},
    )
)
class AdminPeriodicReportView(APIView):
    """관리자 기간 리포트 조회 API."""

    permission_classes = [IsAdminStaff]

    def _resolve_period_range(self, period: str, base_date):
        if period == "week":
            start = base_date - timedelta(days=base_date.weekday())
            end = start + timedelta(days=6)
            return start, end
        if period == "month":
            start = base_date.replace(day=1)
            if start.month == 12:
                next_month = start.replace(year=start.year + 1, month=1, day=1)
            else:
                next_month = start.replace(month=start.month + 1, day=1)
            return start, next_month - timedelta(days=1)
        if period == "year":
            return base_date.replace(month=1, day=1), base_date.replace(
                month=12, day=31
            )
        return None, None

    def get(self, request):
        raw_date = str(request.query_params.get("date", "")).strip()
        raw_period = str(request.query_params.get("period", "")).strip().lower()

        if raw_period not in {"week", "month", "year"}:
            return error_response(
                code="VALIDATION_ERROR",
                message="period 파라미터는 week/month/year 중 하나여야 합니다.",
                details=[{"field": "period", "reason": "invalid_choice"}],
                request=request,
            )

        if not raw_date:
            return error_response(
                code="VALIDATION_ERROR",
                message="date 파라미터가 필요합니다.",
                details=[{"field": "date", "reason": "required"}],
                request=request,
            )

        try:
            base_date = datetime.strptime(raw_date, "%Y-%m-%d").date()
        except ValueError:
            return error_response(
                code="VALIDATION_ERROR",
                message="date 형식은 YYYY-MM-DD 이어야 합니다.",
                details=[{"field": "date", "reason": "invalid_format"}],
                request=request,
            )

        period_start, period_end = self._resolve_period_range(raw_period, base_date)
        snapshot = PeriodicReportSnapshot.objects.filter(
            period_type=raw_period,
            period_start=period_start,
            period_end=period_end,
        ).first()
        if snapshot and isinstance(snapshot.payload, dict):
            report_payload = snapshot.payload
            updated_at = snapshot.updated_at
        else:
            report_payload = AdminReportQueryService().build_periodic_report(
                period_type=raw_period,
                report_date=base_date,
                period_start=period_start,
                period_end=period_end,
            )
            updated_at = timezone.now()

        data = {
            "period": raw_period,
            "period_start": period_start,
            "period_end": period_end,
            "exists": True,
            "report": report_payload,
            "updated_at": updated_at,
        }
        serializer = PeriodicReportSnapshotSerializer(data)
        return success_response(data=serializer.data, request=request)


@extend_schema_view(
    post=extend_schema(
        tags=["dashboard"],
        summary="관리자 일일 리포트 비동기 생성 요청",
        description="요청 날짜의 일일 리포트 생성 DAG를 비동기로 큐에 등록한다.",
        request=AdminDailyReportGenerateRequestSerializer,
        responses={
            202: AdminDailyReportGenerateResponseSerializer,
            200: AdminDailyReportGenerateResponseSerializer,
        },
    )
)
class AdminDailyReportGenerateView(APIView):
    """관리자 일일 리포트 비동기 생성 요청 API."""

    permission_classes = [IsAdminStaff]

    def post(self, request):
        serializer = AdminDailyReportGenerateRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                code="VALIDATION_ERROR",
                message="요청 값이 올바르지 않습니다.",
                details=_format_serializer_errors(serializer.errors),
                status_code=status.HTTP_400_BAD_REQUEST,
                request=request,
            )

        report_date = serializer.validated_data["date"]
        use_db = serializer.validated_data["use_db"]
        dag_run_id = f"daily-report-{report_date.strftime('%Y%m%d')}"

        airflow_api_url = (
            str(getattr(settings, "AIRFLOW_API_URL", "")).strip().rstrip("/")
        )
        airflow_dag_id = str(
            getattr(settings, "AIRFLOW_DAG_DAILY_REPORT_ID", "daily_report_dag")
        ).strip()
        airflow_username = str(getattr(settings, "AIRFLOW_API_USERNAME", "")).strip()
        airflow_password = str(getattr(settings, "AIRFLOW_API_PASSWORD", "")).strip()

        if not airflow_api_url:
            return error_response(
                code="CONFIG_ERROR",
                message="AIRFLOW_API_URL 설정이 필요합니다.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                request=request,
            )

        endpoint = f"{airflow_api_url}/api/v1/dags/{airflow_dag_id}/dagRuns"
        payload = {
            "dag_run_id": dag_run_id,
            "conf": {
                "report_date": report_date.strftime("%Y-%m-%d"),
                "use_db": bool(use_db),
            },
        }
        auth = (
            (airflow_username, airflow_password)
            if airflow_username and airflow_password
            else None
        )

        try:
            airflow_response = requests.post(
                endpoint,
                json=payload,
                auth=auth,
                timeout=10,
            )
        except requests.RequestException as exc:
            logger.warning("Airflow DAG 트리거 요청 실패: %s", exc)
            return error_response(
                code="AIRFLOW_UNAVAILABLE",
                message="일일 리포트 생성 요청에 실패했습니다.",
                details=[{"field": "airflow", "reason": "request_failed"}],
                status_code=status.HTTP_502_BAD_GATEWAY,
                request=request,
            )

        response_data = {
            "date": report_date,
            "dag_run_id": dag_run_id,
        }

        if airflow_response.status_code in (status.HTTP_200_OK, status.HTTP_201_CREATED):
            response_data["status"] = "queued"
            response_serializer = AdminDailyReportGenerateResponseSerializer(
                response_data
            )
            return success_response(
                data=response_serializer.data,
                status_code=status.HTTP_202_ACCEPTED,
                request=request,
            )

        if airflow_response.status_code == status.HTTP_409_CONFLICT:
            response_data["status"] = "already_queued"
            response_serializer = AdminDailyReportGenerateResponseSerializer(
                response_data
            )
            return success_response(
                data=response_serializer.data,
                status_code=status.HTTP_200_OK,
                request=request,
            )

        logger.warning(
            "Airflow DAG 트리거 응답 오류(status=%s): %s",
            airflow_response.status_code,
            airflow_response.text[:300],
        )
        return error_response(
            code="AIRFLOW_TRIGGER_FAILED",
            message="일일 리포트 생성 요청에 실패했습니다.",
            details=[
                {"field": "airflow", "reason": f"status_{airflow_response.status_code}"}
            ],
            status_code=status.HTTP_502_BAD_GATEWAY,
            request=request,
        )


@extend_schema_view(
    post=extend_schema(
        tags=["dashboard"],
        summary="관리자 리포트 비동기 생성 요청",
        description="요청 기간/날짜의 리포트 생성 DAG를 비동기로 큐에 등록한다.",
        request=AdminReportGenerateRequestSerializer,
        responses={
            202: AdminReportGenerateResponseSerializer,
            200: AdminReportGenerateResponseSerializer,
        },
    )
)
class AdminReportGenerateView(APIView):
    """관리자 리포트 비동기 생성 요청 API."""

    permission_classes = [IsAdminStaff]

    def post(self, request):
        serializer = AdminReportGenerateRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                code="VALIDATION_ERROR",
                message="요청 값이 올바르지 않습니다.",
                details=_format_serializer_errors(serializer.errors),
                status_code=status.HTTP_400_BAD_REQUEST,
                request=request,
            )

        period = serializer.validated_data["period"]
        report_date = serializer.validated_data["date"]
        use_db = serializer.validated_data["use_db"]
        use_spark = serializer.validated_data["use_spark"]
        dag_run_id = f"report-{period}-{report_date.strftime('%Y%m%d')}"

        airflow_api_url = (
            str(getattr(settings, "AIRFLOW_API_URL", "")).strip().rstrip("/")
        )
        airflow_dag_id = str(
            getattr(settings, "AIRFLOW_DAG_REPORT_GENERATE_ID", "report_generate_dag")
        ).strip()
        airflow_username = str(getattr(settings, "AIRFLOW_API_USERNAME", "")).strip()
        airflow_password = str(getattr(settings, "AIRFLOW_API_PASSWORD", "")).strip()

        if not airflow_api_url:
            return error_response(
                code="CONFIG_ERROR",
                message="AIRFLOW_API_URL 설정이 필요합니다.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                request=request,
            )

        endpoint = f"{airflow_api_url}/api/v1/dags/{airflow_dag_id}/dagRuns"
        payload = {
            "dag_run_id": dag_run_id,
            "conf": {
                "period": period,
                "report_date": report_date.strftime("%Y-%m-%d"),
                "use_db": bool(use_db),
                "use_spark": bool(use_spark),
            },
        }
        auth = (
            (airflow_username, airflow_password)
            if airflow_username and airflow_password
            else None
        )

        try:
            airflow_response = requests.post(
                endpoint,
                json=payload,
                auth=auth,
                timeout=10,
            )
        except requests.RequestException as exc:
            logger.warning("Airflow 리포트 생성 DAG 트리거 요청 실패: %s", exc)
            return error_response(
                code="AIRFLOW_UNAVAILABLE",
                message="리포트 생성 요청에 실패했습니다.",
                details=[{"field": "airflow", "reason": "request_failed"}],
                status_code=status.HTTP_502_BAD_GATEWAY,
                request=request,
            )

        response_data = {
            "period": period,
            "date": report_date,
            "dag_run_id": dag_run_id,
        }

        if airflow_response.status_code in (status.HTTP_200_OK, status.HTTP_201_CREATED):
            response_data["status"] = "queued"
            response_serializer = AdminReportGenerateResponseSerializer(response_data)
            return success_response(
                data=response_serializer.data,
                status_code=status.HTTP_202_ACCEPTED,
                request=request,
            )

        if airflow_response.status_code == status.HTTP_409_CONFLICT:
            response_data["status"] = "already_queued"
            response_serializer = AdminReportGenerateResponseSerializer(response_data)
            return success_response(
                data=response_serializer.data,
                status_code=status.HTTP_200_OK,
                request=request,
            )

        logger.warning(
            "Airflow 리포트 생성 DAG 트리거 응답 오류(status=%s): %s",
            airflow_response.status_code,
            airflow_response.text[:300],
        )
        return error_response(
            code="AIRFLOW_TRIGGER_FAILED",
            message="리포트 생성 요청에 실패했습니다.",
            details=[
                {"field": "airflow", "reason": f"status_{airflow_response.status_code}"}
            ],
            status_code=status.HTTP_502_BAD_GATEWAY,
            request=request,
        )
