"""
dashboard ??酉?紐⑤뱢

?ъ슜????쒕낫??API瑜??뺤쓽?⑸땲??
移댄뀒怨좊━ ?좏샇?? ?ㅼ썙???좏샇?? ?쎄린 ?대젰, 醫뗭븘??湲곗궗 ?깆쓣 ?쒓났?⑸땲??
"""

import logging
from datetime import datetime, timedelta

import requests
from django.conf import settings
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
from common.permissions import IsAdminRole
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
from dashboard.services import AnalyticsOverviewService

logger = logging.getLogger('django')


def _format_serializer_errors(errors):
    """Serializer ?ㅻ쪟瑜?怨듯넻 error_response ?뺤떇?쇰줈 蹂?섑븳??"""
    details = []
    for field, messages in errors.items():
        if isinstance(messages, (list, tuple)):
            for message in messages:
                details.append({"field": str(field), "reason": str(message)})
        else:
            details.append({"field": str(field), "reason": str(messages)})
    return details


# ============================================================
# 紐⑤뜽 ?숈쟻 ?꾪룷???ы띁
# ============================================================

def _get_article_model():
    """湲곗궗 紐⑤뜽???숈쟻?쇰줈 媛?몄샃?덈떎."""
    from django.apps import apps
    try:
        return apps.get_model('articles', 'Article')
    except LookupError:
        return None


def _get_session_model():
    """梨꾪똿 ?몄뀡 紐⑤뜽???숈쟻?쇰줈 媛?몄샃?덈떎."""
    from django.apps import apps
    try:
        return apps.get_model('chat', 'ChatSession')
    except LookupError:
        return None


def _get_message_model():
    """梨꾪똿 硫붿떆吏 紐⑤뜽???숈쟻?쇰줈 媛?몄샃?덈떎."""
    from django.apps import apps
    try:
        return apps.get_model('chat', 'ChatMessage')
    except LookupError:
        return None


# ============================================================
# ??쒕낫??酉?
# ============================================================

@extend_schema_view(
    get=extend_schema(
        tags=['dashboard'],
        summary='??쒕낫???곗씠??議고쉶',
        description='?ъ슜??留욎땄 ??쒕낫???곗씠?곕? 議고쉶?⑸땲??',
    )
)
class DashboardView(APIView):
    """??쒕낫??API"""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        """
        ??쒕낫???곗씠??議고쉶

        ?ъ슜?먯쓽 ?ㅼ쓬 ?곗씠?곕? 醫낇빀?섏뿬 諛섑솚?⑸땲??
        - 移댄뀒怨좊━ ?좏샇??(醫뗭븘??湲곕컲)
        - ?ㅼ썙???좏샇??(醫뗭븘??湲곗궗 ?ㅼ썙??鍮덈룄)
        - ?쎄린 ?대젰 (理쒓렐 7??
        - 醫뗭븘??湲곗궗 (理쒓렐 10媛?
        - 梨꾪똿 ?듦퀎
        """
        user_id = request.user.id
        Article = _get_article_model()

        # 移댄뀒怨좊━ ?좏샇??
        category_preferences = {}
        if Article and hasattr(Article, 'get_my_favorite_category'):
            try:
                category_preferences = Article.get_my_favorite_category(
                    user_id
                )
            except Exception as e:
                logger.warning(f"移댄뀒怨좊━ ?좏샇??議고쉶 ?ㅻ쪟: {e}")

        # ?ㅼ썙???좏샇??
        keyword_preferences = {}
        if Article and hasattr(Article, 'get_my_favorite_key_word'):
            try:
                keyword_preferences = Article.get_my_favorite_key_word(
                    user_id
                )
            except Exception as e:
                logger.warning(f"?ㅼ썙???좏샇??議고쉶 ?ㅻ쪟: {e}")

        # ?쎄린 ?대젰 (理쒓렐 7??
        reading_history = {}
        if Article and hasattr(Article, 'get_number_of_written_articles'):
            try:
                reading_history = Article.get_number_of_written_articles(
                    user_id
                )
            except Exception as e:
                logger.warning(f"?쎄린 ?대젰 議고쉶 ?ㅻ쪟: {e}")

        # 醫뗭븘??湲곗궗 (理쒓렐 10媛?
        liked_articles = []
        if Article and hasattr(Article, 'get_favorite_articles'):
            try:
                liked_articles = Article.get_favorite_articles(user_id)
            except Exception as e:
                logger.warning(f"醫뗭븘??湲곗궗 議고쉶 ?ㅻ쪟: {e}")

        # 梨꾪똿 ?듦퀎
        chat_stats = self._get_chat_stats(user_id)

        # ?쒕━?쇰씪?댁쫰
        dashboard_data = {
            'category_preferences': category_preferences,
            'keyword_preferences': keyword_preferences,
            'reading_history': reading_history,
            'liked_articles': liked_articles,
            'chat_stats': chat_stats,
        }

        serializer = DashboardSerializer(dashboard_data)

        return success_response(
            data=serializer.data,
            message="?좎???痍⑦뼢???쒓컖?뷀븳 ??쒕낫?쒖엯?덈떎.",
            request=request,
        )

    def _get_chat_stats(self, user_id: int) -> dict:
        """
        梨꾪똿 愿???듦퀎瑜?議고쉶?⑸땲??

        Args:
            user_id: ?ъ슜??ID

        Returns:
            dict: 梨꾪똿 ?듦퀎 (total_sessions, total_messages)
        """
        ChatSession = _get_session_model()
        ChatMessage = _get_message_model()

        stats = {
            'total_sessions': 0,
            'total_messages': 0,
        }

        if ChatSession:
            try:
                sessions = ChatSession.objects.filter(user_id=user_id)
                # soft delete ?꾪꽣
                if hasattr(ChatSession, 'deleted_at'):
                    sessions = sessions.filter(deleted_at__isnull=True)
                stats['total_sessions'] = sessions.count()

                # ?숈씪 荑쇰━???ъ궗?⑺븯??硫붿떆吏 ??議고쉶 (以묐났 荑쇰━ 諛⑹?)
                if ChatMessage:
                    session_ids = sessions.values_list('id', flat=True)
                    stats['total_messages'] = ChatMessage.objects.filter(
                        session_id__in=session_ids
                    ).count()
            except Exception:
                pass

        return stats


