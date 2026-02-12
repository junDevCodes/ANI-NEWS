"""
accounts 앱 뷰 모듈

회원가입, 로그인, 로그아웃, 토큰 갱신 API 뷰를 정의합니다.
"""

import logging
import time as _time
from datetime import timedelta

import requests
from django.conf import settings
from django.contrib.auth import get_user_model
from django.utils import timezone
from drf_spectacular.utils import OpenApiExample, extend_schema, extend_schema_view
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.serializers import (
    EmailVerifySerializer,
    GoogleOAuthSerializer,
    LoginSerializer,
    PasswordChangeSerializer,
    RegisterSerializer,
    TokenRefreshRequestSerializer,
    UserResponseSerializer,
    UserUpdateSerializer,
)
from accounts.models import PasswordHistory, PendingRegistration
from common.exceptions import (
    AccountLockedException,
    AuthenticationException,
    InvalidCredentialsException,
    TokenInvalidException,
    ValidationException,
)
from common.response import error_response, success_response

User = get_user_model()
logger = logging.getLogger('accounts')

# 계정 잠금 관련 상수
MAX_FAILED_ATTEMPTS = 5
LOCK_DURATION_MINUTES = 5


# ============================================================
# 회원가입 뷰
# ============================================================

@extend_schema_view(
    post=extend_schema(
        tags=['auth'],
        summary='회원가입 (이메일 인증 1단계)',
        description='새로운 사용자를 등록합니다. 인증 코드가 이메일로 발송됩니다.',
        request=RegisterSerializer,
        responses={201: UserResponseSerializer},
        examples=[
            OpenApiExample(
                '회원가입 요청',
                value={
                    'email': 'user@example.com',
                    'password': 'Test1234!',
                    'password_confirm': 'Test1234!',
                    'nickname': '뉴스러버',
                },
                request_only=True,
            ),
        ],
    )
)
class RegisterView(APIView):
    """회원가입 API (이메일 인증 2단계)

    Step 1: POST /register → PendingRegistration 생성 + 인증 코드 이메일 발송
    Step 2: POST /verify-email → 인증 코드 확인 → 실제 User 생성
    """

    permission_classes = [AllowAny]
    throttle_scope = 'auth_register'

    # 인증 코드 유효 시간 (분)
    VERIFICATION_EXPIRY_MINUTES = 5

    def post(self, request):
        """
        회원가입 1단계: 인증 코드 발송

        1. 요청 데이터 유효성 검증
        2. PendingRegistration 생성 (기존 대기 건 삭제)
        3. 이메일로 인증 코드 발송
        """
        serializer = RegisterSerializer(data=request.data)

        if not serializer.is_valid():
            raise ValidationException(
                errors=_format_serializer_errors(serializer.errors)
            )

        email = serializer.validated_data['email']
        password = serializer.validated_data['password']
        nickname = serializer.validated_data.get('nickname', '').strip()
        if not nickname:
            nickname = email.split('@')[0]

        # 기존 대기 건 삭제 (같은 이메일)
        PendingRegistration.objects.filter(email=email).delete()

        # 인증 코드 생성
        code = PendingRegistration.generate_code()
        from django.contrib.auth.hashers import make_password
        password_hash = make_password(password)

        pending = PendingRegistration.objects.create(
            email=email,
            password_hash=password_hash,
            nickname=nickname,
            verification_code=code,
            expires_at=timezone.now() + timedelta(
                minutes=self.VERIFICATION_EXPIRY_MINUTES
            ),
        )

        # 이메일 발송 (실패 시 PendingRegistration 롤백)
        try:
            _send_verification_email(email, code)
        except Exception:
            pending.delete()
            logger.error(f"이메일 발송 실패로 가입 대기 롤백: {email}", exc_info=True)
            raise ValidationException(
                errors=[{
                    'field': 'email',
                    'code': 'EMAIL_SEND_FAILED',
                    'message': '인증 코드 이메일 발송에 실패했습니다. 잠시 후 다시 시도해주세요.',
                }]
            )
        logger.info(f"인증 코드 발송 완료: {email}")

        return success_response(
            data={"email": email},
            message="인증 코드가 이메일로 발송되었습니다. 5분 내에 인증을 완료해주세요.",
            status_code=status.HTTP_201_CREATED,
            request=request,
        )


