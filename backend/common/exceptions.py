"""
커스텀 예외 클래스 계층 구조

06_ERROR_HANDLING.md에 정의된 예외 처리 체계를 구현합니다.
모든 커스텀 예외는 BaseCustomException을 상속하며,
DRF의 APIException과 호환됩니다.
"""

from rest_framework import status
from rest_framework.exceptions import APIException


# ============================================================
# 기본 예외 클래스
# ============================================================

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
    """잘못된 인증 정보 (이메일/비밀번호 불일치)"""

    default_code = 'AUTH_INVALID_CREDENTIALS'
    default_detail = '이메일 또는 비밀번호가 올바르지 않습니다.'

    def __init__(self, remaining_attempts=None):
        extra_data = {}
        if remaining_attempts is not None:
            extra_data['remaining_attempts'] = remaining_attempts
        super().__init__(extra_data=extra_data)


class TokenExpiredException(AuthenticationException):
    """Access Token 만료"""

    default_code = 'AUTH_TOKEN_EXPIRED'
    default_detail = '인증 토큰이 만료되었습니다. 다시 로그인해주세요.'


class TokenInvalidException(AuthenticationException):
    """유효하지 않은 토큰"""

    default_code = 'AUTH_TOKEN_INVALID'
    default_detail = '유효하지 않은 인증 토큰입니다.'


class AccountLockedException(BaseCustomException):
    """계정 잠금 상태 (로그인 시도 횟수 초과 등)"""

    status_code = status.HTTP_423_LOCKED
    default_code = 'AUTH_ACCOUNT_LOCKED'
    default_detail = '계정이 일시적으로 잠겼습니다.'

    def __init__(self, unlock_at=None):
        extra_data = {}
        if unlock_at:
            extra_data['unlock_at'] = unlock_at.isoformat()
        super().__init__(extra_data=extra_data)


class PermissionDeniedException(BaseCustomException):
    """권한 부족 (접근 권한이 없는 리소스에 접근 시도)"""

    status_code = status.HTTP_403_FORBIDDEN
    default_code = 'AUTH_PERMISSION_DENIED'
    default_detail = '해당 작업을 수행할 권한이 없습니다.'


class EmailNotVerifiedException(BaseCustomException):
    """이메일 미인증 상태"""

    status_code = status.HTTP_403_FORBIDDEN
    default_code = 'AUTH_EMAIL_NOT_VERIFIED'
    default_detail = '이메일 인증이 필요합니다.'


# ============================================================
# 리소스 관련 예외 (4xx)
# ============================================================

class ResourceNotFoundException(BaseCustomException):
    """요청한 리소스를 찾을 수 없음"""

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
    """기사를 찾을 수 없음"""

    default_code = 'ARTICLE_NOT_FOUND'

    def __init__(self, article_id=None):
        super().__init__(resource_type='기사', resource_id=article_id)


class ArticleDeletedException(BaseCustomException):
    """삭제된 기사에 접근 시도"""

    status_code = status.HTTP_410_GONE
    default_code = 'ARTICLE_DELETED'
    default_detail = '삭제된 기사입니다.'


class ChatSessionNotFoundException(ResourceNotFoundException):
    """채팅 세션을 찾을 수 없음"""

    default_code = 'CHAT_SESSION_NOT_FOUND'

    def __init__(self, session_id=None):
        super().__init__(resource_type='채팅 세션', resource_id=session_id)


class UserNotFoundException(ResourceNotFoundException):
    """사용자를 찾을 수 없음"""

    default_code = 'USER_NOT_FOUND'

    def __init__(self, user_id=None):
        super().__init__(resource_type='사용자', resource_id=user_id)


# ============================================================
# 비즈니스 로직 예외 (4xx)
# ============================================================

class BusinessLogicException(BaseCustomException):
    """비즈니스 로직 위반 기본 예외"""

    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    default_code = 'BUSINESS_LOGIC_ERROR'
    default_detail = '요청을 처리할 수 없습니다.'


class ArticleAlreadyLikedException(BaseCustomException):
    """이미 좋아요한 기사에 중복 좋아요 시도"""

    status_code = status.HTTP_409_CONFLICT
    default_code = 'ARTICLE_ALREADY_LIKED'
    default_detail = '이미 좋아요한 기사입니다.'


class ArticleNotLikedException(BaseCustomException):
    """좋아요하지 않은 기사의 좋아요 취소 시도"""

    status_code = status.HTTP_409_CONFLICT
    default_code = 'ARTICLE_NOT_LIKED'
    default_detail = '좋아요하지 않은 기사입니다.'


class DuplicateEmailException(BaseCustomException):
    """이메일 중복 (회원가입 시)"""

    status_code = status.HTTP_409_CONFLICT
    default_code = 'USER_EMAIL_DUPLICATE'
    default_detail = '이미 사용 중인 이메일입니다.'


class DuplicateNicknameException(BaseCustomException):
    """닉네임 중복 (회원가입 시)"""

    status_code = status.HTTP_409_CONFLICT
    default_code = 'USER_NICKNAME_DUPLICATE'
    default_detail = '이미 사용 중인 닉네임입니다.'


