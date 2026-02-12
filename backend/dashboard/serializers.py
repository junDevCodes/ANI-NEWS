"""
dashboard ??吏곷젹??紐⑤뱢.

??쒕낫??遺꾩꽍 API ?묐떟 吏곷젹???대옒?ㅻ? ?뺤쓽?쒕떎.
"""

from rest_framework import serializers


class DashboardSerializer(serializers.Serializer):
    """??쒕낫??醫낇빀 ?곗씠??吏곷젹??"""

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
    """遺꾩꽍 ?붿빟 ?뱀뀡 吏곷젹??"""

    monthlyArticleCount = serializers.IntegerField()
    topCategory = serializers.CharField(allow_null=True)
    totalReadingMinutes = serializers.IntegerField()


class InterestDistributionItemSerializer(serializers.Serializer):
    """愿??遺꾪룷 ??ぉ 吏곷젹??"""

    category = serializers.CharField()
    ratio = serializers.IntegerField()
    color = serializers.CharField()


class TimelineItemSerializer(serializers.Serializer):
    """??꾨씪????ぉ 吏곷젹??"""

    id = serializers.IntegerField()
    title = serializers.CharField()
    category = serializers.CharField()
    readDurationMinutes = serializers.IntegerField()
    viewedAt = serializers.CharField()
    thumbnailUrl = serializers.CharField(allow_null=True)


class KeywordCloudItemSerializer(serializers.Serializer):
    """?ㅼ썙???대씪?곕뱶 ??ぉ 吏곷젹??"""

    keyword = serializers.CharField()
    weight = serializers.IntegerField()
    color = serializers.CharField()


class AnalyticsOverviewSerializer(serializers.Serializer):
    """遺꾩꽍 媛쒖슂 ?듯빀 吏곷젹??"""

    summary = AnalyticsSummarySerializer()
    interestDistribution = InterestDistributionItemSerializer(many=True)
    timeline = TimelineItemSerializer(many=True)
    keywordCloud = KeywordCloudItemSerializer(many=True)


class DailyReportSnapshotSerializer(serializers.Serializer):
    """?쇱씪 由ы룷???④굔 ?묐떟 吏곷젹??"""

    date = serializers.DateField()
    exists = serializers.BooleanField()
    report = serializers.JSONField(allow_null=True)
    updated_at = serializers.DateTimeField(allow_null=True)


class PeriodicReportSnapshotSerializer(serializers.Serializer):
    """湲곌컙 由ы룷???④굔 ?묐떟 吏곷젹??"""

    period = serializers.ChoiceField(choices=["week", "month", "year"])
    period_start = serializers.DateField()
    period_end = serializers.DateField()
    exists = serializers.BooleanField()
    report = serializers.JSONField(allow_null=True)
    updated_at = serializers.DateTimeField(allow_null=True)


class AdminDailyReportGenerateRequestSerializer(serializers.Serializer):
    """?쇱씪 由ы룷??鍮꾨룞湲??앹꽦 ?붿껌 吏곷젹??"""

    date = serializers.DateField(required=True)
    use_db = serializers.BooleanField(required=False, default=True)


class AdminDailyReportGenerateResponseSerializer(serializers.Serializer):
    """?쇱씪 由ы룷??鍮꾨룞湲??앹꽦 ?묐떟 吏곷젹??"""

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
