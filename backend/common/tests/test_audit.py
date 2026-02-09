"""감사 로깅 테스트

AuditLog 모델, 미들웨어, create_audit_log 유틸리티를 테스트한다.
DB 트리거는 PostgreSQL에서만 동작하므로 애플리케이션 레벨 감사만 테스트한다.
"""

from django.test import TestCase, RequestFactory

from accounts.factories import UserFactory
from common.middleware.audit import (
    AuditMiddleware,
    create_audit_log,
    get_audit_ip,
    get_audit_user,
    get_audit_user_agent,
)
from common.models import AuditLog


# ============================================================
# AuditLog 모델 테스트
# ============================================================


class AuditLogModelTest(TestCase):
    """AuditLog 모델 테스트"""

    def test_INSERT_감사_로그_생성(self):
        """INSERT 액션 감사 로그를 생성한다"""
        log = AuditLog.objects.create(
            table_name="mynews_article",
            record_id=1,
            action="INSERT",
            new_data={"title": "테스트 기사"},
        )
        self.assertEqual(log.table_name, "mynews_article")
        self.assertEqual(log.action, "INSERT")
        self.assertIsNone(log.old_data)
        self.assertEqual(log.new_data["title"], "테스트 기사")

    def test_UPDATE_감사_로그_생성(self):
        """UPDATE 액션에 old_data, new_data가 모두 저장된다"""
        log = AuditLog.objects.create(
            table_name="mynews_article",
            record_id=1,
            action="UPDATE",
            old_data={"title": "이전 제목"},
            new_data={"title": "새 제목"},
        )
        self.assertEqual(log.old_data["title"], "이전 제목")
        self.assertEqual(log.new_data["title"], "새 제목")

    def test_DELETE_감사_로그_생성(self):
        """DELETE 액션에 old_data만 저장된다"""
        log = AuditLog.objects.create(
            table_name="mynews_article",
            record_id=1,
            action="DELETE",
            old_data={"title": "삭제된 기사"},
        )
        self.assertIsNotNone(log.old_data)
        self.assertIsNone(log.new_data)

    def test_사용자_연결(self):
        """감사 로그에 사용자를 연결할 수 있다"""
        user = UserFactory()
        log = AuditLog.objects.create(
            table_name="mynews_article",
            record_id=1,
            action="INSERT",
            user=user,
        )
        self.assertEqual(log.user, user)

    def test_IP_주소_저장(self):
        """IP 주소가 저장된다"""
        log = AuditLog.objects.create(
            table_name="mynews_article",
            record_id=1,
            action="INSERT",
            ip_address="192.168.1.100",
        )
        self.assertEqual(log.ip_address, "192.168.1.100")

    def test_str_표현(self):
        """__str__은 액션, 테이블, 레코드 ID를 포함한다"""
        log = AuditLog.objects.create(
            table_name="mynews_article",
            record_id=42,
            action="UPDATE",
        )
        s = str(log)
        self.assertIn("UPDATE", s)
        self.assertIn("mynews_article", s)
        self.assertIn("42", s)

    def test_ordering(self):
        """기본 정렬은 생성시각 역순이다"""
        AuditLog.objects.create(table_name="t", record_id=1, action="INSERT")
        AuditLog.objects.create(table_name="t", record_id=2, action="INSERT")
        logs = list(AuditLog.objects.all())
        self.assertEqual(logs[0].record_id, 2)


# ============================================================
# AuditMiddleware 테스트
# ============================================================


class AuditMiddlewareTest(TestCase):
    """감사 로깅 미들웨어 테스트"""

    def setUp(self):
        self.factory = RequestFactory()
        self.middleware = AuditMiddleware(get_response=lambda r: None)

    def tearDown(self):
        """테스트 후 스레드 로컬 정리 (테스트 격리 보장)"""
        from common.middleware.audit import _audit_context
        _audit_context.user = None
        _audit_context.ip_address = None
        _audit_context.user_agent = ""

    def test_인증된_사용자_저장(self):
        """인증된 사용자가 스레드 로컬에 저장된다"""
        user = UserFactory()
        request = self.factory.get("/")
        request.user = user

        self.middleware.process_request(request)

        self.assertEqual(get_audit_user(), user)

    def test_익명_사용자는_None(self):
        """익명 사용자는 None으로 저장된다"""
        from django.contrib.auth.models import AnonymousUser

        request = self.factory.get("/")
        request.user = AnonymousUser()

        self.middleware.process_request(request)

        self.assertIsNone(get_audit_user())

    def test_IP_추출_직접(self):
        """REMOTE_ADDR에서 IP를 추출한다"""
        request = self.factory.get("/", REMOTE_ADDR="10.0.0.1")
        request.user = UserFactory()

        self.middleware.process_request(request)

        self.assertEqual(get_audit_ip(), "10.0.0.1")

    def test_IP_추출_프록시(self):
        """X-Forwarded-For 헤더에서 첫 번째 IP를 추출한다"""
        request = self.factory.get(
            "/", REMOTE_ADDR="10.0.0.1",
            HTTP_X_FORWARDED_FOR="203.0.113.50, 70.41.3.18",
        )
        request.user = UserFactory()

        self.middleware.process_request(request)

        self.assertEqual(get_audit_ip(), "203.0.113.50")

    def test_User_Agent_저장(self):
        """User-Agent가 저장된다"""
        request = self.factory.get(
            "/", HTTP_USER_AGENT="TestBrowser/1.0",
        )
        request.user = UserFactory()

        self.middleware.process_request(request)

        self.assertEqual(get_audit_user_agent(), "TestBrowser/1.0")

    def test_응답_후_컨텍스트_정리(self):
        """process_response 후 스레드 로컬이 정리된다"""
        user = UserFactory()
        request = self.factory.get("/")
        request.user = user

        self.middleware.process_request(request)
        self.assertIsNotNone(get_audit_user())

        self.middleware.process_response(request, None)
        self.assertIsNone(get_audit_user())


# ============================================================
# create_audit_log 유틸리티 테스트
# ============================================================


class CreateAuditLogTest(TestCase):
    """create_audit_log 유틸리티 테스트"""

    def test_기본_감사_로그_생성(self):
        """create_audit_log로 감사 로그가 생성된다"""
        create_audit_log(
            table_name="mynews_article",
            record_id=1,
            action="INSERT",
            new_data={"title": "테스트"},
        )
        self.assertEqual(AuditLog.objects.count(), 1)
        log = AuditLog.objects.first()
        self.assertEqual(log.action, "INSERT")

    def test_미들웨어_컨텍스트_반영(self):
        """미들웨어에서 설정한 사용자가 감사 로그에 반영된다"""
        user = UserFactory()
        request = RequestFactory().get("/", REMOTE_ADDR="1.2.3.4")
        request.user = user

        middleware = AuditMiddleware(get_response=lambda r: None)
        middleware.process_request(request)

        create_audit_log("mynews_article", 1, "INSERT")

        log = AuditLog.objects.first()
        self.assertEqual(log.user_id, user.pk)
        self.assertEqual(log.ip_address, "1.2.3.4")

        # 스레드 로컬 정리 (테스트 격리)
        middleware.process_response(request, None)
