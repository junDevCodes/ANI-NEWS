"""RBAC BDD 시나리오 테스트

Given/When/Then 패턴으로 Role 기반 접근 제어의 전체 행동을 검증한다.

Feature 1: 사용자 역할 기본값
Feature 2: role ↔ is_staff 동기화
Feature 3: 로그인 응답에 role 포함
Feature 4: JWT 토큰에 role 클레임 포함
Feature 5: 관리자 전용 엔드포인트 접근 제어
Feature 6: Role Escalation 공격 방어
Feature 7: 관리자 커맨드 (create_admin)
Feature 8: update_fields 사용 시 동기화
"""

from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from accounts.factories import AdminUserFactory, UserFactory
from accounts.models import PendingRegistration, User
from accounts.serializers import CustomTokenObtainPairSerializer


# ============================================================
# Feature 1: 사용자 역할 기본값
# ============================================================


class Feature1_사용자_역할_기본값(TestCase):
    """사용자 생성 경로별 기본 역할 검증"""

    def test_scenario_UserFactory로_생성하면_role은_user(self):
        """
        Given UserFactory로 사용자를 생성할 때
        When 생성이 완료되면
        Then role은 'user'이고 is_staff는 False이다
        """
        user = UserFactory()
        self.assertEqual(user.role, 'user')
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_admin)

    def test_scenario_AdminUserFactory로_생성하면_role은_admin(self):
        """
        Given AdminUserFactory로 사용자를 생성할 때
        When 생성이 완료되면
        Then role은 'admin'이고 is_staff는 True이다
        """
        admin = AdminUserFactory()
        self.assertEqual(admin.role, 'admin')
        self.assertTrue(admin.is_staff)
        self.assertTrue(admin.is_admin)

    def test_scenario_create_user로_생성하면_role은_user(self):
        """
        Given User.objects.create_user()로 사용자를 생성할 때
        When role을 명시하지 않으면
        Then role은 기본값 'user'이다
        """
        user = User.objects.create_user(
            email='default@test.com',
            username='default',
            password='Test1234!',
        )
        self.assertEqual(user.role, 'user')
        self.assertFalse(user.is_staff)

    def test_scenario_이메일_인증_완료_후_role은_user(self):
        """
        Given 회원가입 2단계를 거쳐 사용자가 생성될 때
        When EmailVerifyView를 통해 User가 만들어지면
        Then role은 반드시 'user'이다
        """
        client = APIClient()
        # 1단계
        client.post(reverse('accounts:auth-register'), {
            'email': 'bdd@test.com',
            'password': 'Test1234!',
            'password_confirm': 'Test1234!',
            'nickname': 'BDD유저',
        }, format='json')

        pending = PendingRegistration.objects.get(email='bdd@test.com')

        # 2단계
        res = client.post(reverse('accounts:auth-verify-email'), {
            'email': 'bdd@test.com',
            'code': pending.verification_code,
        }, format='json')

        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        user = User.objects.get(email='bdd@test.com')
        self.assertEqual(user.role, 'user')
        self.assertFalse(user.is_staff)


# ============================================================
# Feature 2: role ↔ is_staff 동기화
# ============================================================


