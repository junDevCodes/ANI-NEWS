# SSAFY Custom News - 예외 처리 및 에러 핸들링 가이드

## 문서 정보

| 항목 | 내용 |
|------|------|
| **문서 버전** | v1.0.0 |
| **최종 수정일** | 2026-02-06 |
| **작성자** | Backend Team |

---

## 1. 예외 처리 아키텍처

### 1.1 예외 처리 계층 구조

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                            예외 처리 계층 구조                                    │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│  Layer 1: Presentation (Controller/View)                                        │
│  ┌─────────────────────────────────────────────────────────────────────────┐   │
│  │  • HTTP 요청 유효성 검증                                                  │   │
│  │  • 인증/인가 예외 처리                                                    │   │
│  │  • Rate Limit 예외 처리                                                   │   │
│  └─────────────────────────────────────────────────────────────────────────┘   │
│                              ▼                                                  │
│  Layer 2: Application (Service)                                                 │
│  ┌─────────────────────────────────────────────────────────────────────────┐   │
│  │  • 비즈니스 로직 예외 처리                                                │   │
│  │  • 외부 서비스 호출 예외 처리 (OpenAI, ES 등)                             │   │
│  │  • 트랜잭션 예외 처리                                                     │   │
│  └─────────────────────────────────────────────────────────────────────────┘   │
│                              ▼                                                  │
│  Layer 3: Domain (Model)                                                        │
│  ┌─────────────────────────────────────────────────────────────────────────┐   │
│  │  • 도메인 규칙 위반 예외                                                  │   │
│  │  • 엔티티 상태 예외                                                       │   │
│  └─────────────────────────────────────────────────────────────────────────┘   │
│                              ▼                                                  │
│  Layer 4: Infrastructure (Repository/External)                                  │
│  ┌─────────────────────────────────────────────────────────────────────────┐   │
│  │  • 데이터베이스 예외 처리                                                 │   │
│  │  • 네트워크 예외 처리                                                     │   │
│  │  • 파일 시스템 예외 처리                                                  │   │
│  └─────────────────────────────────────────────────────────────────────────┘   │
│                                                                                  │
│  Global Exception Handler ◄──────────────────────────────────────────────────  │
│  ┌─────────────────────────────────────────────────────────────────────────┐   │
│  │  • 모든 계층의 예외를 최종 처리                                           │   │
│  │  • 표준화된 에러 응답 생성                                                │   │
│  │  • 로깅 및 모니터링                                                       │   │
│  └─────────────────────────────────────────────────────────────────────────┘   │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

### 1.2 예외 처리 원칙

| 원칙 | 설명 |
|------|------|
| **Fail Fast** | 오류 발생 시 즉시 실패하고 명확한 메시지 반환 |
| **Don't Swallow Exceptions** | 예외를 무시하지 않고 적절히 처리 또는 전파 |
| **Specific to General** | 구체적인 예외부터 처리 후 일반 예외 처리 |
| **Log at Boundary** | 시스템 경계에서만 로깅 (중복 로깅 방지) |
| **User-Friendly Messages** | 사용자에게는 친화적 메시지, 개발자에게는 상세 정보 |

---

## 2. 커스텀 예외 클래스

### 2.1 기본 예외 클래스 계층

