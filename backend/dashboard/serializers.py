"""
대시보드 직렬화 모듈.

대시보드 분석 API 응답 직렬화 클래스를 정의한다.
"""

from rest_framework import serializers


class DashboardSerializer(serializers.Serializer):
    """대시보드 종합 데이터 직렬화."""

    category_preferences = serializers.DictField(
        child=serializers.IntegerField(),
        required=False,
        default={},
    )
    keyword_preferences = serializers.DictField(
        child=serializers.IntegerField(),
        required=False,
        default={},
    )
    reading_history = serializers.DictField(
        child=serializers.IntegerField(),
        required=False,
        default={},
    )
    liked_articles = serializers.ListField(
        child=serializers.DictField(),
        required=False,
        default=[],
    )
    chat_stats = serializers.DictField(
        required=False,
        default={},
    )


class AnalyticsSummarySerializer(serializers.Serializer):
    """분석 요약 섹션 직렬화."""

    monthlyArticleCount = serializers.IntegerField()
    topCategory = serializers.CharField(allow_null=True)
    totalReadingMinutes = serializers.IntegerField()


class InterestDistributionItemSerializer(serializers.Serializer):
    """관심 분포 항목 직렬화."""

    category = serializers.CharField()
    ratio = serializers.IntegerField()
    color = serializers.CharField()


class TimelineItemSerializer(serializers.Serializer):
    """타임라인 항목 직렬화."""

    id = serializers.IntegerField()
    title = serializers.CharField()
    category = serializers.CharField()
    readDurationMinutes = serializers.IntegerField()
    viewedAt = serializers.CharField()
    thumbnailUrl = serializers.CharField(allow_null=True)


class KeywordCloudItemSerializer(serializers.Serializer):
    """키워드 클라우드 항목 직렬화."""

    keyword = serializers.CharField()
    weight = serializers.IntegerField()
    color = serializers.CharField()


class AnalyticsOverviewSerializer(serializers.Serializer):
    """분석 개요 통합 직렬화."""

    summary = AnalyticsSummarySerializer()
    interestDistribution = InterestDistributionItemSerializer(many=True)
    timeline = TimelineItemSerializer(many=True)
    keywordCloud = KeywordCloudItemSerializer(many=True)


class DailyReportSnapshotSerializer(serializers.Serializer):
    """일일 리포트 조회 응답 직렬화."""

    date = serializers.DateField()
    exists = serializers.BooleanField()
    report = serializers.JSONField(allow_null=True)
    updated_at = serializers.DateTimeField(allow_null=True)


class PeriodicReportSnapshotSerializer(serializers.Serializer):
    """기간 리포트 조회 응답 직렬화."""

    period = serializers.ChoiceField(choices=["week", "month", "year"])
    period_start = serializers.DateField()
    period_end = serializers.DateField()
    exists = serializers.BooleanField()
    report = serializers.JSONField(allow_null=True)
    updated_at = serializers.DateTimeField(allow_null=True)


class AdminDailyReportGenerateRequestSerializer(serializers.Serializer):
    """일일 리포트 비동기 생성 요청 직렬화."""

    date = serializers.DateField(required=True)
    use_db = serializers.BooleanField(required=False, default=True)


class AdminDailyReportGenerateResponseSerializer(serializers.Serializer):
    """일일 리포트 비동기 생성 응답 직렬화."""

    date = serializers.DateField()
    dag_run_id = serializers.CharField()
    status = serializers.CharField()


class AdminReportGenerateRequestSerializer(serializers.Serializer):
    """리포트 비동기 생성 요청 직렬화."""

    period = serializers.ChoiceField(
        choices=["daily", "week", "month", "year"],
        required=False,
        default="daily",
    )
    date = serializers.DateField(required=True)
    use_db = serializers.BooleanField(required=False, default=True)
    use_spark = serializers.BooleanField(required=False, default=True)


class AdminReportGenerateResponseSerializer(serializers.Serializer):
    """리포트 비동기 생성 응답 직렬화."""

    period = serializers.ChoiceField(choices=["daily", "week", "month", "year"])
    date = serializers.DateField()
    dag_run_id = serializers.CharField()
    status = serializers.CharField()
