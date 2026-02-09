"""커스텀 예외 클래스 단위 테스트"""

from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from rest_framework import status

from common.exceptions import (
    AccountLockedException,
    ArticleDeletedException,
    ArticleNotFoundException,
    BaseCustomException,
    BusinessLogicException,
    ChatRateLimitDailyException,
    ChatRateLimitMinuteException,
    DatabaseException,
    DuplicateEmailException,
    ElasticsearchException,
    InvalidCredentialsException,
    InvalidSearchQueryException,
    OpenAIServiceException,
    PermissionDeniedException,
    RateLimitException,
    ResourceNotFoundException,
    ServiceUnavailableException,
    TokenExpiredException,
    TokenInvalidException,
    ValidationException,
)


class BaseCustomExceptionTest(TestCase):
    """BaseCustomException 기본 동작 검증"""

    def test_기본_상태_코드_500(self):
        """기본 상태 코드가 500이다"""
        exc = BaseCustomException()
        self.assertEqual(exc.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)

    def test_기본_에러_코드(self):
        """기본 에러 코드가 SYSTEM_INTERNAL_ERROR이다"""
        exc = BaseCustomException()
        self.assertEqual(exc.code, "SYSTEM_INTERNAL_ERROR")

    def test_기본_메시지(self):
        """기본 에러 메시지가 설정된다"""
        exc = BaseCustomException()
        self.assertEqual(str(exc.detail), "서버 오류가 발생했습니다.")

    def test_커스텀_메시지(self):
        """커스텀 메시지를 전달할 수 있다"""
        exc = BaseCustomException(detail="커스텀 메시지")
        self.assertEqual(str(exc.detail), "커스텀 메시지")

    def test_extra_data_기본값(self):
        """extra_data 기본값은 빈 딕셔너리이다"""
        exc = BaseCustomException()
        self.assertEqual(exc.extra_data, {})

    def test_extra_data_전달(self):
        """extra_data를 전달할 수 있다"""
        exc = BaseCustomException(extra_data={"key": "value"})
        self.assertEqual(exc.extra_data, {"key": "value"})


