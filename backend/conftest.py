"""
프로젝트 전역 테스트 설정 및 공통 Fixture

모든 앱 테스트에서 공유되는 fixture를 정의합니다.
Django TestCase 기반 테스트에서도 사용 가능합니다.
"""

import os

# 테스트 실행 시 기본 설정 모듈 지정
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.testing")