@extend_schema_view(
    post=extend_schema(
        tags=['auth'],
        summary='이메일 인증 확인',
        description='인증 코드를 확인하여 회원가입을 완료합니다.',
        request=EmailVerifySerializer,
        responses={201: UserResponseSerializer},
    )
)
class EmailVerifyView(APIView):
    """이메일 인증 확인 API (회원가입 2단계)"""

    permission_classes = [AllowAny]
    throttle_scope = 'auth_register'

    def post(self, request):
        """
        회원가입 2단계: 인증 코드 확인 → User 생성

        1. 이메일 + 인증 코드 검증
        2. 만료 여부 확인
        3. 실제 User 생성
        4. PendingRegistration 삭제
        """
        serializer = EmailVerifySerializer(data=request.data)
        if not serializer.is_valid():
            raise ValidationException(
                errors=_format_serializer_errors(serializer.errors)
            )

        email = serializer.validated_data['email'].lower()
        code = serializer.validated_data['code']

        # 대기 건 조회
        try:
            pending = PendingRegistration.objects.get(
                email=email, verification_code=code, is_verified=False
            )
        except PendingRegistration.DoesNotExist:
            raise ValidationException(
                errors=[{
                    'field': 'code',
                    'code': 'INVALID_CODE',
                    'message': '인증 코드가 올바르지 않습니다.',
                }]
            )

        # 만료 확인
        if pending.is_expired:
            pending.delete()
            raise ValidationException(
                errors=[{
                    'field': 'code',
                    'code': 'EXPIRED_CODE',
                    'message': '인증 코드가 만료되었습니다. 다시 회원가입을 진행해주세요.',
                }]
            )

        # User 생성 (role='user' 강제: role 주입 방어)
        user = User.objects.create_user(
            username=email,
            email=email,
            password=None,  # set_password 대신 password_hash 직접 사용
            nickname=pending.nickname,
            role='user',
        )
        # 해싱된 비밀번호 직접 설정
        user.password = pending.password_hash
        user.save(update_fields=['password'])

        # PendingRegistration 정리
        pending.delete()

        logger.info(f"이메일 인증 완료 → 사용자 생성: {email}")

        user_data = UserResponseSerializer(user).data
        return success_response(
            data=user_data,
            message="이메일 인증이 완료되었습니다. 로그인해주세요.",
            status_code=status.HTTP_201_CREATED,
            request=request,
        )


# ============================================================
# 로그인 뷰
# ============================================================

