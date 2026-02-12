"""
accounts 앱 시리얼라이저 모듈

회원가입, 로그인, 토큰 관련 시리얼라이저를 정의합니다.
"""

import re

from django.contrib.auth import get_user_model
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

User = get_user_model()


# ============================================================
# 회원가입 시리얼라이저
# ============================================================

class RegisterSerializer(serializers.Serializer):
    """회원가입 요청 시리얼라이저"""

    email = serializers.EmailField(
        max_length=254,
        help_text='사용자 이메일 주소 (중복 불가, 소문자로 정규화)',
    )
    password = serializers.CharField(
        min_length=8, max_length=128, write_only=True,
        help_text='비밀번호 (대소문자, 숫자, 특수문자 각 1자 이상 필수)',
    )
    password_confirm = serializers.CharField(
        write_only=True,
        help_text='비밀번호 확인 (password와 동일해야 함)',
    )
    nickname = serializers.CharField(
        min_length=2, max_length=20, required=False, allow_blank=True,
        help_text='닉네임 (한글/영문/숫자, 2~20자, 미입력 시 이메일 앞부분 사용)',
    )

    def validate_email(self, value):
        """이메일 중복 검사"""
        if User.objects.filter(email=value.lower()).exists():
            raise serializers.ValidationError("이미 사용 중인 이메일입니다.")
        return value.lower()

    def validate_password(self, value):
        """비밀번호 강도 검증"""
        if not re.search(r'[A-Z]', value):
            raise serializers.ValidationError("대문자를 포함해야 합니다.")
        if not re.search(r'[a-z]', value):
            raise serializers.ValidationError("소문자를 포함해야 합니다.")
        if not re.search(r'\d', value):
            raise serializers.ValidationError("숫자를 포함해야 합니다.")
        if not re.search(r'[!@#$%^&*(),.?":{}|<>]', value):
            raise serializers.ValidationError("특수문자를 포함해야 합니다.")
        return value

    def validate_nickname(self, value):
        """닉네임 유효성 검증 (빈 문자열이면 건너뜀)"""
        if not value:
            return value
        if not re.match(r'^[가-힣a-zA-Z0-9]+$', value):
            raise serializers.ValidationError(
                "한글, 영문, 숫자만 사용 가능합니다."
            )
        if User.objects.filter(nickname=value).exists():
            raise serializers.ValidationError("이미 사용 중인 닉네임입니다.")
        return value

    def validate(self, data):
        """비밀번호 일치 확인"""
        if data.get('password') != data.get('password_confirm'):
            raise serializers.ValidationError(
                {'password_confirm': '비밀번호가 일치하지 않습니다.'}
            )
        return data

    def create(self, validated_data):
        """사용자 생성 (닉네임 미입력 시 이메일 앞부분을 기본값으로 사용)"""
        validated_data.pop('password_confirm')
        nickname = validated_data.get('nickname', '').strip()
        if not nickname:
            # 이메일 @ 앞부분을 기본 닉네임으로 사용
            nickname = validated_data['email'].split('@')[0]
        user = User.objects.create_user(
            username=validated_data['email'],
            email=validated_data['email'],
            password=validated_data['password'],
            nickname=nickname,
            role='user',  # role 주입 공격 방어: 항상 일반 사용자로 생성
        )
        return user


# ============================================================
# 사용자 응답 시리얼라이저
# ============================================================

class UserResponseSerializer(serializers.ModelSerializer):
    """사용자 응답 시리얼라이저"""

    class Meta:
        model = User
        fields = [
            'id', 'email', 'nickname', 'role', 'date_joined',
            'custom_instructions', 'response_language',
        ]
        extra_kwargs = {
            'id': {'help_text': '사용자 고유 ID'},
            'email': {'help_text': '이메일 주소'},
            'nickname': {'help_text': '사용자 닉네임'},
            'role': {'help_text': '사용자 역할 (user, admin)'},
            'date_joined': {'help_text': '가입 일시 (ISO 8601)'},
            'custom_instructions': {'help_text': 'AI 맞춤 지시사항 (최대 1500자)'},
            'response_language': {'help_text': '선호 응답 언어 (ko, en, auto)'},
        }


# ============================================================
# JWT 토큰 시리얼라이저
# ============================================================

class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    """커스텀 JWT 토큰 시리얼라이저 - 토큰에 사용자 정보 포함"""

    username_field = 'email'

    @classmethod
    def get_token(cls, user):
        """토큰에 사용자 이메일, 닉네임, 역할을 클레임으로 추가"""
        token = super().get_token(user)
        token['email'] = user.email
        token['nickname'] = user.nickname
        token['role'] = user.role
        return token


