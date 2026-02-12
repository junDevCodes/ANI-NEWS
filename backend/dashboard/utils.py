"""dashboard 유틸리티 함수"""

import datetime
import re

from django.utils import timezone


def parse_period(period_str: str) -> tuple:
    """기간 문자열을 (from_date, to_date) 튜플로 변환한다.

    지원 형식: '7d', '30d', '90d' (기본값: '7d')
    to_date는 오늘, from_date는 오늘 - N일.

    Returns:
        tuple[datetime.date, datetime.date]: (from_date, to_date)
    """
    today = timezone.now().date()

    match = re.match(r"^(\d+)d$", period_str or "7d")
    if match:
        days = int(match.group(1))
    else:
        days = 7

    # 최대 365일 제한
    days = min(days, 365)

    from_date = today - datetime.timedelta(days=days - 1)
    return from_date, today