```python
# backend/core/exceptions.py

from rest_framework.exceptions import APIException
from rest_framework import status


class BaseCustomException(APIException):
    """모든 커스텀 예외의 기본 클래스"""

    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    default_code = 'SYSTEM_INTERNAL_ERROR'
    default_detail = '서버 오류가 발생했습니다.'

    def __init__(self, detail=None, code=None, extra_data=None):
        if detail is None:
            detail = self.default_detail
        if code is None:
            code = self.default_code

        self.code = code
        self.extra_data = extra_data or {}
        super().__init__(detail=detail, code=code)


# ============================================================
# 인증 관련 예외 (4xx)
# ============================================================

class AuthenticationException(BaseCustomException):
    """인증 관련 기본 예외"""
    status_code = status.HTTP_401_UNAUTHORIZED
    default_code = 'AUTH_ERROR'
    default_detail = '인증에 실패했습니다.'


class InvalidCredentialsException(AuthenticationException):
    """잘못된 인증 정보"""
    default_code = 'AUTH_INVALID_CREDENTIALS'
    default_detail = '이메일 또는 비밀번호가 올바르지 않습니다.'

    def __init__(self, remaining_attempts=None):
        extra_data = {}
        if remaining_attempts is not None:
            extra_data['remaining_attempts'] = remaining_attempts
        super().__init__(extra_data=extra_data)


class TokenExpiredException(AuthenticationException):
    """토큰 만료"""
    default_code = 'AUTH_TOKEN_EXPIRED'
    default_detail = '인증 토큰이 만료되었습니다. 다시 로그인해주세요.'


class TokenInvalidException(AuthenticationException):
    """유효하지 않은 토큰"""
    default_code = 'AUTH_TOKEN_INVALID'
    default_detail = '유효하지 않은 인증 토큰입니다.'


class AccountLockedException(BaseCustomException):
    """계정 잠금"""
    status_code = status.HTTP_423_LOCKED
    default_code = 'AUTH_ACCOUNT_LOCKED'
    default_detail = '계정이 일시적으로 잠겼습니다.'

    def __init__(self, unlock_at=None):
        extra_data = {}
        if unlock_at:
            extra_data['unlock_at'] = unlock_at.isoformat()
        super().__init__(extra_data=extra_data)


class PermissionDeniedException(BaseCustomException):
    """권한 부족"""
    status_code = status.HTTP_403_FORBIDDEN
    default_code = 'AUTH_PERMISSION_DENIED'
    default_detail = '해당 작업을 수행할 권한이 없습니다.'


class EmailNotVerifiedException(BaseCustomException):
    """이메일 미인증"""
    status_code = status.HTTP_403_FORBIDDEN
    default_code = 'AUTH_EMAIL_NOT_VERIFIED'
    default_detail = '이메일 인증이 필요합니다.'


# ============================================================
# 리소스 관련 예외 (4xx)
# ============================================================

class ResourceNotFoundException(BaseCustomException):
    """리소스 없음"""
    status_code = status.HTTP_404_NOT_FOUND
    default_code = 'RESOURCE_NOT_FOUND'
    default_detail = '요청한 리소스를 찾을 수 없습니다.'

    def __init__(self, resource_type=None, resource_id=None):
        if resource_type and resource_id:
            detail = f'{resource_type} ID {resource_id}을(를) 찾을 수 없습니다.'
        else:
            detail = self.default_detail
        super().__init__(detail=detail)


class ArticleNotFoundException(ResourceNotFoundException):
    """기사 없음"""
    default_code = 'ARTICLE_NOT_FOUND'

    def __init__(self, article_id=None):
        super().__init__(resource_type='기사', resource_id=article_id)


class ArticleDeletedException(BaseCustomException):
    """삭제된 기사"""
    status_code = status.HTTP_410_GONE
    default_code = 'ARTICLE_DELETED'
    default_detail = '삭제된 기사입니다.'


class ChatSessionNotFoundException(ResourceNotFoundException):
    """채팅 세션 없음"""
    default_code = 'CHAT_SESSION_NOT_FOUND'

    def __init__(self, session_id=None):
        super().__init__(resource_type='채팅 세션', resource_id=session_id)


class UserNotFoundException(ResourceNotFoundException):
    """사용자 없음"""
    default_code = 'USER_NOT_FOUND'

    def __init__(self, user_id=None):
        super().__init__(resource_type='사용자', resource_id=user_id)


# ============================================================
# 비즈니스 로직 예외 (4xx)
# ============================================================

class BusinessLogicException(BaseCustomException):
    """비즈니스 로직 예외"""
    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    default_code = 'BUSINESS_LOGIC_ERROR'
    default_detail = '요청을 처리할 수 없습니다.'


class ArticleAlreadyLikedException(BaseCustomException):
    """이미 좋아요한 기사"""
    status_code = status.HTTP_409_CONFLICT
    default_code = 'ARTICLE_ALREADY_LIKED'
    default_detail = '이미 좋아요한 기사입니다.'


class ArticleNotLikedException(BaseCustomException):
    """좋아요하지 않은 기사"""
    status_code = status.HTTP_409_CONFLICT
    default_code = 'ARTICLE_NOT_LIKED'
    default_detail = '좋아요하지 않은 기사입니다.'


class DuplicateEmailException(BaseCustomException):
    """이메일 중복"""
    status_code = status.HTTP_409_CONFLICT
    default_code = 'USER_EMAIL_DUPLICATE'
    default_detail = '이미 사용 중인 이메일입니다.'


class DuplicateNicknameException(BaseCustomException):
    """닉네임 중복"""
    status_code = status.HTTP_409_CONFLICT
    default_code = 'USER_NICKNAME_DUPLICATE'
    default_detail = '이미 사용 중인 닉네임입니다.'


class PasswordHistoryException(BaseCustomException):
    """비밀번호 이력 중복"""
    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    default_code = 'PASSWORD_RECENTLY_USED'
    default_detail = '최근에 사용한 비밀번호는 사용할 수 없습니다.'


# ============================================================
# 유효성 검증 예외 (400)
# ============================================================

class ValidationException(BaseCustomException):
    """유효성 검증 예외"""
    status_code = status.HTTP_400_BAD_REQUEST
    default_code = 'VALIDATION_ERROR'
    default_detail = '입력값이 유효하지 않습니다.'

    def __init__(self, errors=None):
        self.validation_errors = errors or []
        super().__init__(extra_data={'errors': self.validation_errors})


class PasswordTooWeakException(ValidationException):
    """비밀번호 강도 부족"""
    default_code = 'PASSWORD_TOO_WEAK'
    default_detail = '비밀번호가 보안 요구사항을 충족하지 않습니다.'


class InvalidSearchQueryException(ValidationException):
    """검색어 유효성 오류"""
    default_code = 'INVALID_SEARCH_QUERY'
    default_detail = '검색어는 2자 이상이어야 합니다.'


class InvalidCursorException(ValidationException):
    """잘못된 커서"""
    default_code = 'INVALID_CURSOR'
    default_detail = '유효하지 않은 페이지네이션 커서입니다.'


# ============================================================
# Rate Limiting 예외 (429)
# ============================================================

class RateLimitException(BaseCustomException):
    """Rate Limit 초과"""
    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    default_code = 'RATE_LIMIT_EXCEEDED'
    default_detail = '요청 한도를 초과했습니다.'

    def __init__(self, retry_after=None, limit_type='minute'):
        extra_data = {
            'limit_type': limit_type,
            'retry_after': retry_after
        }
        super().__init__(extra_data=extra_data)


class ChatRateLimitMinuteException(RateLimitException):
    """채팅 분당 제한 초과"""
    default_code = 'CHAT_RATE_LIMIT_MINUTE'
    default_detail = '채팅 요청이 너무 많습니다. 1분 후 다시 시도해주세요.'


class ChatRateLimitDailyException(RateLimitException):
    """채팅 일일 제한 초과"""
    default_code = 'CHAT_RATE_LIMIT_DAILY'
    default_detail = '오늘의 채팅 한도를 초과했습니다. 내일 다시 시도해주세요.'


class ChatRateLimitMonthlyException(RateLimitException):
    """채팅 월간 제한 초과"""
    default_code = 'CHAT_RATE_LIMIT_MONTHLY'
    default_detail = '이번 달 채팅 한도를 초과했습니다.'


# ============================================================
# 외부 서비스 예외 (5xx)
# ============================================================

class ExternalServiceException(BaseCustomException):
    """외부 서비스 예외"""
    status_code = status.HTTP_502_BAD_GATEWAY
    default_code = 'EXTERNAL_SERVICE_ERROR'
    default_detail = '외부 서비스 오류가 발생했습니다.'


class OpenAIServiceException(ExternalServiceException):
    """OpenAI 서비스 예외"""
    default_code = 'OPENAI_SERVICE_ERROR'
    default_detail = 'AI 서비스가 일시적으로 불안정합니다.'


class OpenAIRateLimitException(OpenAIServiceException):
    """OpenAI Rate Limit"""
    default_code = 'OPENAI_RATE_LIMIT'
    default_detail = 'AI 서비스 요청 한도를 초과했습니다.'


class ElasticsearchException(ExternalServiceException):
    """Elasticsearch 예외"""
    default_code = 'ELASTICSEARCH_ERROR'
    default_detail = '검색 서비스가 일시적으로 불안정합니다.'


class KafkaException(ExternalServiceException):
    """Kafka 예외"""
    default_code = 'KAFKA_ERROR'
    default_detail = '메시지 큐 서비스가 일시적으로 불안정합니다.'


# ============================================================
# 시스템 예외 (5xx)
# ============================================================

class DatabaseException(BaseCustomException):
    """데이터베이스 예외"""
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    default_code = 'DATABASE_ERROR'
    default_detail = '데이터베이스 오류가 발생했습니다.'


class ServiceUnavailableException(BaseCustomException):
    """서비스 불가"""
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_code = 'SERVICE_UNAVAILABLE'
    default_detail = '서비스가 일시적으로 불가합니다. 잠시 후 다시 시도해주세요.'
```