class AuthExceptionTest(TestCase):
    """인증 관련 예외 검증"""

    def test_InvalidCredentials_상태코드_401(self):
        exc = InvalidCredentialsException()
        self.assertEqual(exc.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(exc.code, "AUTH_INVALID_CREDENTIALS")

    def test_InvalidCredentials_남은_횟수(self):
        """remaining_attempts가 extra_data에 포함된다"""
        exc = InvalidCredentialsException(remaining_attempts=3)
        self.assertEqual(exc.extra_data["remaining_attempts"], 3)

    def test_InvalidCredentials_남은_횟수_없음(self):
        """remaining_attempts가 없으면 extra_data에 포함되지 않는다"""
        exc = InvalidCredentialsException()
        self.assertNotIn("remaining_attempts", exc.extra_data)

    def test_TokenExpired_상태코드_401(self):
        exc = TokenExpiredException()
        self.assertEqual(exc.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(exc.code, "AUTH_TOKEN_EXPIRED")

    def test_TokenInvalid_상태코드_401(self):
        exc = TokenInvalidException()
        self.assertEqual(exc.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(exc.code, "AUTH_TOKEN_INVALID")

    def test_AccountLocked_상태코드_423(self):
        exc = AccountLockedException()
        self.assertEqual(exc.status_code, 423)
        self.assertEqual(exc.code, "AUTH_ACCOUNT_LOCKED")

    def test_AccountLocked_unlock_at(self):
        """unlock_at이 ISO 형식으로 extra_data에 포함된다"""
        unlock_time = timezone.now() + timedelta(minutes=5)
        exc = AccountLockedException(unlock_at=unlock_time)
        self.assertEqual(exc.extra_data["unlock_at"], unlock_time.isoformat())

    def test_PermissionDenied_상태코드_403(self):
        exc = PermissionDeniedException()
        self.assertEqual(exc.status_code, status.HTTP_403_FORBIDDEN)


class ResourceExceptionTest(TestCase):
    """리소스 관련 예외 검증"""

    def test_ResourceNotFound_기본_메시지(self):
        exc = ResourceNotFoundException()
        self.assertEqual(exc.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(str(exc.detail), "요청한 리소스를 찾을 수 없습니다.")

    def test_ResourceNotFound_커스텀_메시지(self):
        """resource_type과 resource_id로 상세 메시지를 생성한다"""
        exc = ResourceNotFoundException(resource_type="사용자", resource_id=42)
        self.assertIn("사용자", str(exc.detail))
        self.assertIn("42", str(exc.detail))

    def test_ArticleNotFound_메시지(self):
        exc = ArticleNotFoundException(article_id=99)
        self.assertEqual(exc.code, "ARTICLE_NOT_FOUND")
        self.assertIn("기사", str(exc.detail))
        self.assertIn("99", str(exc.detail))

    def test_ArticleDeleted_상태코드_410(self):
        exc = ArticleDeletedException()
        self.assertEqual(exc.status_code, status.HTTP_410_GONE)
        self.assertEqual(exc.code, "ARTICLE_DELETED")


class BusinessLogicExceptionTest(TestCase):
    """비즈니스 로직 예외 검증"""

    def test_BusinessLogic_상태코드_422(self):
        exc = BusinessLogicException()
        self.assertEqual(exc.status_code, 422)

    def test_DuplicateEmail_상태코드_409(self):
        exc = DuplicateEmailException()
        self.assertEqual(exc.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(exc.code, "USER_EMAIL_DUPLICATE")


class ValidationExceptionTest(TestCase):
    """유효성 검증 예외 검증"""

    def test_Validation_상태코드_400(self):
        exc = ValidationException()
        self.assertEqual(exc.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(exc.code, "VALIDATION_ERROR")

    def test_Validation_errors_전달(self):
        """validation_errors가 extra_data.errors에 포함된다"""
        errors = [{"field": "email", "message": "필수 항목입니다."}]
        exc = ValidationException(errors=errors)
        self.assertEqual(exc.extra_data["errors"], errors)
        self.assertEqual(exc.validation_errors, errors)

    def test_InvalidSearchQuery_코드(self):
        exc = InvalidSearchQueryException()
        self.assertEqual(exc.code, "INVALID_SEARCH_QUERY")


class RateLimitExceptionTest(TestCase):
    """Rate Limit 예외 검증"""

    def test_RateLimit_상태코드_429(self):
        exc = RateLimitException()
        self.assertEqual(exc.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_RateLimit_retry_after(self):
        """retry_after와 limit_type이 extra_data에 포함된다"""
        exc = RateLimitException(retry_after=60, limit_type="minute")
        self.assertEqual(exc.extra_data["retry_after"], 60)
        self.assertEqual(exc.extra_data["limit_type"], "minute")

    def test_ChatRateLimitMinute_코드(self):
        exc = ChatRateLimitMinuteException()
        self.assertEqual(exc.code, "CHAT_RATE_LIMIT_MINUTE")

    def test_ChatRateLimitDaily_코드(self):
        exc = ChatRateLimitDailyException()
        self.assertEqual(exc.code, "CHAT_RATE_LIMIT_DAILY")


class ExternalServiceExceptionTest(TestCase):
    """외부 서비스 예외 검증"""

    def test_OpenAI_상태코드_502(self):
        exc = OpenAIServiceException()
        self.assertEqual(exc.status_code, status.HTTP_502_BAD_GATEWAY)
        self.assertEqual(exc.code, "OPENAI_SERVICE_ERROR")

    def test_Elasticsearch_상태코드_502(self):
        exc = ElasticsearchException()
        self.assertEqual(exc.status_code, status.HTTP_502_BAD_GATEWAY)
        self.assertEqual(exc.code, "ELASTICSEARCH_ERROR")

    def test_Database_상태코드_500(self):
        exc = DatabaseException()
        self.assertEqual(exc.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)

    def test_ServiceUnavailable_상태코드_503(self):
        exc = ServiceUnavailableException()
        self.assertEqual(exc.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
