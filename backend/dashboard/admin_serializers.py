"""관리자 통계 API 시리얼라이저

4개 관리자 API 엔드포인트의 응답 구조를 정의한다.
"""

from rest_framework import serializers


# ============================================================
# Overview 응답
# ============================================================

class DayStatsSerializer(serializers.Serializer):
    """단일 날짜의 플랫폼 통계"""

    dau = serializers.IntegerField(help_text="일간 활성 사용자(DAU)")
    new_users = serializers.IntegerField(help_text="신규 가입자 수")
    articles_collected = serializers.IntegerField(help_text="당일 수집 기사 수")
    total_reads = serializers.IntegerField(help_text="당일 읽기 수")
    total_likes = serializers.IntegerField(help_text="당일 좋아요 수")
    total_chat_sessions = serializers.IntegerField(help_text="당일 채팅 세션 수")


class ChangeSerializer(serializers.Serializer):
    """오늘 vs 어제 변동률"""

    dau = serializers.FloatField(help_text="DAU 변동률 (%)")
    new_users = serializers.FloatField(help_text="신규 가입 변동률 (%)")
    articles_collected = serializers.FloatField(help_text="기사 수집 변동률 (%)")
    total_reads = serializers.FloatField(help_text="읽기 변동률 (%)")
    total_likes = serializers.FloatField(help_text="좋아요 변동률 (%)")
    total_chat_sessions = serializers.FloatField(help_text="채팅 세션 변동률 (%)")


class CumulativeSerializer(serializers.Serializer):
    """누적 지표"""

    total_users = serializers.IntegerField(help_text="누적 사용자 수")
    total_articles = serializers.IntegerField(help_text="누적 기사 수")


class AdminOverviewSerializer(serializers.Serializer):
    """관리자 개요 응답"""

    today = DayStatsSerializer(help_text="오늘 통계")
    yesterday = DayStatsSerializer(help_text="어제 통계")
    change_percent = ChangeSerializer(help_text="변동률 (%)")
    cumulative = CumulativeSerializer(help_text="누적 지표")


# ============================================================
# Users 응답
# ============================================================

class DailyUserStatsItemSerializer(serializers.Serializer):
    """일별/시간별 사용자 활동 항목"""

    date = serializers.DateField(help_text="날짜")
    label = serializers.CharField(
        help_text="표시 라벨 (시간별: '0시'~'23시')",
        required=False,
        allow_blank=True,
    )
    dau = serializers.IntegerField(help_text="DAU")
    new_users = serializers.IntegerField(help_text="신규 가입자 수")
    active_readers = serializers.IntegerField(help_text="읽기 참여 사용자 수")
    active_likers = serializers.IntegerField(help_text="좋아요 참여 사용자 수")
    active_chatters = serializers.IntegerField(help_text="채팅 참여 사용자 수")


class UserStatsSummarySerializer(serializers.Serializer):
    """사용자 통계 요약"""

    avg_dau = serializers.FloatField(help_text="평균 DAU")
    total_new_users = serializers.IntegerField(help_text="기간 내 총 신규 가입")
    peak_dau = serializers.IntegerField(help_text="피크 DAU")
    peak_date = serializers.DateField(help_text="피크 DAU 날짜", allow_null=True)


class AdminUserStatsSerializer(serializers.Serializer):
    """관리자 사용자 통계 응답"""

    granularity = serializers.CharField(
        help_text="데이터 단위 (daily / hourly)",
        required=False,
        default="daily",
    )
    daily = DailyUserStatsItemSerializer(many=True, help_text="일별/시간별 데이터")
    summary = UserStatsSummarySerializer(help_text="기간 요약")


# ============================================================
# Content 응답
# ============================================================

class DailyContentItemSerializer(serializers.Serializer):
    """일별/시간별 콘텐츠 항목"""

    date = serializers.DateField(help_text="날짜")
    label = serializers.CharField(
        help_text="표시 라벨 (시간별: '0시'~'23시')",
        required=False,
        allow_blank=True,
    )
    articles_collected = serializers.IntegerField(help_text="수집 기사 수")
    articles_read = serializers.IntegerField(help_text="읽힌 기사 수")
    articles_liked = serializers.IntegerField(help_text="좋아요된 기사 수")


class CategoryDistributionSerializer(serializers.Serializer):
    """카테고리별 분포"""

    category = serializers.CharField(help_text="카테고리명")
    count = serializers.IntegerField(help_text="기사 수")
    ratio = serializers.FloatField(help_text="비율 (%)")


class TopArticleSerializer(serializers.Serializer):
    """인기 기사"""

    id = serializers.IntegerField(help_text="기사 ID")
    title = serializers.CharField(help_text="기사 제목")
    category = serializers.CharField(help_text="카테고리명", allow_null=True)
    view_count = serializers.IntegerField(help_text="조회수")
    like_count = serializers.IntegerField(help_text="좋아요수")


class AdminContentStatsSerializer(serializers.Serializer):
    """관리자 콘텐츠 통계 응답"""

    granularity = serializers.CharField(
        help_text="데이터 단위 (daily / hourly)",
        required=False,
        default="daily",
    )
    daily = DailyContentItemSerializer(many=True, help_text="일별/시간별 수집 추이")
    category_distribution = CategoryDistributionSerializer(
        many=True, help_text="카테고리별 분포",
    )
    top_articles = TopArticleSerializer(many=True, help_text="인기 기사 Top 10")


# ============================================================
# System 응답
# ============================================================

class ServiceStatusSerializer(serializers.Serializer):
    """서비스 상태"""

    status = serializers.CharField(help_text="up / down")
    latency_ms = serializers.FloatField(
        help_text="응답 시간 (ms)", allow_null=True,
    )


class SystemCountsSerializer(serializers.Serializer):
    """시스템 카운트"""

    total_users = serializers.IntegerField(help_text="총 사용자 수")
    total_articles = serializers.IntegerField(help_text="총 기사 수")
    total_categories = serializers.IntegerField(help_text="총 카테고리 수")
    total_chat_sessions = serializers.IntegerField(help_text="총 채팅 세션 수")


class AdminSystemSerializer(serializers.Serializer):
    """관리자 시스템 상태 응답"""

    database = ServiceStatusSerializer(help_text="DB 상태")
    elasticsearch = ServiceStatusSerializer(help_text="ES 상태")
    counts = SystemCountsSerializer(help_text="시스템 카운트")