### 2.2 예외 클래스 다이어그램

```
                              BaseCustomException
                                      │
            ┌─────────────────────────┼─────────────────────────┐
            │                         │                         │
   AuthenticationException    ResourceNotFoundException    BusinessLogicException
            │                         │                         │
    ┌───────┴───────┐         ┌───────┴───────┐         ┌───────┴───────┐
    │               │         │               │         │               │
InvalidCredentials TokenExpired ArticleNotFound ChatSessionNotFound ArticleAlreadyLiked
    │
AccountLockedException

            │                         │                         │
   ValidationException        RateLimitException       ExternalServiceException
            │                         │                         │
    ┌───────┴───────┐         ┌───────┴───────┐         ┌───────┴───────┐
    │               │         │               │         │               │
PasswordTooWeak InvalidCursor ChatRateLimit*   OpenAIServiceException ElasticsearchException
```

---

## 3. 전역 예외 핸들러

### 3.1 Django REST Framework 예외 핸들러

```python
# backend/core/exception_handlers.py

import logging
import traceback
from datetime import datetime

from django.core.exceptions import PermissionDenied, ObjectDoesNotExist
from django.http import Http404
from rest_framework import status
from rest_framework.exceptions import (
    APIException,
    AuthenticationFailed,
    NotAuthenticated,
    PermissionDenied as DRFPermissionDenied,
    ValidationError,
)
from rest_framework.response import Response
from rest_framework.views import exception_handler

from core.exceptions import BaseCustomException

logger = logging.getLogger('django.request')


def custom_exception_handler(exc, context):
    """전역 예외 핸들러"""

    # 요청 ID 생성 (추적용)
    request = context.get('request')
    request_id = getattr(request, 'request_id', None) or f"req_{datetime.now().strftime('%Y%m%d%H%M%S%f')}"

    # DRF 기본 핸들러 호출
    response = exception_handler(exc, context)

    # 커스텀 예외 처리
    if isinstance(exc, BaseCustomException):
        error_response = build_error_response(
            code=exc.code,
            message=str(exc.detail),
            details=exc.extra_data.get('errors', []),
            request_id=request_id
        )
        response = Response(error_response, status=exc.status_code)
        log_exception(exc, context, request_id, level='warning')

    # DRF 유효성 검증 오류
    elif isinstance(exc, ValidationError):
        error_response = build_error_response(
            code='VALIDATION_ERROR',
            message='입력값이 유효하지 않습니다.',
            details=format_validation_errors(exc.detail),
            request_id=request_id
        )
        response = Response(error_response, status=status.HTTP_400_BAD_REQUEST)
        log_exception(exc, context, request_id, level='warning')

    # DRF 인증 오류
    elif isinstance(exc, (AuthenticationFailed, NotAuthenticated)):
        error_response = build_error_response(
            code='AUTH_REQUIRED',
            message='인증이 필요합니다.',
            request_id=request_id
        )
        response = Response(error_response, status=status.HTTP_401_UNAUTHORIZED)

    # DRF 권한 오류
    elif isinstance(exc, DRFPermissionDenied):
        error_response = build_error_response(
            code='AUTH_PERMISSION_DENIED',
            message='해당 작업을 수행할 권한이 없습니다.',
            request_id=request_id
        )
        response = Response(error_response, status=status.HTTP_403_FORBIDDEN)

    # Django 404
    elif isinstance(exc, Http404):
        error_response = build_error_response(
            code='RESOURCE_NOT_FOUND',
            message='요청한 리소스를 찾을 수 없습니다.',
            request_id=request_id
        )
        response = Response(error_response, status=status.HTTP_404_NOT_FOUND)

    # Django PermissionDenied
    elif isinstance(exc, PermissionDenied):
        error_response = build_error_response(
            code='AUTH_PERMISSION_DENIED',
            message='접근이 거부되었습니다.',
            request_id=request_id
        )
        response = Response(error_response, status=status.HTTP_403_FORBIDDEN)

    # 기타 DRF APIException
    elif isinstance(exc, APIException):
        error_response = build_error_response(
            code=getattr(exc, 'default_code', 'API_ERROR'),
            message=str(exc.detail),
            request_id=request_id
        )
        response = Response(error_response, status=exc.status_code)
        log_exception(exc, context, request_id, level='warning')

    # 처리되지 않은 예외 (500)
    elif response is None:
        error_response = build_error_response(
            code='SYSTEM_INTERNAL_ERROR',
            message='서버 오류가 발생했습니다.',
            request_id=request_id
        )
        response = Response(error_response, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        log_exception(exc, context, request_id, level='error', include_traceback=True)

    # 응답에 request_id 헤더 추가
    if response:
        response['X-Request-ID'] = request_id

    return response


def build_error_response(code, message, details=None, request_id=None):
    """표준화된 에러 응답 생성"""
    response = {
        'success': False,
        'error': {
            'code': code,
            'message': message,
        },
        'meta': {
            'request_id': request_id,
            'timestamp': datetime.now().isoformat()
        }
    }

    if details:
        response['error']['details'] = details

    return response


def format_validation_errors(errors):
    """유효성 검증 오류 포맷팅"""
    formatted = []

    if isinstance(errors, dict):
        for field, messages in errors.items():
            if isinstance(messages, list):
                for msg in messages:
                    formatted.append({
                        'field': field,
                        'code': 'VALIDATION_ERROR',
                        'message': str(msg)
                    })
            else:
                formatted.append({
                    'field': field,
                    'code': 'VALIDATION_ERROR',
                    'message': str(messages)
                })
    elif isinstance(errors, list):
        for error in errors:
            formatted.append({
                'field': None,
                'code': 'VALIDATION_ERROR',
                'message': str(error)
            })
    else:
        formatted.append({
            'field': None,
            'code': 'VALIDATION_ERROR',
            'message': str(errors)
        })

    return formatted


def log_exception(exc, context, request_id, level='error', include_traceback=False):
    """예외 로깅"""
    request = context.get('request')
    view = context.get('view')

    log_data = {
        'request_id': request_id,
        'exception_type': type(exc).__name__,
        'exception_message': str(exc),
        'path': request.path if request else None,
        'method': request.method if request else None,
        'user': str(request.user) if request and hasattr(request, 'user') else None,
        'view': view.__class__.__name__ if view else None,
    }

    log_message = f"[{request_id}] {type(exc).__name__}: {str(exc)}"

    if include_traceback:
        log_data['traceback'] = traceback.format_exc()
        log_message += f"\n{traceback.format_exc()}"

    if level == 'error':
        logger.error(log_message, extra=log_data)
    elif level == 'warning':
        logger.warning(log_message, extra=log_data)
    else:
        logger.info(log_message, extra=log_data)
```