class Feature2_role_is_staff_동기화(TestCase):
    """save() 오버라이드를 통한 role과 is_staff 자동 동기화 검증"""

    def test_scenario_user에서_admin으로_변경(self):
        """
        Given role='user'인 사용자가 있을 때
        When role을 'admin'으로 변경하고 save()하면
        Then is_staff가 True가 된다
        """
        user = UserFactory()
        self.assertFalse(user.is_staff)

        user.role = 'admin'
        user.save()
        user.refresh_from_db()

        self.assertTrue(user.is_staff)

    def test_scenario_admin에서_user로_변경(self):
        """
        Given role='admin'이고 is_superuser=False인 사용자가 있을 때
        When role을 'user'로 변경하고 save()하면
        Then is_staff가 False가 된다
        """
        admin = AdminUserFactory(is_superuser=False)
        self.assertTrue(admin.is_staff)

        admin.role = 'user'
        admin.save()
        admin.refresh_from_db()

        self.assertFalse(admin.is_staff)

    def test_scenario_superuser는_항상_admin_강제(self):
        """
        Given is_superuser=True인 사용자가 있을 때
        When role을 'user'로 변경하려 해도
        Then save() 시 role이 'admin'으로 강제 복원된다
        """
        admin = AdminUserFactory()  # is_superuser=True
        admin.role = 'user'
        admin.save()
        admin.refresh_from_db()

        self.assertEqual(admin.role, 'admin')
        self.assertTrue(admin.is_staff)

    def test_scenario_update_fields에_role만_포함해도_is_staff_동기화(self):
        """
        Given role='user'인 사용자가 있을 때
        When role을 'admin'으로 변경하고 save(update_fields=['role'])하면
        Then is_staff도 DB에 True로 반영되어야 한다

        **주의**: save() 오버라이드에서 update_fields 확장이 필요한 시나리오
        """
        user = UserFactory()
        user.role = 'admin'
        user.save(update_fields=['role'])
        user.refresh_from_db()

        # role은 DB에 저장되었는가?
        self.assertEqual(user.role, 'admin')
        # is_staff도 DB에 동기화되었는가?
        self.assertTrue(user.is_staff)


# ============================================================
# Feature 3: 로그인 응답에 role 포함
# ============================================================


class Feature3_로그인_응답_role(TestCase):
    """로그인 API 응답에서 role 필드 포함 여부 검증"""

    def setUp(self):
        self.client = APIClient()
        self.url = reverse('accounts:auth-login')

    def test_scenario_일반_사용자_로그인_응답(self):
        """
        Given role='user'인 사용자가
        When 올바른 이메일/비밀번호로 로그인하면
        Then 응답 data.user.role이 'user'이다
        """
        UserFactory(email='u@test.com')
        res = self.client.post(self.url, {
            'email': 'u@test.com',
            'password': 'Test1234!',
        }, format='json')

        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()['data']['user']['role'], 'user')

    def test_scenario_관리자_로그인_응답(self):
        """
        Given role='admin'인 사용자가
        When 올바른 이메일/비밀번호로 로그인하면
        Then 응답 data.user.role이 'admin'이다
        """
        AdminUserFactory(email='a@test.com')
        res = self.client.post(self.url, {
            'email': 'a@test.com',
            'password': 'Test1234!',
        }, format='json')

        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()['data']['user']['role'], 'admin')

    def test_scenario_프로필_조회에도_role_포함(self):
        """
        Given 인증된 사용자가
        When GET /api/v1/auth/user로 프로필을 조회하면
        Then 응답에 role 필드가 포함된다
        """
        user = UserFactory()
        self.client.force_authenticate(user=user)
        res = self.client.get(reverse('accounts:auth-user'))

        self.assertEqual(res.status_code, 200)
        data = res.json()['data']
        self.assertIn('role', data)
        self.assertEqual(data['role'], 'user')


# ============================================================
# Feature 4: JWT 토큰에 role 클레임
# ============================================================


