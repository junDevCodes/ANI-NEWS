import secrets
import string

from django.contrib.auth.models import AbstractUser
from django.core.validators import MaxLengthValidator
from django.db import models
from django.utils import timezone


class User(AbstractUser):
    """커스텀 사용자 모델"""

    class Role(models.TextChoices):
        """사용자 역할"""
        USER = 'user', '일반 사용자'
        ADMIN = 'admin', '관리자'

    # 이메일을 고유 식별자로 사용
    email = models.EmailField('이메일', max_length=254, unique=True)
    # 사용자 닉네임 (선택)
    nickname = models.CharField('닉네임', max_length=20, blank=True, default='')
    # 사용자 역할 (RBAC)
    role = models.CharField(
        '역할',
        max_length=10,
        choices=Role.choices,
        default=Role.USER,
        db_index=True,
    )
    # 로그인 실패 횟수 (계정 잠금 판단용)
    failed_login_count = models.IntegerField('로그인 실패 횟수', default=0)
    # 계정 잠금 해제 시간 (null이면 잠금 아님)
    locked_until = models.DateTimeField(
        '계정 잠금 해제 시간', null=True, blank=True
    )
    # AI 챗봇 맞춤 지시사항 (매 대화 시 시스템 프롬프트에 주입)
    custom_instructions = models.TextField(
        '맞춤 지시사항',
        blank=True,
        default='',
        validators=[MaxLengthValidator(1500)],
        help_text='AI 응답 시 적용할 맞춤 지시사항 (최대 1500자)',
    )
    # 선호 응답 언어
    response_language = models.CharField(
        '응답 언어',
        max_length=10,
        default='ko',
        choices=[('ko', '한국어'), ('en', '영어'), ('auto', '자동')],
        help_text='AI 응답 언어 (ko: 한국어, en: 영어, auto: 자동)',
    )

    # 이메일을 로그인 필드로 사용
    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['username']

    class Meta:
        db_table = 'auth_user'
        verbose_name = '사용자'
        verbose_name_plural = '사용자 목록'

    def __str__(self):
        return self.email

    def save(self, *args, **kwargs):
        """role ↔ is_staff 자동 동기화"""
        # superuser는 항상 admin + is_staff
        if self.is_superuser:
            self.role = self.Role.ADMIN
            self.is_staff = True
        elif self.role == self.Role.ADMIN:
            self.is_staff = True
        else:
            self.is_staff = False

        # update_fields에 role이 포함되면 is_staff도 함께 업데이트
        update_fields = kwargs.get('update_fields')
        if update_fields is not None:
            field_set = set(update_fields)
            if 'role' in field_set and 'is_staff' not in field_set:
                kwargs['update_fields'] = list(update_fields) + ['is_staff']
            if 'is_superuser' in field_set:
                if 'role' not in field_set:
                    kwargs['update_fields'] = list(kwargs['update_fields']) + ['role']
                if 'is_staff' not in field_set:
                    kwargs['update_fields'] = list(kwargs['update_fields']) + ['is_staff']

        super().save(*args, **kwargs)

    @property
    def is_admin(self) -> bool:
        """관리자 역할인지 확인"""
        return self.role == self.Role.ADMIN


class PendingRegistration(models.Model):
    """이메일 인증 대기 중인 회원가입 요청"""

    # 인증 대기 이메일
    email = models.EmailField('이메일', max_length=254, db_index=True)
    # 해싱된 비밀번호 (User 생성 시 사용)
    password_hash = models.CharField('비밀번호 해시', max_length=128)
    # 닉네임
    nickname = models.CharField('닉네임', max_length=20, blank=True, default='')
    # 6자리 인증 코드
    verification_code = models.CharField('인증 코드', max_length=6)
    # 인증 코드 만료 시간
    expires_at = models.DateTimeField('만료일시')
    # 인증 완료 여부
    is_verified = models.BooleanField('인증 완료', default=False)
    created_at = models.DateTimeField('생성일시', auto_now_add=True)

    class Meta:
        db_table = 'mynews_pendingregistration'
        ordering = ['-created_at']
        verbose_name = '가입 대기'

    def __str__(self):
        return f"{self.email} ({self.verification_code})"

    @staticmethod
    def generate_code() -> str:
        """6자리 숫자 인증 코드를 생성한다."""
        return ''.join(secrets.choice(string.digits) for _ in range(6))

    @property
    def is_expired(self) -> bool:
        """인증 코드가 만료되었는지 확인한다."""
        return timezone.now() > self.expires_at


class PasswordHistory(models.Model):
    """비밀번호 이력 (재사용 방지)"""

    # 비밀번호 이력을 남길 사용자
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='password_histories',
    )
    # 해싱된 비밀번호 값
    password_hash = models.CharField('비밀번호 해시', max_length=128)
    # 비밀번호 변경 일시
    created_at = models.DateTimeField('생성일시', auto_now_add=True)

    class Meta:
        db_table = 'mynews_passwordhistory'
        ordering = ['-created_at']
        verbose_name = '비밀번호 이력'

    def __str__(self):
        return f"{self.user.email} - {self.created_at}"
