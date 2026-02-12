# Generated manually for PendingRegistration model

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="PendingRegistration",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "email",
                    models.EmailField(
                        db_index=True, max_length=254, verbose_name="이메일"
                    ),
                ),
                (
                    "password_hash",
                    models.CharField(max_length=128, verbose_name="비밀번호 해시"),
                ),
                (
                    "nickname",
                    models.CharField(
                        blank=True, default="", max_length=20, verbose_name="닉네임"
                    ),
                ),
                (
                    "verification_code",
                    models.CharField(max_length=6, verbose_name="인증 코드"),
                ),
                (
                    "expires_at",
                    models.DateTimeField(verbose_name="만료일시"),
                ),
                (
                    "is_verified",
                    models.BooleanField(default=False, verbose_name="인증 완료"),
                ),
                (
                    "created_at",
                    models.DateTimeField(
                        auto_now_add=True, verbose_name="생성일시"
                    ),
                ),
            ],
            options={
                "verbose_name": "가입 대기",
                "db_table": "mynews_pendingregistration",
                "ordering": ["-created_at"],
            },
        ),
    ]