@extend_schema_view(
    post=extend_schema(
        tags=['auth'],
        summary='로그인',
        description='이메일/비밀번호로 로그인하여 JWT 토큰(access + refresh)을 발급합니다. 5회 연속 실패 시 5분간 계정 잠금.',
        request=LoginSerializer,
        examples=[
            OpenApiExample(
                '로그인 요청',
                value={'email': 'user@example.com', 'password': 'Test1234!'},
                request_only=True,
            ),
            OpenApiExample(
                '로그인 성공 응답',
                value={
                    'success': True,
                    'data': {
                        'tokens': {
                            'access': 'eyJhbGciOiJIUzI1NiIs...',
                            'refresh': 'eyJhbGciOiJIUzI1NiIs...',
                        },
                        'user': {
                            'id': 1,
                            'email': 'user@example.com',
                            'nickname': '뉴스러버',
                            'role': 'user',
                        },
                    },
                },
                response_only=True,
            ),
        ],
    )
)
class LoginView(APIView):
    """로그인 API"""

    permission_classes = [AllowAny]
    throttle_scope = 'auth_login'

    def post(self, request):
        """
        로그인 처리

        1. 이메일로 사용자 조회
        2. 계정 잠금 상태 확인
        3. 비밀번호 검증
        4. 로그인 실패 횟수 관리 (5회 초과 시 5분 잠금)
        5. JWT 토큰 발급
        """
        serializer = LoginSerializer(data=request.data)

        if not serializer.is_valid():
            raise ValidationException(
                errors=_format_serializer_errors(serializer.errors)
            )

        email = serializer.validated_data['email']
        password = serializer.validated_data['password']

        # 사용자 조회
        try:
            user = User.objects.get(email=email.lower())
        except User.DoesNotExist:
            # 보안상 이메일 존재 여부를 노출하지 않음
            raise InvalidCredentialsException()

        # 계정 잠금 상태 확인
        if user.locked_until and user.locked_until > timezone.now():
            raise AccountLockedException(unlock_at=user.locked_until)

        # 비활성 계정 차단
        if not user.is_active:
            raise InvalidCredentialsException()

        # 잠금 시간이 지났으면 잠금 해제
        if user.locked_until and user.locked_until <= timezone.now():
            user.locked_until = None
            user.failed_login_count = 0
            user.save(update_fields=['locked_until', 'failed_login_count'])

        # 비밀번호 검증
        if not user.check_password(password):
            # 실패 횟수 증가
            user.failed_login_count += 1
            remaining_attempts = MAX_FAILED_ATTEMPTS - user.failed_login_count

            # 최대 실패 횟수 초과 시 계정 잠금
            if user.failed_login_count >= MAX_FAILED_ATTEMPTS:
                user.locked_until = timezone.now() + timedelta(
                    minutes=LOCK_DURATION_MINUTES
                )
                user.save(
                    update_fields=['failed_login_count', 'locked_until']
                )
                logger.warning(
                    f"계정 잠금 발생: {user.email} "
                    f"(잠금 해제: {user.locked_until})"
                )
                raise AccountLockedException(unlock_at=user.locked_until)

            user.save(update_fields=['failed_login_count'])
            raise InvalidCredentialsException(
                remaining_attempts=max(0, remaining_attempts)
            )

        # 로그인 성공 - 실패 횟수 초기화
        user.failed_login_count = 0
        user.locked_until = None
        user.save(update_fields=['failed_login_count', 'locked_until'])

        # JWT 토큰 발급
        from accounts.serializers import CustomTokenObtainPairSerializer
        token = CustomTokenObtainPairSerializer.get_token(user)
        access_token = str(token.access_token)
        refresh_token = str(token)

        logger.info(f"로그인 성공: {user.email}")

        return success_response(
            data={
                'user': UserResponseSerializer(user).data,
                'tokens': {
                    'access_token': access_token,
                    'refresh_token': refresh_token,
                },
            },
            message="로그인에 성공했습니다.",
            request=request,
        )


# ============================================================
# 로그아웃 뷰
# ============================================================

@extend_schema_view(
    post=extend_schema(
        tags=['auth'],
        summary='로그아웃',
        description='Refresh Token을 블랙리스트에 등록하여 로그아웃합니다.',
    )
)
class LogoutView(APIView):
    """로그아웃 API"""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        """
        로그아웃 처리

        Refresh Token을 블랙리스트에 등록하여 무효화합니다.
        """
        refresh_token = request.data.get('refresh_token')

        if not refresh_token:
            return error_response(
                code='VALIDATION_ERROR',
                message='refresh_token은 필수입니다.',
                status_code=status.HTTP_400_BAD_REQUEST,
                request=request,
            )

        try:
            token = RefreshToken(refresh_token)
            token.blacklist()
        except TokenError:
            raise TokenInvalidException()

        logger.info(f"로그아웃 완료: {request.user.email}")

        return success_response(
            data=None,
            message="로그아웃되었습니다.",
            request=request,
        )


# ============================================================
# 토큰 갱신 뷰
# ============================================================

@extend_schema_view(
    post=extend_schema(
        tags=['auth'],
        summary='토큰 갱신',
        description='Refresh Token으로 새로운 Access Token을 발급합니다.',
        request=TokenRefreshRequestSerializer,
    )
)
class TokenRefreshView(APIView):
    """토큰 갱신 API"""

    permission_classes = [AllowAny]
    throttle_scope = 'auth_refresh'

    def post(self, request):
        """
        토큰 갱신 처리

        유효한 Refresh Token으로 새로운 Access Token을 발급합니다.
        """
        serializer = TokenRefreshRequestSerializer(data=request.data)

        if not serializer.is_valid():
            raise ValidationException(
                errors=_format_serializer_errors(serializer.errors)
            )

        refresh_token_str = serializer.validated_data['refresh_token']
        try:
            token_serializer = TokenRefreshSerializer(
                data={'refresh': refresh_token_str}
            )
            if not token_serializer.is_valid():
                raise TokenInvalidException()

            token_data = token_serializer.validated_data
            access_token = token_data['access']
            new_refresh_token = token_data.get('refresh', refresh_token_str)
        except TokenError:
            raise TokenInvalidException()

        return success_response(
            data={
                'tokens': {
                    'access_token': access_token,
                    'refresh_token': new_refresh_token,
                },
            },
            message="토큰이 갱신되었습니다.",
            request=request,
        )


