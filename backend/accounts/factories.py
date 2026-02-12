"""accounts 모델 팩토리"""

import factory

from accounts.models import PasswordHistory, User


class UserFactory(factory.django.DjangoModelFactory):
    """사용자 팩토리"""

    class Meta:
        model = User
        django_get_or_create = ("email",)

    email = factory.Sequence(lambda n: f"user{n}@test.com")
    username = factory.Sequence(lambda n: f"user{n}")
    nickname = factory.Faker("user_name")
    password = factory.PostGenerationMethodCall("set_password", "Test1234!")
    is_active = True
    role = "user"


class AdminUserFactory(UserFactory):
    """관리자 사용자 팩토리"""

    is_staff = True
    is_superuser = True
    role = "admin"
    email = factory.Sequence(lambda n: f"admin{n}@test.com")
    username = factory.Sequence(lambda n: f"admin{n}")


class PasswordHistoryFactory(factory.django.DjangoModelFactory):
    """비밀번호 이력 팩토리"""

    class Meta:
        model = PasswordHistory

    user = factory.SubFactory(UserFactory)
    password_hash = factory.Faker("sha256")