### 3.2 설정 적용

```python
# backend/project_self/settings.py

REST_FRAMEWORK = {
    'EXCEPTION_HANDLER': 'core.exception_handlers.custom_exception_handler',
    # ... 기타 설정
}
```

---

## 4. 외부 서비스 Fallback 전략

### 4.1 Circuit Breaker 패턴

```python
# backend/core/circuit_breaker.py

import time
import threading
from enum import Enum
from functools import wraps
from typing import Callable, Type, Optional


class CircuitState(Enum):
    CLOSED = 'closed'      # 정상 동작
    OPEN = 'open'          # 장애 감지, 요청 차단
    HALF_OPEN = 'half_open'  # 복구 테스트 중


class CircuitBreakerOpen(Exception):
    """Circuit Breaker가 열린 상태"""
    pass


class CircuitBreaker:
    """Circuit Breaker 구현"""

    def __init__(
        self,
        failure_threshold: int = 5,
        recovery_timeout: int = 60,
        expected_exception: Type[Exception] = Exception,
        name: str = 'default'
    ):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.expected_exception = expected_exception
        self.name = name

        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._last_failure_time = 0
        self._lock = threading.Lock()

    @property
    def state(self) -> CircuitState:
        with self._lock:
            if self._state == CircuitState.OPEN:
                if time.time() - self._last_failure_time >= self.recovery_timeout:
                    self._state = CircuitState.HALF_OPEN
            return self._state

    def record_success(self):
        """성공 기록"""
        with self._lock:
            self._failure_count = 0
            if self._state == CircuitState.HALF_OPEN:
                self._state = CircuitState.CLOSED

    def record_failure(self):
        """실패 기록"""
        with self._lock:
            self._failure_count += 1
            self._last_failure_time = time.time()

            if self._failure_count >= self.failure_threshold:
                self._state = CircuitState.OPEN

    def __call__(self, func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            if self.state == CircuitState.OPEN:
                raise CircuitBreakerOpen(f"Circuit breaker '{self.name}' is open")

            try:
                result = func(*args, **kwargs)
                self.record_success()
                return result
            except self.expected_exception as e:
                self.record_failure()
                raise

        return wrapper


# 비동기 버전
class AsyncCircuitBreaker(CircuitBreaker):
    """비동기 Circuit Breaker"""

    def __call__(self, func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs):
            if self.state == CircuitState.OPEN:
                raise CircuitBreakerOpen(f"Circuit breaker '{self.name}' is open")

            try:
                result = await func(*args, **kwargs)
                self.record_success()
                return result
            except self.expected_exception as e:
                self.record_failure()
                raise

        return wrapper
```

### 4.2 Retry 패턴

```python
# backend/core/retry.py

import asyncio
import random
import time
from functools import wraps
from typing import Callable, Tuple, Type


def retry_with_backoff(
    retries: int = 3,
    backoff_factor: float = 1.0,
    max_backoff: float = 60.0,
    exceptions: Tuple[Type[Exception], ...] = (Exception,),
    jitter: bool = True
):
    """지수 백오프를 적용한 재시도 데코레이터"""

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_exception = None

            for attempt in range(retries + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e

                    if attempt == retries:
                        break

                    # 지수 백오프 계산
                    delay = min(backoff_factor * (2 ** attempt), max_backoff)

                    # Jitter 추가 (thundering herd 방지)
                    if jitter:
                        delay = delay * (0.5 + random.random())

                    time.sleep(delay)

            raise last_exception

        return wrapper

    return decorator


def async_retry_with_backoff(
    retries: int = 3,
    backoff_factor: float = 1.0,
    max_backoff: float = 60.0,
    exceptions: Tuple[Type[Exception], ...] = (Exception,),
    jitter: bool = True
):
    """비동기 재시도 데코레이터"""

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs):
            last_exception = None

            for attempt in range(retries + 1):
                try:
                    return await func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e

                    if attempt == retries:
                        break

                    delay = min(backoff_factor * (2 ** attempt), max_backoff)
                    if jitter:
                        delay = delay * (0.5 + random.random())

                    await asyncio.sleep(delay)

            raise last_exception

        return wrapper

    return decorator
```

### 4.3 OpenAI 서비스 Fallback

