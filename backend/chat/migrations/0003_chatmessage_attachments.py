"""ChatMessage에 attachments JSONField 추가"""

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("chat", "0002_add_context_summary_to_chatsession"),
    ]

    operations = [
        migrations.AddField(
            model_name="chatmessage",
            name="attachments",
            field=models.JSONField(
                blank=True,
                default=list,
                help_text="[{name, mime_type, size, thumbnail_base64?}]",
                verbose_name="첨부파일",
            ),
        ),
    ]
