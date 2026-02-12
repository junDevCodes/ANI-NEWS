"""
대시보드 직렬화 모듈.

대시보드 분석 API 응답 직렬화 클래스를 정의한다.
"""

from rest_framework import serializers


class DashboardSerializer(serializers.Serializer):
    """대시보드 종합 데이터 직렬화."""

    category_preferences = serializers.DictField(
        child=serializers.IntegerField(),
        help_text="카테고리별 좋아요 수",
        required=False,
        default={},
    )
    keyword_preferences = serializers.DictField(
        child=serializers.IntegerField(),
        help_text="상위 키워드별 등장 횟수",
        required=False,
        default={},
    )
    reading_history = serializers.DictField(
        child=serializers.IntegerField(),
        help_text="최근 7일간 날짜별 읽은 기사 수",
        required=False,
        default={},
    )
    liked_articles = serializers.ListField(
        child=serializers.DictField(),
        help_text="최근 좋아요한 기사 리스트 (id, title, writer, write_date)",
        required=False,
        default=[],
    )
    chat_stats = serializers.DictField(
        help_text="채팅 관련 통계 (total_sessions, total_messages)",
        required=False,
        default={},
    )


class AnalyticsSummarySerializer(serializers.Serializer):
    """분석 요약 섹션 직렬화."""

    monthlyArticleCount = serializers.IntegerField(help_text="이번 달 읽은 기사 수")
    topCategory = serializers.CharField(help_text="가장 많이 읽은 카테고리", allow_null=True)
    totalReadingMinutes = serializers.IntegerField(help_text="총 읽기 시간 (분)")
    readingStreak = serializers.IntegerField(help_text="연속 읽기 일수", default=0)


class InterestDistributionItemSerializer(serializers.Serializer):
    """관심 분포 항목 직렬화."""

    category = serializers.CharField(help_text="카테고리명")
    ratio = serializers.IntegerField(help_text="비율 (%)")
    color = serializers.CharField(help_text="HEX 색상 코드")


class TimelineItemSerializer(serializers.Serializer):
    """타임라인 항목 직렬화."""

    id = serializers.IntegerField(help_text="기사 ID")
    title = serializers.CharField(help_text="기사 제목")
    category = serializers.CharField(help_text="카테고리명")
    readDurationMinutes = serializers.IntegerField(help_text="읽기 시간 (분)")
    viewedAt = serializers.CharField(help_text="조회 시각 (ISO 8601)")
    thumbnailUrl = serializers.CharField(help_text="썸네일 URL", allow_null=True)


class KeywordCloudItemSerializer(serializers.Serializer):
    """키워드 클라우드 항목 직렬화."""

    keyword = serializers.CharField(help_text="키워드")
    weight = serializers.IntegerField(help_text="가중치 (1~12)")
    color = serializers.CharField(help_text="HEX 색상 코드")


class AnalyticsOverviewSerializer(serializers.Serializer):
    """분석 개요 통합 직렬화."""

    summary = AnalyticsSummarySerializer(help_text="요약 통계")
    interestDistribution = InterestDistributionItemSerializer(
        many=True,
        help_text="관심 분포",
    )
    timeline = TimelineItemSerializer(many=True, help_text="읽기 타임라인")
    keywordCloud = KeywordCloudItemSerializer(many=True, help_text="키워드 클라우드")
    activityHeatmap = serializers.ListField(
        child=serializers.DictField(),
        help_text="최근 7일 시간대별 활동 히트맵 (date, hour, count)",
        required=False,
        default=[],
    )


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