# ============================================================
# 사용자 프로필 뷰
# ============================================================

@extend_schema_view(
    get=extend_schema(
        tags=['auth'],
        summary='사용자 프로필 조회',
        description='현재 로그인한 사용자의 프로필 정보를 반환합니다.',
        responses={200: UserResponseSerializer},
    ),
    patch=extend_schema(
        tags=['auth'],
        summary='사용자 프로필/설정 수정',
        description='닉네임, AI 맞춤 지시사항, 응답 언어 등 사용자 설정을 수정합니다. 최소 1개 이상의 필드가 필요합니다.',
        request=UserUpdateSerializer,
        responses={200: UserResponseSerializer},
    ),
)
class UserProfileView(APIView):
    """사용자 프로필 조회 및 수정 API"""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        """현재 사용자 프로필 조회"""
        user_data = UserResponseSerializer(request.user).data
        return success_response(
            data=user_data,
            message="프로필 조회에 성공했습니다.",
            request=request,
        )

    def patch(self, request):
        """프로필/설정 수정 (닉네임, 맞춤 지시사항, 응답 언어)"""
        serializer = UserUpdateSerializer(
            data=request.data,
            context={'request': request},
        )

        if not serializer.is_valid():
            raise ValidationException(
                errors=_format_serializer_errors(serializer.errors)
            )

        user = request.user
        update_fields = []
        validated = serializer.validated_data

        if 'nickname' in validated:
            user.nickname = validated['nickname']
            update_fields.append('nickname')

        if 'custom_instructions' in validated:
            user.custom_instructions = validated['custom_instructions']
            update_fields.append('custom_instructions')

        if 'response_language' in validated:
            user.response_language = validated['response_language']
            update_fields.append('response_language')

        if update_fields:
            user.save(update_fields=update_fields)

        logger.info(
            "프로필 수정 완료: %s (변경 필드: %s)",
            user.email, ", ".join(update_fields),
        )

        user_data = UserResponseSerializer(user).data
        return success_response(
            data=user_data,
            message="설정이 수정되었습니다.",
            request=request,
        )


# ============================================================
# 비밀번호 변경 뷰
# ============================================================

@extend_schema_view(
    post=extend_schema(
        tags=['auth'],
        summary='비밀번호 변경',
        description='현재 비밀번호를 확인한 후 새 비밀번호로 변경합니다.',
        request=PasswordChangeSerializer,
    ),
)
class PasswordChangeView(APIView):
    """비밀번호 변경 API"""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        """
        비밀번호 변경 처리

        1. 현재 비밀번호 확인
        2. 새 비밀번호 유효성 검증
        3. 비밀번호 변경 및 이력 기록
        """
        serializer = PasswordChangeSerializer(data=request.data)

        if not serializer.is_valid():
            raise ValidationException(
                errors=_format_serializer_errors(serializer.errors)
            )

        user = request.user
        current_password = serializer.validated_data['current_password']
        new_password = serializer.validated_data['new_password']

        # 현재 비밀번호 확인
        if not user.check_password(current_password):
            raise AuthenticationException(
                detail='현재 비밀번호가 올바르지 않습니다.'
            )

        # 비밀번호 이력 검증 (최근 N개 재사용 방지)
        from django.contrib.auth.hashers import check_password as hashers_check
        history_count = getattr(settings, 'PASSWORD_HISTORY_COUNT', 5)
        recent_histories = PasswordHistory.objects.filter(
            user=user
        ).order_by('-created_at')[:history_count]

        for history in recent_histories:
            if hashers_check(new_password, history.password_hash):
                raise ValidationException(
                    errors=[{
                        'field': 'new_password',
                        'code': 'PASSWORD_REUSED',
                        'message': f'최근 {history_count}회 이내에 사용한 비밀번호는 재사용할 수 없습니다.',
                    }]
                )

        # 현재 비밀번호와 동일한지 확인
        if user.check_password(new_password):
            raise ValidationException(
                errors=[{
                    'field': 'new_password',
                    'code': 'PASSWORD_SAME',
                    'message': '현재 비밀번호와 동일한 비밀번호로 변경할 수 없습니다.',
                }]
            )

        # 현재(OLD) 비밀번호를 이력에 먼저 기록 (재사용 방지)
        PasswordHistory.objects.create(
            user=user,
            password_hash=user.password,
        )

        # 비밀번호 변경
        user.set_password(new_password)
        user.save(update_fields=['password'])

        logger.info(f"비밀번호 변경 완료: {user.email}")

        return success_response(
            data=None,
            message="비밀번호가 변경되었습니다.",
            request=request,
        )