class Feature4_JWT_role_클레임(TestCase):
    """JWT 토큰 내 role 클레임 포함 여부 검증"""

    def test_scenario_user_토큰에_role_user(self):
        """
        Given role='user'인 사용자의 JWT 토큰이
        When get_token()으로 발급되면
        Then 토큰의 role 클레임이 'user'이다
        """
        user = UserFactory()
        token = CustomTokenObtainPairSerializer.get_token(user)
        self.assertEqual(token['role'], 'user')

    def test_scenario_admin_토큰에_role_admin(self):
        """
        Given role='admin'인 사용자의 JWT 토큰이
        When get_token()으로 발급되면
        Then 토큰의 role 클레임이 'admin'이다
        """
        admin = AdminUserFactory()
        token = CustomTokenObtainPairSerializer.get_token(admin)
        self.assertEqual(token['role'], 'admin')

    def test_scenario_토큰에_email_nickname도_포함(self):
        """
        Given 기존 클레임(email, nickname)이
        When role 추가 후에도
        Then 여전히 토큰에 포함된다
        """
        user = UserFactory(email='jwt@test.com', nickname='JWT유저')
        token = CustomTokenObtainPairSerializer.get_token(user)
        self.assertEqual(token['email'], 'jwt@test.com')
        self.assertEqual(token['nickname'], 'JWT유저')
        self.assertIn('role', token)


# ============================================================
# Feature 5: 관리자 전용 엔드포인트 접근 제어
# ============================================================


class Feature5_관리자_전용_접근제어(TestCase):
    """IsAdminRole Permission을 통한 기사 생성 엔드포인트 접근 제어 검증"""

    def setUp(self):
        self.client = APIClient()
        self.url = '/api/v1/articles/create'
        self.article_data = {
            'title': '테스트 기사',
            'writer': '기자',
            'write_date': '2026-02-11T00:00:00',
            'category': 'economy',
            'content': '기사 내용',
            'url': 'https://example.com/article',
        }

    def test_scenario_미인증_사용자_기사_생성_불가(self):
        """
        Given 미인증 사용자가
        When 기사 생성 API에 POST하면
        Then 401 Unauthorized가 반환된다
        """
        res = self.client.post(self.url, self.article_data, format='json')
        self.assertEqual(res.status_code, 401)

    def test_scenario_일반_사용자_기사_생성_불가(self):
        """
        Given role='user'인 사용자가
        When 기사 생성 API에 POST하면
        Then 403 Forbidden이 반환된다
        """
        user = UserFactory()
        self.client.force_authenticate(user=user)
        res = self.client.post(self.url, self.article_data, format='json')
        self.assertEqual(res.status_code, 403)

    def test_scenario_관리자_기사_생성_가능(self):
        """
        Given role='admin'인 사용자가
        When 기사 생성 API에 POST하면
        Then 403이 아닌 응답을 받는다 (201 또는 데이터 오류)
        """
        admin = AdminUserFactory()
        self.client.force_authenticate(user=admin)
        res = self.client.post(self.url, self.article_data, format='json')
        # IsAdminRole을 통과했으므로 403이 아니어야 한다
        self.assertNotEqual(res.status_code, 403)
        self.assertNotEqual(res.status_code, 401)


# ============================================================
# Feature 6: Role Escalation 방어
# ============================================================


class Feature6_Role_Escalation_방어(TestCase):
    """회원가입 및 프로필 수정을 통한 role 주입 공격 차단 검증"""

    def setUp(self):
        self.client = APIClient()

    def test_scenario_회원가입_요청에_role_admin_주입_방어(self):
        """
        Given 공격자가 회원가입 요청에 role='admin'을 포함하여
        When 이메일 인증까지 완료하면
        Then 생성된 사용자의 role은 'user'이다
        """
        # 1단계
        res = self.client.post(reverse('accounts:auth-register'), {
            'email': 'attacker@test.com',
            'password': 'Attack1234!',
            'password_confirm': 'Attack1234!',
            'nickname': '공격자',
            'role': 'admin',  # 주입 시도
        }, format='json')
        self.assertEqual(res.status_code, 201)

        # 2단계
        pending = PendingRegistration.objects.get(email='attacker@test.com')
        self.client.post(reverse('accounts:auth-verify-email'), {
            'email': 'attacker@test.com',
            'code': pending.verification_code,
        }, format='json')

        user = User.objects.get(email='attacker@test.com')
        self.assertEqual(user.role, 'user')
        self.assertFalse(user.is_staff)

    def test_scenario_프로필_수정으로_role_변경_불가(self):
        """
        Given 인증된 일반 사용자가
        When 프로필 수정 API에 role='admin'을 포함하면
        Then role은 변경되지 않는다 (UserUpdateSerializer가 role 필드를 무시)
        """
        user = UserFactory(email='victim@test.com')
        self.client.force_authenticate(user=user)

        res = self.client.patch(reverse('accounts:auth-user'), {
            'nickname': '정상변경',
            'role': 'admin',
        }, format='json')

        self.assertEqual(res.status_code, 200)
        user.refresh_from_db()
        self.assertEqual(user.role, 'user')
        self.assertEqual(user.nickname, '정상변경')

    def test_scenario_RegisterSerializer_create에서_role_강제(self):
        """
        Given RegisterSerializer.create()가 호출될 때
        When validated_data에 role이 없어도
        Then role='user'가 명시적으로 전달된다
        """
        from accounts.serializers import RegisterSerializer
        serializer = RegisterSerializer(data={
            'email': 'ser@test.com',
            'password': 'Test1234!',
            'password_confirm': 'Test1234!',
            'nickname': '직렬화',
        })
        self.assertTrue(serializer.is_valid())
        user = serializer.save()
        self.assertEqual(user.role, 'user')