# ============================================================
# 로그인 시리얼라이저
# ============================================================

class LoginSerializer(serializers.Serializer):
    """로그인 요청 시리얼라이저"""

    email = serializers.EmailField(help_text='등록된 이메일 주소')
    password = serializers.CharField(
        write_only=True, help_text='비밀번호',
    )


# ============================================================
# 토큰 갱신 시리얼라이저
# ============================================================

class TokenRefreshRequestSerializer(serializers.Serializer):
    """토큰 갱신 요청 시리얼라이저"""

    refresh_token = serializers.CharField(
        help_text='갱신 토큰 (로그인 시 발급된 refresh token)',
    )


# ============================================================
# 사용자 프로필 수정 시리얼라이저
# ============================================================

class UserUpdateSerializer(serializers.Serializer):
    """사용자 프로필/설정 수정 요청 시리얼라이저"""

    nickname = serializers.CharField(
        min_length=2, max_length=20, required=False,
        help_text='새 닉네임 (한글/영문/숫자, 2~20자, 중복 불가)',
    )
    custom_instructions = serializers.CharField(
        max_length=1500, required=False, allow_blank=True,
        help_text='AI 맞춤 지시사항 (최대 1500자, 빈 문자열로 초기화 가능)',
    )
    response_language = serializers.ChoiceField(
        choices=[('ko', '한국어'), ('en', '영어'), ('auto', '자동')],
        required=False,
        help_text='선호 응답 언어 (ko, en, auto)',
    )

    def validate_nickname(self, value):
        """닉네임 유효성 검증 (한글/영문/숫자만, 중복 검사)"""
        if not re.match(r'^[가-힣a-zA-Z0-9]+$', value):
            raise serializers.ValidationError(
                "한글, 영문, 숫자만 사용 가능합니다."
            )
        # 현재 사용자 자신의 닉네임은 중복 검사에서 제외
        request = self.context.get('request')
        qs = User.objects.filter(nickname=value)
        if request and request.user:
            qs = qs.exclude(pk=request.user.pk)
        if qs.exists():
            raise serializers.ValidationError("이미 사용 중인 닉네임입니다.")
        return value

    def validate(self, data):
        """최소 1개 이상의 필드가 포함되어야 한다."""
        if not data:
            raise serializers.ValidationError("수정할 항목이 없습니다.")
        return data


# ============================================================
# 비밀번호 변경 시리얼라이저
# ============================================================

class PasswordChangeSerializer(serializers.Serializer):
    """비밀번호 변경 요청 시리얼라이저"""

    current_password = serializers.CharField(
        write_only=True,
        help_text='현재 비밀번호',
    )
    new_password = serializers.CharField(
        min_length=8, max_length=128, write_only=True,
        help_text='새 비밀번호 (대소문자, 숫자, 특수문자 각 1자 이상 필수, 최근 5개 이력과 다른 값)',
    )
    new_password_confirm = serializers.CharField(
        write_only=True,
        help_text='새 비밀번호 확인 (new_password와 동일해야 함)',
    )

    def validate_new_password(self, value):
        """새 비밀번호 강도 검증"""
        if not re.search(r'[A-Z]', value):
            raise serializers.ValidationError("대문자를 포함해야 합니다.")
        if not re.search(r'[a-z]', value):
            raise serializers.ValidationError("소문자를 포함해야 합니다.")
        if not re.search(r'\d', value):
            raise serializers.ValidationError("숫자를 포함해야 합니다.")
        if not re.search(r'[!@#$%^&*(),.?":{}|<>]', value):
            raise serializers.ValidationError("특수문자를 포함해야 합니다.")
        return value

    def validate(self, data):
        """새 비밀번호 일치 확인"""
        if data.get('new_password') != data.get('new_password_confirm'):
            raise serializers.ValidationError(
                {'new_password_confirm': '새 비밀번호가 일치하지 않습니다.'}
            )
        return data


# ============================================================
# Google OAuth2 시리얼라이저
# ============================================================

class EmailVerifySerializer(serializers.Serializer):
    """이메일 인증 코드 확인 시리얼라이저"""

    email = serializers.EmailField(help_text='인증 대상 이메일 주소')
    code = serializers.CharField(
        min_length=6, max_length=6,
        help_text='6자리 이메일 인증 코드',
    )


class GoogleOAuthSerializer(serializers.Serializer):
    """Google OAuth2 인가 코드 요청 시리얼라이저"""

    code = serializers.CharField(
        help_text='Google에서 발급한 인가 코드 (authorization_code)',
    )