# ============================================================
# Google OAuth2 뷰
# ============================================================

GOOGLE_TOKEN_ENDPOINT = 'https://oauth2.googleapis.com/token'


def _is_google_admin_email(email: str) -> bool:
    """Google OAuth 관리자 allowlist 이메일인지 확인한다."""
    normalized_email = str(email or "").strip().lower()
    if not normalized_email:
        return False

    raw_allowlist = getattr(settings, 'GOOGLE_ADMIN_EMAILS', [])
    if isinstance(raw_allowlist, str):
        allowlist = [item.strip().lower() for item in raw_allowlist.split(',') if item.strip()]
    else:
        allowlist = [str(item).strip().lower() for item in raw_allowlist if str(item).strip()]
    return normalized_email in allowlist


@extend_schema_view(
    post=extend_schema(
        tags=['auth'],
        summary='Google OAuth2 로그인',
        description='Google 인가 코드(authorization code)로 로그인하거나 신규 사용자를 생성합니다.',
        request=GoogleOAuthSerializer,
    ),
)
class GoogleOAuthView(APIView):
    """Google OAuth2 로그인 API (authorization code 교환 방식)"""

    permission_classes = [AllowAny]
    throttle_scope = 'auth_login'

    def post(self, request):
        """
        Google OAuth2 로그인 처리

        1. 인가 코드를 Google 토큰 엔드포인트에서 교환
        2. ID Token에서 사용자 정보 추출
        3. 이메일로 기존 사용자 조회 또는 신규 생성
        4. JWT 토큰 발급
        """
        serializer = GoogleOAuthSerializer(data=request.data)

        if not serializer.is_valid():
            raise ValidationException(
                errors=_format_serializer_errors(serializer.errors)
            )

        code = serializer.validated_data['code']

        # Google 인가 코드를 토큰으로 교환
        google_user = _exchange_google_code(code)
        if not google_user:
            raise AuthenticationException(
                detail='Google 인증에 실패했습니다.'
            )

        email = google_user['email'].lower()
        name = google_user.get('name', email.split('@')[0])
        should_be_admin = _is_google_admin_email(email)
        default_role = User.Role.ADMIN if should_be_admin else User.Role.USER

        # 기존 사용자 조회 또는 신규 생성
        user, created = User.objects.get_or_create(
            email=email,
            defaults={
                'username': email,
                'nickname': name,
                'role': default_role,
            },
        )

        if created:
            # 소셜 로그인 사용자는 비밀번호 없이 생성
            user.set_unusable_password()
            user.save()
            logger.info(f"Google OAuth 신규 사용자 생성: {email}")
        else:
            if should_be_admin and user.role != User.Role.ADMIN:
                user.role = User.Role.ADMIN
                user.save(update_fields=['role'])
                logger.info(f"Google OAuth 관리자 자동 승격: {email}")
            logger.info(f"Google OAuth 기존 사용자 로그인: {email}")

        # JWT 토큰 발급
        from accounts.serializers import CustomTokenObtainPairSerializer
        token = CustomTokenObtainPairSerializer.get_token(user)
        access_token = str(token.access_token)
        refresh_token = str(token)

        return success_response(
            data={
                'user': UserResponseSerializer(user).data,
                'tokens': {
                    'access_token': access_token,
                    'refresh_token': refresh_token,
                },
            },
            message="Google 로그인에 성공했습니다.",
            request=request,
        )