class PasswordHistoryException(BaseCustomException):
    """최근에 사용한 비밀번호로 변경 시도"""

    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    default_code = 'PASSWORD_RECENTLY_USED'
    default_detail = '최근에 사용한 비밀번호는 사용할 수 없습니다.'


# ============================================================
# 유효성 검증 예외 (400)
# ============================================================

class ValidationException(BaseCustomException):
    """유효성 검증 실패 기본 예외"""

    status_code = status.HTTP_400_BAD_REQUEST
    default_code = 'VALIDATION_ERROR'
    default_detail = '입력값이 유효하지 않습니다.'

    def __init__(self, errors=None):
        self.validation_errors = errors or []
        super().__init__(extra_data={'errors': self.validation_errors})


class PasswordTooWeakException(ValidationException):
    """비밀번호 보안 요구사항 미충족"""

    default_code = 'PASSWORD_TOO_WEAK'
    default_detail = '비밀번호가 보안 요구사항을 충족하지 않습니다.'


class InvalidSearchQueryException(ValidationException):
    """검색어 유효성 오류 (최소 2자 미만 등)"""

    default_code = 'INVALID_SEARCH_QUERY'
    default_detail = '검색어는 2자 이상이어야 합니다.'


class InvalidCursorException(ValidationException):
    """잘못된 페이지네이션 커서"""

    default_code = 'INVALID_CURSOR'
    default_detail = '유효하지 않은 페이지네이션 커서입니다.'


# ============================================================
# Rate Limiting 예외 (429)
# ============================================================

class RateLimitException(BaseCustomException):
    """Rate Limit 초과 기본 예외"""

    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    default_code = 'RATE_LIMIT_EXCEEDED'
    default_detail = '요청 한도를 초과했습니다.'

    def __init__(self, retry_after=None, limit_type='minute'):
        extra_data = {
            'limit_type': limit_type,
            'retry_after': retry_after,
        }
        super().__init__(extra_data=extra_data)


class ChatRateLimitMinuteException(RateLimitException):
    """채팅 분당 요청 제한 초과"""

    default_code = 'CHAT_RATE_LIMIT_MINUTE'
    default_detail = '채팅 요청이 너무 많습니다. 1분 후 다시 시도해주세요.'


class ChatRateLimitDailyException(RateLimitException):
    """채팅 일일 요청 제한 초과"""

    default_code = 'CHAT_RATE_LIMIT_DAILY'
    default_detail = '오늘의 채팅 한도를 초과했습니다. 내일 다시 시도해주세요.'


class ChatRateLimitMonthlyException(RateLimitException):
    """채팅 월간 요청 제한 초과"""

    default_code = 'CHAT_RATE_LIMIT_MONTHLY'
    default_detail = '이번 달 채팅 한도를 초과했습니다.'


# ============================================================
# 외부 서비스 예외 (5xx)
# ============================================================

class ExternalServiceException(BaseCustomException):
    """외부 서비스 호출 실패 기본 예외"""

    status_code = status.HTTP_502_BAD_GATEWAY
    default_code = 'EXTERNAL_SERVICE_ERROR'
    default_detail = '외부 서비스 오류가 발생했습니다.'


class LLMServiceException(ExternalServiceException):
    """LLM API 서비스 공통 오류 (OpenAI / Gemini)"""

    default_code = 'LLM_SERVICE_ERROR'
    default_detail = 'AI 서비스가 일시적으로 불안정합니다.'


class OpenAIServiceException(LLMServiceException):
    """OpenAI API 서비스 오류"""

    default_code = 'OPENAI_SERVICE_ERROR'


class OpenAIRateLimitException(OpenAIServiceException):
    """OpenAI API Rate Limit 초과"""

    default_code = 'OPENAI_RATE_LIMIT'
    default_detail = 'AI 서비스 요청 한도를 초과했습니다.'


class GeminiServiceException(LLMServiceException):
    """Google Gemini API 서비스 오류"""

    default_code = 'GEMINI_SERVICE_ERROR'


class GeminiRateLimitException(GeminiServiceException):
    """Gemini API Rate Limit 초과"""

    default_code = 'GEMINI_RATE_LIMIT'
    default_detail = 'AI 서비스 요청 한도를 초과했습니다.'


class ElasticsearchException(ExternalServiceException):
    """Elasticsearch 서비스 오류"""

    default_code = 'ELASTICSEARCH_ERROR'
    default_detail = '검색 서비스가 일시적으로 불안정합니다.'


class KafkaException(ExternalServiceException):
    """Kafka 메시지 큐 서비스 오류"""

    default_code = 'KAFKA_ERROR'
    default_detail = '메시지 큐 서비스가 일시적으로 불안정합니다.'


# ============================================================
# 시스템 예외 (5xx)
# ============================================================

class DatabaseException(BaseCustomException):
    """데이터베이스 연결/쿼리 오류"""

    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    default_code = 'DATABASE_ERROR'
    default_detail = '데이터베이스 오류가 발생했습니다.'


class ServiceUnavailableException(BaseCustomException):
    """서비스 일시적 불가 (유지보수, 과부하 등)"""

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_code = 'SERVICE_UNAVAILABLE'
    default_detail = '서비스가 일시적으로 불가합니다. 잠시 후 다시 시도해주세요.'
