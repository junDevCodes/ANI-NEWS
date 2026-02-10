"""
accounts 앱 URL 설정

인증 관련 API 엔드포인트를 정의합니다.
"""

from django.urls import path

from accounts.views import (
    EmailVerifyView,
    GoogleOAuthView,
    LoginView,
    LogoutView,
    PasswordChangeView,
    RegisterView,
    TokenRefreshView,
    UserProfileView,
)

app_name = 'accounts'

urlpatterns = [
    # 회원가입 (1단계: 인증 코드 발송)
    path('register', RegisterView.as_view(), name='auth-register'),
    # 이메일 인증 확인 (2단계: 인증 코드 확인 → User 생성)
    path('verify-email', EmailVerifyView.as_view(), name='auth-verify-email'),
    # 로그인
    path('login', LoginView.as_view(), name='auth-login'),
    # Google OAuth2 로그인
    path('google', GoogleOAuthView.as_view(), name='auth-google'),
    # 로그아웃
    path('logout', LogoutView.as_view(), name='auth-logout'),
    # 토큰 갱신
    path('token/refresh', TokenRefreshView.as_view(), name='auth-token-refresh'),
    # 사용자 프로필 조회/수정
    path('user', UserProfileView.as_view(), name='auth-user'),
    # 비밀번호 변경
    path('password/change', PasswordChangeView.as_view(), name='auth-password-change'),
]