def _exchange_google_code(code):
    """
    Google 인가 코드를 토큰 엔드포인트에서 교환하여 사용자 정보를 반환합니다.

    팝업 모드(ux_mode: 'popup')에서는 redirect_uri를 'postmessage'로 설정해야 합니다.

    Args:
        code: Google에서 발급한 authorization code

    Returns:
        dict: 사용자 정보 (email, name) 또는 None
    """
    import base64
    import json

    google_client_id = getattr(settings, 'GOOGLE_CLIENT_ID', '')
    google_client_secret = getattr(settings, 'GOOGLE_CLIENT_SECRET', '')

    if not google_client_id or not google_client_secret:
        logger.warning("Google OAuth 설정 누락: GOOGLE_CLIENT_ID 또는 GOOGLE_CLIENT_SECRET")
        return None

    try:
        # 인가 코드를 토큰으로 교환
        token_response = requests.post(
            GOOGLE_TOKEN_ENDPOINT,
            data={
                'code': code,
                'client_id': google_client_id,
                'client_secret': google_client_secret,
                'redirect_uri': 'postmessage',
                'grant_type': 'authorization_code',
            },
            timeout=10,
        )

        if token_response.status_code != 200:
            logger.warning(
                f"Google 토큰 교환 실패: HTTP {token_response.status_code}"
            )
            return None

        token_data = token_response.json()
        id_token_str = token_data.get('id_token')

        if not id_token_str:
            logger.warning("Google 토큰 교환 실패: id_token 누락")
            return None

        # ID Token 디코딩 (JWT payload 추출)
        # 서명 검증은 Google 토큰 엔드포인트가 보장하므로 생략
        parts = id_token_str.split('.')
        if len(parts) != 3:
            logger.warning("Google ID Token 형식 오류")
            return None

        # Base64url 디코딩 (패딩 보정)
        payload_b64 = parts[1]
        padding = 4 - len(payload_b64) % 4
        if padding != 4:
            payload_b64 += '=' * padding

        payload = json.loads(base64.urlsafe_b64decode(payload_b64))

        # Client ID 검증
        if payload.get('aud') != google_client_id:
            logger.warning("Google ID Token 검증 실패: Client ID 불일치")
            return None

        # 이메일 검증 확인
        if not payload.get('email_verified', False):
            logger.warning("Google ID Token 검증 실패: 이메일 미인증")
            return None

        # exp 만료 검증: 현재 시각 이전이면 만료된 토큰
        if payload.get('exp', 0) < _time.time():
            logger.warning("Google ID Token 검증 실패: 토큰 만료됨")
            return None

        # iss 발급자 검증: Google 공식 발급자만 허용
        valid_issuers = ('accounts.google.com', 'https://accounts.google.com')
        if payload.get('iss') not in valid_issuers:
            logger.warning("Google ID Token 검증 실패: Issuer 불일치")
            return None

        return {
            'email': payload['email'],
            'name': payload.get('name', ''),
        }

    except requests.RequestException:
        logger.warning("Google 토큰 교환 실패: 네트워크 오류")
        return None
    except (json.JSONDecodeError, KeyError, ValueError) as e:
        logger.warning(f"Google ID Token 파싱 실패: {e}")
        return None


# ============================================================
# 이메일 발송 유틸리티
# ============================================================

def _send_verification_email(email: str, code: str):
    """인증 코드 이메일을 발송한다.

    발송 실패 시 예외가 호출자에게 전파된다.
    호출자에서 적절한 에러 응답 및 롤백 처리를 해야 한다.
    """
    from django.core.mail import send_mail

    subject = '[ANI News] 이메일 인증 코드'
    body = (
        f"안녕하세요!\n\n"
        f"ANI News Intelligence 회원가입 인증 코드입니다.\n\n"
        f"인증 코드: {code}\n\n"
        f"이 코드는 5분간 유효합니다.\n"
        f"본인이 요청하지 않았다면 이 이메일을 무시해주세요."
    )

    send_mail(
        subject=subject,
        message=body,
        from_email=None,  # settings.DEFAULT_FROM_EMAIL 사용
        recipient_list=[email],
        fail_silently=False,
    )


# ============================================================
# 유틸리티 함수
# ============================================================

def _format_serializer_errors(errors):
    """
    DRF 시리얼라이저 에러를 표준 에러 상세 형식으로 변환합니다.

    Args:
        errors: 시리얼라이저의 errors 딕셔너리

    Returns:
        list: 표준화된 에러 상세 리스트
    """
    formatted = []
    for field, messages in errors.items():
        if isinstance(messages, list):
            for msg in messages:
                formatted.append({
                    'field': field,
                    'code': 'VALIDATION_ERROR',
                    'message': str(msg),
                })
        else:
            formatted.append({
                'field': field,
                'code': 'VALIDATION_ERROR',
                'message': str(messages),
            })
    return formatted
