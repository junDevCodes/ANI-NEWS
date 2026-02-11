"""Ensure default category master data exists in already-migrated databases."""

from __future__ import annotations

from django.db import migrations


DEFAULT_CATEGORIES = [
    ("all", "전체"),
    ("IT_science", "IT/과학"),
    ("health", "건강"),
    ("economy", "경제"),
    ("education", "교육"),
    ("world", "국제"),
    ("lifestyle", "생활문화"),
    ("culture", "문화"),
    ("incident", "사건사고"),
    ("society", "사회"),
    ("industry", "산업"),
    ("sports", "스포츠"),
    ("welfare", "여성복지"),
    ("travel_leisure", "여행레저"),
    ("entertainment", "연예"),
    ("politics", "정치"),
    ("local", "지역"),
    ("hobby", "취미"),
]


def ensure_default_categories(apps, schema_editor):
    Category = apps.get_model("articles", "Category")

    max_order = Category.objects.order_by("-display_order").values_list("display_order", flat=True).first()
    next_order = (max_order or 0) + 1

    for code, name in DEFAULT_CATEGORIES:
        category, created = Category.objects.get_or_create(
            code=code,
            defaults={
                "name": name,
                "display_order": next_order,
                "is_active": True,
            },
        )
        if created:
            next_order += 1
            continue
        if category.name != name:
            category.name = name
            category.save(update_fields=["name"])


class Migration(migrations.Migration):
    dependencies = [
        ("articles", "0004_normalize_category_and_source_codes"),
    ]

    operations = [
        migrations.RunPython(ensure_default_categories, migrations.RunPython.noop),
    ]
