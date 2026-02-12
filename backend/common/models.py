"""
공통 모델 정의

프로젝트 전반에서 사용되는 공통 데이터베이스 모델을 정의합니다.
"""

from django.conf import settings
from django.db import models


class AuditLog(models.Model):
    """
    감사 로그 모델

    데이터베이스 테이블의 INSERT, UPDATE, DELETE 작업을
    기록하는 감사 로그입니다.

    주요 목적:
        - 데이터 변경 이력 추적
        - 보안 감사 (누가 언제 무엇을 변경했는지)
        - 디버깅 및 문제 해결

    테이블명: mynews_auditlog
    """

    # 변경 작업 유형 선택지
    ACTION_CHOICES = [
        ('INSERT', '생성'),
        ('UPDATE', '수정'),
        ('DELETE', '삭제'),
    ]

    # 변경이 발생한 테이블명
    table_name = models.CharField(
        max_length=50,
        verbose_name='테이블명',
        help_text='변경이 발생한 데이터베이스 테이블명',
    )

    # 변경된 레코드의 ID
    record_id = models.IntegerField(
        verbose_name='레코드 ID',
        help_text='변경된 레코드의 기본 키',
    )

    # 변경 작업 유형 (INSERT, UPDATE, DELETE)
    action = models.CharField(
        max_length=10,
        choices=ACTION_CHOICES,
        verbose_name='작업 유형',
        help_text='수행된 변경 작업의 유형 (INSERT/UPDATE/DELETE)',
    )

    # 변경 전 데이터 (INSERT 시에는 null)
    old_data = models.JSONField(
        null=True,
        blank=True,
        verbose_name='변경 전 데이터',
        help_text='변경 이전의 레코드 데이터 (INSERT 시에는 null)',
    )

    # 변경 후 데이터 (DELETE 시에는 null)
    new_data = models.JSONField(
        null=True,
        blank=True,
        verbose_name='변경 후 데이터',
        help_text='변경 이후의 레코드 데이터 (DELETE 시에는 null)',
    )

    # 변경을 수행한 사용자 (시스템 작업이면 null)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='audit_logs',
        verbose_name='사용자',
        help_text='변경을 수행한 사용자 (시스템 작업이면 null)',
    )

    # 요청 IP 주소
    ip_address = models.GenericIPAddressField(
        null=True,
        blank=True,
        verbose_name='IP 주소',
        help_text='변경 요청의 클라이언트 IP 주소',
    )

    # 요청 User-Agent
    user_agent = models.TextField(
        null=True,
        blank=True,
        verbose_name='User-Agent',
        help_text='변경 요청의 클라이언트 User-Agent 문자열',
    )

    # 감사 로그 생성 시각
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='생성 시각',
        help_text='감사 로그 레코드가 생성된 시각',
    )

    class Meta:
        db_table = 'mynews_auditlog'
        ordering = ['-created_at']
        verbose_name = '감사 로그'
        verbose_name_plural = '감사 로그'
        indexes = [
            # 테이블명 + 레코드 ID로 특정 레코드의 변경 이력 조회 최적화
            models.Index(
                fields=['table_name', 'record_id'],
                name='idx_auditlog_table_record',
            ),
            # 사용자별 변경 이력 조회 최적화
            models.Index(
                fields=['user', 'created_at'],
                name='idx_auditlog_user_created',
            ),
            # 시간 범위 기반 조회 최적화
            models.Index(
                fields=['created_at'],
                name='idx_auditlog_created_at',
            ),
        ]

    def __str__(self):
        return (
            f'[{self.action}] {self.table_name}#{self.record_id} '
            f'({self.created_at})'
        )