```python
# backend/chat/services/openai_service.py

import logging
from typing import AsyncGenerator, Optional

import openai
from openai import OpenAIError, RateLimitError, APIError

from core.circuit_breaker import AsyncCircuitBreaker, CircuitBreakerOpen
from core.retry import async_retry_with_backoff
from core.exceptions import OpenAIServiceException, OpenAIRateLimitException

logger = logging.getLogger(__name__)


# Circuit Breaker 인스턴스
openai_circuit_breaker = AsyncCircuitBreaker(
    failure_threshold=5,
    recovery_timeout=60,
    expected_exception=OpenAIError,
    name='openai'
)


class OpenAIService:
    """OpenAI API 서비스 with Fallback"""

    FALLBACK_RESPONSES = {
        'default': '죄송합니다. AI 서비스가 일시적으로 불안정합니다. 잠시 후 다시 시도해주세요.',
        'article_summary': '기사 요약 서비스가 일시적으로 불가합니다. 직접 기사를 읽어주세요.',
        'recommendation': '추천 서비스가 일시적으로 불가합니다. 최신 뉴스를 확인해주세요.',
        'chat': '채팅 서비스가 일시적으로 불가합니다. 잠시 후 다시 시도해주세요.'
    }

    def __init__(self, api_key: str, model: str = 'gpt-4o-mini'):
        self.client = openai.AsyncOpenAI(api_key=api_key)
        self.model = model

    @openai_circuit_breaker
    @async_retry_with_backoff(
        retries=2,
        backoff_factor=1.0,
        exceptions=(APIError,)
    )
    async def generate_stream(
        self,
        messages: list,
        max_tokens: int = 1000,
        temperature: float = 0.7
    ) -> AsyncGenerator[str, None]:
        """스트리밍 응답 생성"""
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                stream=True,
                max_tokens=max_tokens,
                temperature=temperature
            )

            async for chunk in response:
                if chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content

        except RateLimitError as e:
            logger.error(f"OpenAI Rate Limit 초과: {e}")
            raise OpenAIRateLimitException()
        except OpenAIError as e:
            logger.error(f"OpenAI API 오류: {e}")
            raise OpenAIServiceException()

    async def generate_with_fallback(
        self,
        messages: list,
        context_type: str = 'default',
        **kwargs
    ) -> AsyncGenerator[str, None]:
        """Fallback을 포함한 응답 생성"""
        try:
            async for token in self.generate_stream(messages, **kwargs):
                yield token

        except CircuitBreakerOpen:
            logger.warning("OpenAI Circuit Breaker가 열려있음, Fallback 사용")
            yield self.FALLBACK_RESPONSES.get(context_type, self.FALLBACK_RESPONSES['default'])

        except (OpenAIServiceException, OpenAIRateLimitException) as e:
            logger.warning(f"OpenAI 서비스 오류, Fallback 사용: {e}")
            yield self.FALLBACK_RESPONSES.get(context_type, self.FALLBACK_RESPONSES['default'])

    async def generate_embedding(self, text: str) -> Optional[list]:
        """임베딩 생성 with Fallback"""
        try:
            response = await self.client.embeddings.create(
                model="text-embedding-3-small",
                input=text
            )
            return response.data[0].embedding

        except OpenAIError as e:
            logger.error(f"임베딩 생성 실패: {e}")
            return None
```

### 4.4 Elasticsearch Fallback

```python
# backend/articles/services/search_service.py

import logging
from typing import List, Dict, Optional

from elasticsearch import Elasticsearch, ConnectionError, TransportError
from django.db.models import Q

from articles.models import Article
from core.circuit_breaker import CircuitBreaker, CircuitBreakerOpen
from core.exceptions import ElasticsearchException

logger = logging.getLogger(__name__)


# Circuit Breaker
es_circuit_breaker = CircuitBreaker(
    failure_threshold=3,
    recovery_timeout=30,
    expected_exception=(ConnectionError, TransportError),
    name='elasticsearch'
)


class SearchService:
    """검색 서비스 with Fallback"""

    def __init__(self, es_client: Elasticsearch):
        self.es = es_client

    @es_circuit_breaker
    def search_elasticsearch(
        self,
        query: str,
        category: Optional[str] = None,
        page: int = 1,
        per_page: int = 20
    ) -> Dict:
        """Elasticsearch 검색"""
        body = {
            'query': {
                'bool': {
                    'must': [
                        {
                            'multi_match': {
                                'query': query,
                                'fields': ['title^3', 'content', 'keywords^2'],
                                'type': 'best_fields',
                                'fuzziness': 'AUTO'
                            }
                        }
                    ]
                }
            },
            'highlight': {
                'fields': {
                    'title': {},
                    'content': {'fragment_size': 150}
                },
                'pre_tags': ['<mark>'],
                'post_tags': ['</mark>']
            },
            'from': (page - 1) * per_page,
            'size': per_page
        }

        if category:
            body['query']['bool']['filter'] = [
                {'term': {'category.slug': category}}
            ]

        result = self.es.search(index='news', body=body)

        return {
            'hits': result['hits']['hits'],
            'total': result['hits']['total']['value']
        }

    def search_postgresql_fallback(
        self,
        query: str,
        category: Optional[str] = None,
        page: int = 1,
        per_page: int = 20
    ) -> Dict:
        """PostgreSQL LIKE 검색 (Fallback)"""
        logger.info(f"PostgreSQL Fallback 검색 사용: {query}")

        queryset = Article.objects.filter(deleted_at__isnull=True)

        # 검색 조건
        queryset = queryset.filter(
            Q(title__icontains=query) |
            Q(content__icontains=query)
        )

        if category:
            queryset = queryset.filter(category__slug=category)

        total = queryset.count()
        offset = (page - 1) * per_page
        articles = queryset.order_by('-created_at')[offset:offset + per_page]

        return {
            'hits': [self._article_to_hit(a, query) for a in articles],
            'total': total,
            'fallback': True
        }

    def _article_to_hit(self, article: Article, query: str) -> Dict:
        """Article을 ES hit 형식으로 변환"""
        title_highlight = article.title.replace(query, f'<mark>{query}</mark>')
        content_highlight = ''
        if query in article.content:
            idx = article.content.find(query)
            start = max(0, idx - 50)
            end = min(len(article.content), idx + len(query) + 100)
            content_highlight = f'...{article.content[start:end]}...'
            content_highlight = content_highlight.replace(query, f'<mark>{query}</mark>')

        return {
            '_id': str(article.id),
            '_source': {
                'id': article.id,
                'title': article.title,
                'content': article.content[:200],
                'writer': article.writer,
                'created_at': article.created_at.isoformat()
            },
            'highlight': {
                'title': [title_highlight] if query in article.title else [],
                'content': [content_highlight] if content_highlight else []
            }
        }

    def search(
        self,
        query: str,
        category: Optional[str] = None,
        page: int = 1,
        per_page: int = 20
    ) -> Dict:
        """검색 with Fallback"""
        try:
            return self.search_elasticsearch(query, category, page, per_page)
        except CircuitBreakerOpen:
            logger.warning("Elasticsearch Circuit Breaker 열림, PostgreSQL Fallback 사용")
            return self.search_postgresql_fallback(query, category, page, per_page)
        except (ConnectionError, TransportError) as e:
            logger.error(f"Elasticsearch 연결 오류: {e}")
            return self.search_postgresql_fallback(query, category, page, per_page)
```

---

## 5. 프론트엔드 에러 핸들링

### 5.1 Axios 에러 인터셉터

