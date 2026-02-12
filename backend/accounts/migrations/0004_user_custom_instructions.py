"""
맞춤 지시사항 및 응답 언어 필드 추가 마이그레이션

User 모델에 custom_instructions(TextField)와 response_language(CharField) 추가.
AI 챗봇 대화 시 사용자 맞춤 지시사항을 시스템 프롬프트에 주입하기 위한 필드.
"""

import django.core.validators
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0003_user_role'),
    ]

    operations = [
        migrations.AddField(
            model_name='user',
            name='custom_instructions',
            field=models.TextField(
                blank=True,
                default='',
                help_text='AI 응답 시 적용할 맞춤 지시사항 (최대 1500자)',
                validators=[django.core.validators.MaxLengthValidator(1500)],
                verbose_name='맞춤 지시사항',
            ),
        ),
        migrations.AddField(
            model_name='user',
            name='response_language',
            field=models.CharField(
                choices=[('ko', '한국어'), ('en', '영어'), ('auto', '자동')],
                default='ko',
                help_text='AI 응답 언어 (ko: 한국어, en: 영어, auto: 자동)',
                max_length=10,
                verbose_name='응답 언어',
            ),
        ),
    ]
