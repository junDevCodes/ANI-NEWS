"""관리자 계정 생성 관리 커맨드

사용법:
  python manage.py create_admin
  python manage.py create_admin --email admin@aninews.kr --password Admin1234!
  python manage.py create_admin --update  # 기존 계정을 관리자로 승격
  python manage.py create_admin --dry-run
"""

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

User = get_user_model()


class Command(BaseCommand):
    help = '관리자 계정을 생성하거나 기존 계정을 관리자로 승격합니다.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--email',
            default='admin@aninews.kr',
            help='관리자 이메일 (기본: admin@aninews.kr)',
        )
        parser.add_argument(
            '--password',
            default='Admin1234!',
            help='관리자 비밀번호 (기본: Admin1234!)',
        )
        parser.add_argument(
            '--nickname',
            default='관리자',
            help='관리자 닉네임 (기본: 관리자)',
        )
        parser.add_argument(
            '--update',
            action='store_true',
            help='이메일이 이미 존재하면 관리자로 승격',
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='실제 생성 없이 시뮬레이션만 수행',
        )

    def handle(self, *args, **options):
        email = options['email']
        password = options['password']
        nickname = options['nickname']
        update = options['update']
        dry_run = options['dry_run']

        existing = User.objects.filter(email=email).first()

        if existing:
            if update:
                if dry_run:
                    self.stdout.write(
                        f"[DRY-RUN] 기존 계정 '{email}'을 관리자로 승격합니다."
                    )
                    return

                existing.role = 'admin'
                existing.is_staff = True
                existing.save(update_fields=['role', 'is_staff'])
                self.stdout.write(self.style.SUCCESS(
                    f"기존 계정 '{email}'을 관리자로 승격했습니다."
                ))
            else:
                self.stdout.write(self.style.WARNING(
                    f"이메일 '{email}'이 이미 존재합니다. "
                    f"--update 옵션으로 관리자 승격이 가능합니다."
                ))
            return

        if dry_run:
            self.stdout.write(
                f"[DRY-RUN] 관리자 '{email}' (닉네임: {nickname})을 생성합니다."
            )
            return

        user = User.objects.create_user(
            username=email,
            email=email,
            password=password,
            nickname=nickname,
            role='admin',
            is_staff=True,
        )
        self.stdout.write(self.style.SUCCESS(
            f"관리자 계정 생성 완료: {user.email} (닉네임: {user.nickname})"
        ))