# ============================================================
# Feature 7: 관리자 커맨드
# ============================================================


class Feature7_create_admin_커맨드(TestCase):
    """create_admin 관리 커맨드의 행동 검증"""

    def test_scenario_기본_옵션으로_관리자_생성(self):
        """
        Given 관리자 계정이 없을 때
        When create_admin 커맨드를 기본 옵션으로 실행하면
        Then admin@aninews.kr 관리자 계정이 생성된다
        """
        out = StringIO()
        call_command('create_admin', stdout=out)

        user = User.objects.get(email='admin@aninews.kr')
        self.assertEqual(user.role, 'admin')
        self.assertTrue(user.is_staff)
        self.assertTrue(user.check_password('Admin1234!'))
        self.assertIn('생성 완료', out.getvalue())

    def test_scenario_기존_계정_update_승격(self):
        """
        Given 기존 role='user' 계정이 있을 때
        When create_admin --update로 실행하면
        Then 해당 계정의 role이 'admin'으로 승격된다
        """
        user = UserFactory(email='promote@test.com')
        self.assertEqual(user.role, 'user')

        out = StringIO()
        call_command('create_admin', email='promote@test.com', update=True, stdout=out)

        user.refresh_from_db()
        self.assertEqual(user.role, 'admin')
        self.assertTrue(user.is_staff)

    def test_scenario_dry_run은_DB를_변경하지_않는다(self):
        """
        Given 관리자 계정이 없을 때
        When create_admin --dry-run으로 실행하면
        Then 계정이 생성되지 않고 시뮬레이션 메시지만 출력된다
        """
        out = StringIO()
        call_command('create_admin', dry_run=True, stdout=out)

        self.assertFalse(User.objects.filter(email='admin@aninews.kr').exists())
        self.assertIn('DRY-RUN', out.getvalue())

    def test_scenario_이미_존재하는_이메일_update_없이_경고(self):
        """
        Given 이미 계정이 존재할 때
        When create_admin을 --update 없이 실행하면
        Then 경고 메시지가 출력되고 role은 변경되지 않는다
        """
        user = UserFactory(email='admin@aninews.kr')
        out = StringIO()
        call_command('create_admin', stdout=out)

        user.refresh_from_db()
        self.assertEqual(user.role, 'user')  # 변경되지 않음
        self.assertIn('이미 존재합니다', out.getvalue())


# ============================================================
# Feature 8: update_fields 사용 시 동기화 (Edge Case)
# ============================================================


