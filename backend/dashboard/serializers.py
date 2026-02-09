"""
dashboard 앱 시리얼라이저 모듈

사용자 대시보드 관련 시리얼라이저를 정의합니다.
"""

from rest_framework import serializers


# ============================================================
# 대시보드 시리얼라이저
# ============================================================

class DashboardSerializer(serializers.Serializer):
    """
    대시보드 종합 데이터 시리얼라이저

    사용자의 카테고리 선호도, 키워드 선호도, 읽기 이력,
    좋아요 기사, 채팅 통계를 포함합니다.
    """

    # 카테고리 선호도 (예: {"경제": 5, "IT_과학": 3})
    category_preferences = serializers.DictField(
        child=serializers.IntegerField(),
        help_text='카테고리별 좋아요 수',
        required=False,
        default={},
    )

    # 키워드 선호도 (예: {"AI": 10, "반도체": 7})
    keyword_preferences = serializers.DictField(
        child=serializers.IntegerField(),
        help_text='상위 키워드별 등장 횟수',
        required=False,
        default={},
    )

    # 읽기 이력 (최근 7일, 예: {"2026-02-01": 3, "2026-02-02": 5})
    reading_history = serializers.DictField(
        child=serializers.IntegerField(),
        help_text='최근 7일간 날짜별 읽은 기사 수',
        required=False,
        default={},
    )

    # 좋아요 기사 목록 (최근 10개)
    liked_articles = serializers.ListField(
        child=serializers.DictField(),
        help_text='최근 좋아요한 기사 리스트 (id, title, writer, write_date)',
        required=False,
        default=[],
    )

    # 채팅 통계
    chat_stats = serializers.DictField(
        help_text='채팅 관련 통계 (total_sessions, total_messages)',
        required=False,
        default={},
    )