# ============================================================
# ??쒕낫???듦퀎 酉?
# ============================================================

@extend_schema_view(
    get=extend_schema(
        tags=['dashboard'],
        summary='??쒕낫???듦퀎 議고쉶',
        description='?ъ슜?먯쓽 ?붿빟 ?듦퀎 ?곗씠?곕? 議고쉶?⑸땲??',
    )
)
class DashboardStatsView(APIView):
    """??쒕낫???듦퀎 API"""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        """
        ??쒕낫???붿빟 ?듦퀎 議고쉶

        ?꾩껜 ?쎌? 湲곗궗 ?? 醫뗭븘???? 二쇱슂 愿??移댄뀒怨좊━ ??
        媛꾨왂???듦퀎 ?곗씠?곕? 諛섑솚?⑸땲??
        """
        user_id = request.user.id
        Article = _get_article_model()

        stats = {
            'total_read': 0,
            'total_liked': 0,
            'top_category': None,
            'top_keyword': None,
            'weekly_read_count': 0,
        }

        if not Article:
            return success_response(data=stats, request=request)

        # ?꾩껜 ?쎌? 湲곗궗 ??
        try:
            from django.apps import apps
            UserArticleInteraction = apps.get_model(
                'articles', 'UserArticleInteraction'
            )
            stats['total_read'] = UserArticleInteraction.objects.filter(
                user_id=user_id,
                interaction_type='read',
            ).values('article_id').distinct().count()

            stats['total_liked'] = UserArticleInteraction.objects.filter(
                user_id=user_id,
                interaction_type='like',
            ).count()
        except (LookupError, Exception) as e:
            logger.warning(f"?곹샇?묒슜 ?듦퀎 議고쉶 ?ㅻ쪟: {e}")

        # 二쇱슂 愿??移댄뀒怨좊━
        if hasattr(Article, 'get_my_favorite_category'):
            try:
                categories = Article.get_my_favorite_category(user_id)
                if categories:
                    stats['top_category'] = next(iter(categories))
            except Exception:
                pass

        # 二쇱슂 愿???ㅼ썙??
        if hasattr(Article, 'get_my_favorite_key_word'):
            try:
                keywords = Article.get_my_favorite_key_word(user_id)
                if keywords:
                    stats['top_keyword'] = next(iter(keywords))
            except Exception:
                pass

        # 二쇨컙 ?쎌? 湲곗궗 ??
        if hasattr(Article, 'get_number_of_written_articles'):
            try:
                weekly = Article.get_number_of_written_articles(user_id)
                stats['weekly_read_count'] = sum(weekly.values())
            except Exception:
                pass

        return success_response(
            data=stats,
            request=request,
        )


# ============================================================
# Analytics Overview 酉?
# ============================================================