class Feature8_update_fields_동기화(TestCase):
    """save(update_fields=...) 호출 시 role↔is_staff 동기화 검증

    save() 오버라이드에서 update_fields에 role이 포함되면
    is_staff도 함께 업데이트되어야 한다.
    """

    def test_scenario_전체_save_동기화(self):
        """
        Given role='user'인 사용자가
        When role을 'admin'으로 변경하고 save() (update_fields 없음)하면
        Then is_staff=True가 DB에 반영된다
        """
        user = UserFactory()
        user.role = 'admin'
        user.save()
        user.refresh_from_db()

        self.assertEqual(user.role, 'admin')
        self.assertTrue(user.is_staff)

    def test_scenario_password_update_fields는_role에_영향_없음(self):
        """
        Given role='user'인 사용자가
        When save(update_fields=['password'])로 비밀번호만 변경하면
        Then role과 is_staff는 변경되지 않는다
        """
        user = UserFactory()
        user.set_password('NewPass1!')
        user.save(update_fields=['password'])
        user.refresh_from_db()

        self.assertEqual(user.role, 'user')
        self.assertFalse(user.is_staff)

    def test_scenario_admin의_password_변경_시_is_staff_유지(self):
        """
        Given role='admin'인 사용자가
        When save(update_fields=['password'])로 비밀번호만 변경하면
        Then is_staff는 여전히 True이다
        """
        admin = AdminUserFactory()
        admin.set_password('NewAdmin1!')
        admin.save(update_fields=['password'])
        admin.refresh_from_db()

        self.assertEqual(admin.role, 'admin')
        self.assertTrue(admin.is_staff)


# ============================================================
# Feature 9: API 응답 계약 (프론트엔드 연동)
# ============================================================


class Feature9_API_응답_계약(TestCase):
    """프론트엔드가 의존하는 API 응답 구조 검증"""

    def setUp(self):
        self.client = APIClient()

    def test_scenario_로그인_응답_구조_검증(self):
        """
        Given 사용자가 로그인할 때
        When 성공 응답을 받으면
        Then data.user에 id, email, nickname, role, date_joined이 포함된다
        """
        UserFactory(email='contract@test.com')
        res = self.client.post(reverse('accounts:auth-login'), {
            'email': 'contract@test.com',
            'password': 'Test1234!',
        }, format='json')

        self.assertEqual(res.status_code, 200)
        user_data = res.json()['data']['user']
        required_fields = ['id', 'email', 'nickname', 'role', 'date_joined']
        for field in required_fields:
            self.assertIn(field, user_data, f"응답에 '{field}' 필드 누락")

    def test_scenario_role_값은_user_또는_admin만_허용(self):
        """
        Given 시스템에 user와 admin 두 역할만 존재할 때
        When 로그인 응답의 role 값을 확인하면
        Then 'user' 또는 'admin' 중 하나이다
        """
        UserFactory(email='role_check@test.com')
        res = self.client.post(reverse('accounts:auth-login'), {
            'email': 'role_check@test.com',
            'password': 'Test1234!',
        }, format='json')

        role = res.json()['data']['user']['role']
        self.assertIn(role, ['user', 'admin'])

    def test_scenario_이메일_인증_응답에_role_포함(self):
        """
        Given 이메일 인증이 완료되어 사용자가 생성될 때
        When 응답을 확인하면
        Then data에 role 필드가 포함되고 값은 'user'이다
        """
        # 1단계
        self.client.post(reverse('accounts:auth-register'), {
            'email': 'verify_role@test.com',
            'password': 'Test1234!',
            'password_confirm': 'Test1234!',
            'nickname': '인증유저',
        }, format='json')

        pending = PendingRegistration.objects.get(email='verify_role@test.com')

        # 2단계
        res = self.client.post(reverse('accounts:auth-verify-email'), {
            'email': 'verify_role@test.com',
            'code': pending.verification_code,
        }, format='json')

        self.assertEqual(res.status_code, 201)
        self.assertIn('role', res.json()['data'])
        self.assertEqual(res.json()['data']['role'], 'user')