```typescript
// frontend/src/services/api/interceptors.ts

import axios, { AxiosError, AxiosResponse } from 'axios';
import { useAuthStore } from '@/stores/auth';
import { useToastStore } from '@/stores/toast';
import { ApiErrorResponse } from '@/types/api';

// 에러 코드별 메시지 매핑
const ERROR_MESSAGES: Record<string, string> = {
  // 인증 오류
  AUTH_REQUIRED: '로그인이 필요합니다.',
  AUTH_INVALID_CREDENTIALS: '이메일 또는 비밀번호가 올바르지 않습니다.',
  AUTH_TOKEN_EXPIRED: '세션이 만료되었습니다. 다시 로그인해주세요.',
  AUTH_ACCOUNT_LOCKED: '계정이 일시적으로 잠겼습니다.',
  AUTH_PERMISSION_DENIED: '접근 권한이 없습니다.',

  // 리소스 오류
  ARTICLE_NOT_FOUND: '기사를 찾을 수 없습니다.',
  CHAT_SESSION_NOT_FOUND: '채팅 세션을 찾을 수 없습니다.',

  // 비즈니스 오류
  ARTICLE_ALREADY_LIKED: '이미 좋아요한 기사입니다.',

  // Rate Limit
  RATE_LIMIT_EXCEEDED: '요청이 너무 많습니다. 잠시 후 다시 시도해주세요.',
  CHAT_RATE_LIMIT_DAILY: '오늘의 채팅 한도를 초과했습니다.',

  // 서버 오류
  SYSTEM_INTERNAL_ERROR: '서버 오류가 발생했습니다.',
  EXTERNAL_SERVICE_ERROR: '외부 서비스 오류가 발생했습니다.',
};

export function setupResponseInterceptor(instance: AxiosInstance) {
  instance.interceptors.response.use(
    (response: AxiosResponse) => response,
    async (error: AxiosError<ApiErrorResponse>) => {
      const authStore = useAuthStore();
      const toastStore = useToastStore();

      if (!error.response) {
        // 네트워크 오류
        toastStore.showError('네트워크 연결을 확인해주세요.');
        return Promise.reject(error);
      }

      const { status, data } = error.response;
      const errorCode = data?.error?.code || 'UNKNOWN_ERROR';
      const errorMessage = data?.error?.message || ERROR_MESSAGES[errorCode] || '알 수 없는 오류가 발생했습니다.';

      switch (status) {
        case 401:
          // 토큰 만료 시 갱신 시도
          if (errorCode === 'AUTH_TOKEN_EXPIRED' && authStore.refreshToken) {
            try {
              await authStore.refreshAccessToken();
              // 원래 요청 재시도
              return instance.request(error.config!);
            } catch (refreshError) {
              authStore.logout();
              toastStore.showError('세션이 만료되었습니다. 다시 로그인해주세요.');
              window.location.href = '/login';
            }
          } else {
            toastStore.showError(errorMessage);
          }
          break;

        case 403:
          toastStore.showError(errorMessage);
          break;

        case 404:
          // 404는 조용히 처리 (컴포넌트에서 처리)
          break;

        case 409:
          toastStore.showWarning(errorMessage);
          break;

        case 422:
          toastStore.showWarning(errorMessage);
          break;

        case 423:
          // 계정 잠금
          const unlockAt = data?.error?.details?.find(d => d.code === 'UNLOCK_TIME')?.unlock_at;
          if (unlockAt) {
            const unlockTime = new Date(unlockAt);
            toastStore.showError(`계정이 잠겼습니다. ${unlockTime.toLocaleTimeString()}에 다시 시도해주세요.`);
          } else {
            toastStore.showError(errorMessage);
          }
          break;

        case 429:
          // Rate Limit
          const retryAfter = data?.error?.details?.[0]?.retry_after;
          if (retryAfter) {
            toastStore.showWarning(`${retryAfter}초 후에 다시 시도해주세요.`);
          } else {
            toastStore.showWarning(errorMessage);
          }
          break;

        case 500:
        case 502:
        case 503:
          toastStore.showError('서버 오류가 발생했습니다. 잠시 후 다시 시도해주세요.');
          break;

        default:
          toastStore.showError(errorMessage);
      }

      return Promise.reject(error);
    }
  );
}
```

### 5.2 Vue 에러 바운더리

```vue
<!-- frontend/src/components/ErrorBoundary.vue -->

<script setup lang="ts">
import { ref, onErrorCaptured } from 'vue';

interface Props {
  fallback?: string;
}

const props = withDefaults(defineProps<Props>(), {
  fallback: '오류가 발생했습니다.'
});

const error = ref<Error | null>(null);
const errorInfo = ref<string>('');

onErrorCaptured((err, instance, info) => {
  error.value = err;
  errorInfo.value = info;

  // 에러 로깅 (Sentry 등)
  console.error('Error Boundary caught:', err, info);

  // 에러 전파 중단
  return false;
});

const retry = () => {
  error.value = null;
  errorInfo.value = '';
};
</script>

<template>
  <div v-if="error" class="error-boundary">
    <div class="error-content">
      <h3>{{ props.fallback }}</h3>
      <p v-if="import.meta.env.DEV" class="error-details">
        {{ error.message }}
      </p>
      <button @click="retry" class="retry-button">
        다시 시도
      </button>
    </div>
  </div>
  <slot v-else />
</template>

<style scoped>
.error-boundary {
  padding: 2rem;
  text-align: center;
  background: #fff5f5;
  border: 1px solid #feb2b2;
  border-radius: 8px;
}

.error-content h3 {
  color: #c53030;
  margin-bottom: 1rem;
}

.error-details {
  color: #718096;
  font-size: 0.875rem;
  margin-bottom: 1rem;
}

.retry-button {
  padding: 0.5rem 1rem;
  background: #3182ce;
  color: white;
  border: none;
  border-radius: 4px;
  cursor: pointer;
}

.retry-button:hover {
  background: #2c5282;
}
</style>
```

### 5.3 SSE 에러 핸들링