@extend_schema_view(
    get=extend_schema(
        tags=['analytics'],
        summary='?ъ슜??遺꾩꽍 媛쒖슂 議고쉶',
        description='?몄쬆???ъ슜?먯쓽 ?댁뒪 ?뚮퉬 ?듦퀎(?붿빟, 愿??遺꾪룷, ??꾨씪?? ?ㅼ썙???대씪?곕뱶)瑜?議고쉶?⑸땲??',
        responses={200: AnalyticsOverviewSerializer},
    )
)
class AnalyticsOverviewView(APIView):
    """Analytics Overview API

    ?몄쬆???ъ슜?먯쓽 ?댁뒪 ?뚮퉬 ?듦퀎瑜?吏묎퀎?섏뿬 諛섑솚?⑸땲??
    罹먯떆 TTL: 15遺?
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        """遺꾩꽍 媛쒖슂 ?곗씠??議고쉶"""
        user_id = request.user.id

        # 罹먯떆 議고쉶
        cache_key = analytics_overview_key(user_id)
        cached = cache_get(cache_key)
        if cached is not None:
            return success_response(data=cached, request=request)

        # ?쒕퉬???몄텧
        service = AnalyticsOverviewService(user_id)
        overview = service.get_overview()

        # ?쒕━?쇰씪?댁쫰
        serializer = AnalyticsOverviewSerializer(overview)
        data = serializer.data

        # 罹먯떆 ???
        cache_set(cache_key, data, TTL_ANALYTICS)

        return success_response(data=data, request=request)


@extend_schema_view(
    get=extend_schema(
        tags=['dashboard'],
        summary='愿由ъ옄 ?쇱씪 由ы룷???④굔 議고쉶',
        description='?붿껌 ?좎쭨 湲곗? ?쇱씪 由ы룷??JSON??議고쉶?쒕떎.',
        responses={200: DailyReportSnapshotSerializer},
    )
)
class AdminDailyReportView(APIView):
    """愿由ъ옄 ?쇱씪 由ы룷??議고쉶 API."""

    permission_classes = [IsAdminRole]

    def get(self, request):
        raw_date = str(request.query_params.get("date", "")).strip()
        if not raw_date:
            return error_response(
                code="VALIDATION_ERROR",
                message="date ?뚮씪誘명꽣媛 ?꾩슂?⑸땲??",
                details=[{"field": "date", "reason": "required"}],
                request=request,
            )

        try:
            report_date = datetime.strptime(raw_date, "%Y-%m-%d").date()
        except ValueError:
            return error_response(
                code="VALIDATION_ERROR",
                message="date ?뺤떇? YYYY-MM-DD ?댁뼱???⑸땲??",
                details=[{"field": "date", "reason": "invalid_format"}],
                request=request,
            )

        snapshot = DailyReportSnapshot.objects.filter(report_date=report_date).first()
        data = {
            "date": report_date,
            "exists": snapshot is not None,
            "report": snapshot.payload if snapshot else None,
            "updated_at": snapshot.updated_at if snapshot else None,
        }
        serializer = DailyReportSnapshotSerializer(data)
        return success_response(data=serializer.data, request=request)


@extend_schema_view(
    get=extend_schema(
        tags=['dashboard'],
        summary='愿由ъ옄 湲곌컙 由ы룷???④굔 議고쉶',
        description='?붿껌 ?좎쭨 湲곗? 二?????由ы룷??JSON??議고쉶?쒕떎.',
        responses={200: PeriodicReportSnapshotSerializer},
    )
)
class AdminPeriodicReportView(APIView):
    """愿由ъ옄 湲곌컙 由ы룷??議고쉶 API."""

    permission_classes = [IsAdminRole]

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
            return base_date.replace(month=1, day=1), base_date.replace(month=12, day=31)
        return None, None

    def get(self, request):
        raw_date = str(request.query_params.get("date", "")).strip()
        raw_period = str(request.query_params.get("period", "")).strip().lower()

        if raw_period not in {"week", "month", "year"}:
            return error_response(
                code="VALIDATION_ERROR",
                message="period ?뚮씪誘명꽣??week/month/year 以??섎굹?ъ빞 ?⑸땲??",
                details=[{"field": "period", "reason": "invalid_choice"}],
                request=request,
            )

        if not raw_date:
            return error_response(
                code="VALIDATION_ERROR",
                message="date ?뚮씪誘명꽣媛 ?꾩슂?⑸땲??",
                details=[{"field": "date", "reason": "required"}],
                request=request,
            )

        try:
            base_date = datetime.strptime(raw_date, "%Y-%m-%d").date()
        except ValueError:
            return error_response(
                code="VALIDATION_ERROR",
                message="date ?뺤떇? YYYY-MM-DD ?댁뼱???⑸땲??",
                details=[{"field": "date", "reason": "invalid_format"}],
                request=request,
            )

        period_start, period_end = self._resolve_period_range(raw_period, base_date)
        snapshot = PeriodicReportSnapshot.objects.filter(
            period_type=raw_period,
            period_start=period_start,
            period_end=period_end,
        ).first()

        data = {
            "period": raw_period,
            "period_start": period_start,
            "period_end": period_end,
            "exists": snapshot is not None,
            "report": snapshot.payload if snapshot else None,
            "updated_at": snapshot.updated_at if snapshot else None,
        }
        serializer = PeriodicReportSnapshotSerializer(data)
        return success_response(data=serializer.data, request=request)


@extend_schema_view(
    post=extend_schema(
        tags=['dashboard'],
        summary='愿由ъ옄 ?쇱씪 由ы룷??鍮꾨룞湲??앹꽦 ?붿껌',
        description='?붿껌 ?좎쭨???쇱씪 由ы룷???앹꽦 DAG瑜?鍮꾨룞湲곕줈 ?먯뿉 ?깅줉?쒕떎.',
        request=AdminDailyReportGenerateRequestSerializer,
        responses={
            202: AdminDailyReportGenerateResponseSerializer,
            200: AdminDailyReportGenerateResponseSerializer,
        },
    )
)
class AdminDailyReportGenerateView(APIView):
    """愿由ъ옄 ?쇱씪 由ы룷??鍮꾨룞湲??앹꽦 ?붿껌 API."""

    permission_classes = [IsAdminRole]

    def post(self, request):
        serializer = AdminDailyReportGenerateRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                code="VALIDATION_ERROR",
                message="?붿껌 媛믪씠 ?щ컮瑜댁? ?딆뒿?덈떎.",
                details=_format_serializer_errors(serializer.errors),
                status_code=status.HTTP_400_BAD_REQUEST,
                request=request,
            )

        report_date = serializer.validated_data["date"]
        use_db = serializer.validated_data["use_db"]
        dag_run_id = f"daily-report-{report_date.strftime('%Y%m%d')}"

        airflow_api_url = str(getattr(settings, "AIRFLOW_API_URL", "")).strip().rstrip("/")
        airflow_dag_id = str(getattr(settings, "AIRFLOW_DAG_DAILY_REPORT_ID", "daily_report_dag")).strip()
        airflow_username = str(getattr(settings, "AIRFLOW_API_USERNAME", "")).strip()
        airflow_password = str(getattr(settings, "AIRFLOW_API_PASSWORD", "")).strip()

        if not airflow_api_url:
            return error_response(
                code="CONFIG_ERROR",
                message="AIRFLOW_API_URL ?ㅼ젙???꾩슂?⑸땲??",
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
        auth = (airflow_username, airflow_password) if airflow_username and airflow_password else None

        try:
            airflow_response = requests.post(
                endpoint,
                json=payload,
                auth=auth,
                timeout=10,
            )
        except requests.RequestException as exc:
            logger.warning("Airflow DAG ?몃━嫄??붿껌 ?ㅽ뙣: %s", exc)
            return error_response(
                code="AIRFLOW_UNAVAILABLE",
                message="?쇱씪 由ы룷???앹꽦 ?붿껌???ㅽ뙣?덉뒿?덈떎.",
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
            response_serializer = AdminDailyReportGenerateResponseSerializer(response_data)
            return success_response(
                data=response_serializer.data,
                status_code=status.HTTP_202_ACCEPTED,
                request=request,
            )

        if airflow_response.status_code == status.HTTP_409_CONFLICT:
            response_data["status"] = "already_queued"
            response_serializer = AdminDailyReportGenerateResponseSerializer(response_data)
            return success_response(
                data=response_serializer.data,
                status_code=status.HTTP_200_OK,
                request=request,
            )

        logger.warning(
            "Airflow DAG ?몃━嫄??묐떟 ?ㅻ쪟(status=%s): %s",
            airflow_response.status_code,
            airflow_response.text[:300],
        )
        return error_response(
            code="AIRFLOW_TRIGGER_FAILED",
            message="?쇱씪 由ы룷???앹꽦 ?붿껌???ㅽ뙣?덉뒿?덈떎.",
            details=[{"field": "airflow", "reason": f"status_{airflow_response.status_code}"}],
            status_code=status.HTTP_502_BAD_GATEWAY,
            request=request,
        )


@extend_schema_view(
    post=extend_schema(
        tags=["dashboard"],
        summary="관리자 리포트 비동기 생성 요청",
        description="요청 기간/날짜의 리포트 생성 DAG를 비동기로 큐에 등록합니다.",
        request=AdminReportGenerateRequestSerializer,
        responses={
            202: AdminReportGenerateResponseSerializer,
            200: AdminReportGenerateResponseSerializer,
        },
    )
)
class AdminReportGenerateView(APIView):
    """관리자 리포트 비동기 생성 요청 API."""

    permission_classes = [IsAdminRole]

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

        airflow_api_url = str(getattr(settings, "AIRFLOW_API_URL", "")).strip().rstrip("/")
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
        auth = (airflow_username, airflow_password) if airflow_username and airflow_password else None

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
            details=[{"field": "airflow", "reason": f"status_{airflow_response.status_code}"}],
            status_code=status.HTTP_502_BAD_GATEWAY,
            request=request,
        )