```typescript
// frontend/src/services/api/sse.ts

import { ChatSSEEvent, ErrorEvent } from '@/types/chat';

interface SSEOptions {
  onEvent: (event: ChatSSEEvent) => void;
  onError: (error: Error) => void;
  onComplete: () => void;
  retryAttempts?: number;
  retryDelay?: number;
}

export class SSEClient {
  private controller: AbortController | null = null;
  private retryCount = 0;

  constructor(
    private url: string,
    private options: SSEOptions
  ) {
    this.options.retryAttempts = options.retryAttempts ?? 3;
    this.options.retryDelay = options.retryDelay ?? 1000;
  }

  async connect(body: any, headers: Record<string, string>) {
    this.controller = new AbortController();

    try {
      const response = await fetch(this.url, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Accept': 'text/event-stream',
          ...headers
        },
        body: JSON.stringify(body),
        signal: this.controller.signal
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new SSEError(
          errorData.error?.message || 'SSE 연결 실패',
          errorData.error?.code || 'SSE_ERROR',
          response.status
        );
      }

      const reader = response.body?.getReader();
      if (!reader) {
        throw new Error('Response body is not readable');
      }

      await this.processStream(reader);

    } catch (error) {
      if (error instanceof DOMException && error.name === 'AbortError') {
        // 사용자가 연결을 취소함
        return;
      }

      if (this.shouldRetry(error)) {
        await this.retry(body, headers);
      } else {
        this.options.onError(error as Error);
      }
    }
  }

  private async processStream(reader: ReadableStreamDefaultReader<Uint8Array>) {
    const decoder = new TextDecoder();
    let buffer = '';

    while (true) {
      const { done, value } = await reader.read();

      if (done) {
        this.options.onComplete();
        break;
      }

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split('\n');
      buffer = lines.pop() || '';

      let currentEventType = '';

      for (const line of lines) {
        if (line.startsWith('event: ')) {
          currentEventType = line.slice(7).trim();
        } else if (line.startsWith('data: ')) {
          try {
            const data = JSON.parse(line.slice(6));

            // 서버에서 에러 이벤트가 오면 처리
            if (currentEventType === 'error') {
              const errorEvent: ErrorEvent = {
                type: 'error',
                data: data
              };
              this.options.onEvent(errorEvent);

              // 복구 불가능한 에러면 연결 종료
              if (this.isUnrecoverableError(data.code)) {
                this.disconnect();
                this.options.onError(new SSEError(data.message, data.code));
                return;
              }
            } else {
              this.options.onEvent({ type: currentEventType, data } as ChatSSEEvent);
            }
          } catch (e) {
            // JSON 파싱 실패 무시
          }
        }
      }
    }
  }

  private shouldRetry(error: any): boolean {
    // Rate Limit이나 인증 오류는 재시도하지 않음
    if (error instanceof SSEError) {
      const noRetryErrors = [
        'CHAT_RATE_LIMIT_MINUTE',
        'CHAT_RATE_LIMIT_DAILY',
        'AUTH_REQUIRED',
        'AUTH_TOKEN_EXPIRED'
      ];
      if (noRetryErrors.includes(error.code)) {
        return false;
      }
    }

    return this.retryCount < (this.options.retryAttempts ?? 3);
  }

  private isUnrecoverableError(code: string): boolean {
    const unrecoverableErrors = [
      'CHAT_RATE_LIMIT_DAILY',
      'CHAT_RATE_LIMIT_MONTHLY',
      'AUTH_REQUIRED'
    ];
    return unrecoverableErrors.includes(code);
  }

  private async retry(body: any, headers: Record<string, string>) {
    this.retryCount++;
    const delay = (this.options.retryDelay ?? 1000) * Math.pow(2, this.retryCount - 1);

    console.log(`SSE 재연결 시도 (${this.retryCount}/${this.options.retryAttempts}), ${delay}ms 후...`);

    await new Promise(resolve => setTimeout(resolve, delay));
    await this.connect(body, headers);
  }

  disconnect() {
    if (this.controller) {
      this.controller.abort();
      this.controller = null;
    }
    this.retryCount = 0;
  }
}


class SSEError extends Error {
  constructor(
    message: string,
    public code: string,
    public statusCode?: number
  ) {
    super(message);
    this.name = 'SSEError';
  }
}
```

---

## 6. 로깅 및 모니터링

### 6.1 로깅 설정

```python
# backend/project_self/settings.py

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '[{asctime}] [{levelname}] [{name}] [{request_id}] {message}',
            'style': '{',
        },
        'json': {
            '()': 'pythonjsonlogger.jsonlogger.JsonFormatter',
            'format': '%(asctime)s %(levelname)s %(name)s %(request_id)s %(message)s',
        },
    },
    'filters': {
        'request_id': {
            '()': 'core.logging.RequestIdFilter',
        },
    },
    'handlers': {
        'console': {
            'level': 'INFO',
            'class': 'logging.StreamHandler',
            'formatter': 'verbose',
            'filters': ['request_id'],
        },
        'file': {
            'level': 'WARNING',
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': 'logs/error.log',
            'maxBytes': 10 * 1024 * 1024,  # 10MB
            'backupCount': 5,
            'formatter': 'json',
            'filters': ['request_id'],
        },
        'error_file': {
            'level': 'ERROR',
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': 'logs/critical.log',
            'maxBytes': 10 * 1024 * 1024,
            'backupCount': 10,
            'formatter': 'json',
            'filters': ['request_id'],
        },
    },
    'loggers': {
        'django': {
            'handlers': ['console', 'file'],
            'level': 'INFO',
            'propagate': True,
        },
        'django.request': {
            'handlers': ['console', 'error_file'],
            'level': 'WARNING',
            'propagate': False,
        },
        'core': {
            'handlers': ['console', 'file'],
            'level': 'INFO',
            'propagate': False,
        },
        'articles': {
            'handlers': ['console', 'file'],
            'level': 'INFO',
            'propagate': False,
        },
        'chat': {
            'handlers': ['console', 'file'],
            'level': 'INFO',
            'propagate': False,
        },
    },
}
```

### 6.2 Request ID 미들웨어

```python
# backend/core/middleware.py

import uuid


class RequestIdMiddleware:
    """Request ID 추가 미들웨어"""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Request ID 생성 또는 헤더에서 가져오기
        request_id = request.headers.get('X-Request-ID')
        if not request_id:
            request_id = f"req_{uuid.uuid4().hex[:16]}"

        request.request_id = request_id

        response = self.get_response(request)
        response['X-Request-ID'] = request_id

        return response
```

### 6.3 에러 알림 설정

```python
# backend/core/notifications.py

import logging
from django.conf import settings

logger = logging.getLogger(__name__)


class ErrorNotifier:
    """에러 알림 서비스"""

    @staticmethod
    def notify_critical(error: Exception, context: dict):
        """Critical 에러 알림 (Slack, Email 등)"""
        if not settings.DEBUG:
            # Slack 웹훅으로 알림
            # Sentry에 에러 전송
            # 관리자 이메일 발송
            pass

    @staticmethod
    def notify_rate_limit_abuse(user_id: int, endpoint: str, count: int):
        """Rate Limit 남용 알림"""
        logger.warning(
            f"Rate Limit 남용 감지: user={user_id}, endpoint={endpoint}, count={count}"
        )

    @staticmethod
    def notify_external_service_down(service_name: str, error: str):
        """외부 서비스 장애 알림"""
        logger.error(
            f"외부 서비스 장애: service={service_name}, error={error}"
        )
```

---

## 7. 에러 코드 전체 목록

### 7.1 인증 에러 (AUTH_*)

| 코드 | HTTP | 설명 | 사용자 메시지 |
|------|------|------|--------------|
| AUTH_REQUIRED | 401 | 인증 필요 | 로그인이 필요합니다. |
| AUTH_INVALID_CREDENTIALS | 401 | 인증 정보 불일치 | 이메일 또는 비밀번호가 올바르지 않습니다. |
| AUTH_TOKEN_EXPIRED | 401 | Access Token 만료 | 세션이 만료되었습니다. 다시 로그인해주세요. |
| AUTH_TOKEN_INVALID | 401 | 유효하지 않은 토큰 | 유효하지 않은 인증 토큰입니다. |
| AUTH_REFRESH_EXPIRED | 401 | Refresh Token 만료 | 세션이 만료되었습니다. 다시 로그인해주세요. |
| AUTH_ACCOUNT_LOCKED | 423 | 계정 잠금 | 계정이 일시적으로 잠겼습니다. |
| AUTH_EMAIL_NOT_VERIFIED | 403 | 이메일 미인증 | 이메일 인증이 필요합니다. |
| AUTH_PERMISSION_DENIED | 403 | 권한 부족 | 해당 작업을 수행할 권한이 없습니다. |

### 7.2 기사 에러 (ARTICLE_*)

| 코드 | HTTP | 설명 | 사용자 메시지 |
|------|------|------|--------------|
| ARTICLE_NOT_FOUND | 404 | 기사 없음 | 기사를 찾을 수 없습니다. |
| ARTICLE_DELETED | 410 | 삭제된 기사 | 삭제된 기사입니다. |
| ARTICLE_ALREADY_LIKED | 409 | 이미 좋아요함 | 이미 좋아요한 기사입니다. |
| ARTICLE_NOT_LIKED | 409 | 좋아요 안함 | 좋아요하지 않은 기사입니다. |

### 7.3 채팅 에러 (CHAT_*)

| 코드 | HTTP | 설명 | 사용자 메시지 |
|------|------|------|--------------|
| CHAT_SESSION_NOT_FOUND | 404 | 세션 없음 | 채팅 세션을 찾을 수 없습니다. |
| CHAT_RATE_LIMIT_MINUTE | 429 | 분당 제한 초과 | 채팅 요청이 너무 많습니다. 잠시 후 다시 시도해주세요. |
| CHAT_RATE_LIMIT_DAILY | 429 | 일일 제한 초과 | 오늘의 채팅 한도를 초과했습니다. |
| CHAT_RATE_LIMIT_MONTHLY | 429 | 월간 제한 초과 | 이번 달 채팅 한도를 초과했습니다. |
| CHAT_CONTEXT_TOO_LONG | 400 | 컨텍스트 초과 | 대화 내용이 너무 깁니다. 새 세션을 시작해주세요. |

### 7.4 사용자 에러 (USER_*)

| 코드 | HTTP | 설명 | 사용자 메시지 |
|------|------|------|--------------|
| USER_NOT_FOUND | 404 | 사용자 없음 | 사용자를 찾을 수 없습니다. |
| USER_EMAIL_DUPLICATE | 409 | 이메일 중복 | 이미 사용 중인 이메일입니다. |
| USER_NICKNAME_DUPLICATE | 409 | 닉네임 중복 | 이미 사용 중인 닉네임입니다. |

### 7.5 유효성 검증 에러 (VALIDATION_*)

| 코드 | HTTP | 설명 | 사용자 메시지 |
|------|------|------|--------------|
| VALIDATION_ERROR | 400 | 일반 유효성 오류 | 입력값이 유효하지 않습니다. |
| VALIDATION_REQUIRED | 400 | 필수 필드 누락 | {field}은(는) 필수 항목입니다. |
| VALIDATION_MIN_LENGTH | 400 | 최소 길이 미달 | {field}은(는) 최소 {min}자 이상이어야 합니다. |
| VALIDATION_MAX_LENGTH | 400 | 최대 길이 초과 | {field}은(는) 최대 {max}자까지 가능합니다. |
| VALIDATION_INVALID_FORMAT | 400 | 형식 불일치 | 올바른 형식이 아닙니다. |
| PASSWORD_TOO_WEAK | 400 | 비밀번호 약함 | 비밀번호가 보안 요구사항을 충족하지 않습니다. |
| PASSWORD_RECENTLY_USED | 422 | 최근 사용 비밀번호 | 최근에 사용한 비밀번호는 사용할 수 없습니다. |

### 7.6 시스템 에러 (SYSTEM_*)

| 코드 | HTTP | 설명 | 사용자 메시지 |
|------|------|------|--------------|
| SYSTEM_INTERNAL_ERROR | 500 | 내부 서버 오류 | 서버 오류가 발생했습니다. |
| SYSTEM_DATABASE_ERROR | 500 | 데이터베이스 오류 | 서버 오류가 발생했습니다. |
| SYSTEM_RATE_LIMIT_EXCEEDED | 429 | 전역 Rate Limit | 요청이 너무 많습니다. 잠시 후 다시 시도해주세요. |
| SYSTEM_SERVICE_UNAVAILABLE | 503 | 서비스 불가 | 서비스가 일시적으로 불가합니다. |

### 7.7 외부 서비스 에러 (EXTERNAL_*)

| 코드 | HTTP | 설명 | 사용자 메시지 |
|------|------|------|--------------|
| EXTERNAL_SERVICE_ERROR | 502 | 외부 서비스 오류 | 외부 서비스 오류가 발생했습니다. |
| OPENAI_SERVICE_ERROR | 502 | OpenAI 오류 | AI 서비스가 일시적으로 불안정합니다. |
| OPENAI_RATE_LIMIT | 502 | OpenAI Rate Limit | AI 서비스 요청 한도를 초과했습니다. |
| ELASTICSEARCH_ERROR | 502 | ES 오류 | 검색 서비스가 일시적으로 불안정합니다. |

---

## 8. 문서 버전 이력

| 버전 | 날짜 | 변경 내용 |
|------|------|----------|
| v1.0.0 | 2026-02-06 | 초기 문서 작성 |
