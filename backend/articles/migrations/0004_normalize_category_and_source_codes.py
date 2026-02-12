"""Normalize category/source master data and seed missing categories."""

from __future__ import annotations

from django.db import migrations


CATEGORY_NORMALIZATION = {
    "all": ("all", "전체"),
    "전체": ("all", "전체"),
    "IT_science": ("IT_science", "IT/과학"),
    "it_science": ("IT_science", "IT/과학"),
    "IT_과학": ("IT_science", "IT/과학"),
    "IT·과학": ("IT_science", "IT/과학"),
    "IT/과학": ("IT_science", "IT/과학"),
    "economy": ("economy", "경제"),
    "경제": ("economy", "경제"),
    "증권": ("economy", "경제"),
    "society": ("society", "사회"),
    "사회": ("society", "사회"),
    "사회일반": ("society", "사회"),
    "politics": ("politics", "정치"),
    "정치": ("politics", "정치"),
    "world": ("world", "국제"),
    "국제": ("world", "국제"),
    "lifestyle": ("lifestyle", "생활문화"),
    "생활문화": ("lifestyle", "생활문화"),
    "라이프스타일": ("lifestyle", "생활문화"),
    "culture": ("culture", "문화"),
    "문화": ("culture", "문화"),
    "sports": ("sports", "스포츠"),
    "스포츠": ("sports", "스포츠"),
    "entertainment": ("entertainment", "연예"),
    "연예": ("entertainment", "연예"),
    "industry": ("industry", "산업"),
    "산업": ("industry", "산업"),
    "health": ("health", "건강"),
    "건강": ("health", "건강"),
    "education": ("education", "교육"),
    "교육": ("education", "교육"),
    "incident": ("incident", "사건사고"),
    "사건사고": ("incident", "사건사고"),
    "welfare": ("welfare", "여성복지"),
    "여성복지": ("welfare", "여성복지"),
    "travel_leisure": ("travel_leisure", "여행레저"),
    "여행레저": ("travel_leisure", "여행레저"),
    "local": ("local", "지역"),
    "지역": ("local", "지역"),
    "hobby": ("hobby", "취미"),
    "취미": ("hobby", "취미"),
}

SOURCE_NAME_ALIASES = {
    "한국경제TV": "한국경제",
}


def _normalize_domain(domain: str) -> str:
    value = (domain or "").strip().lower()
    if value.startswith("www."):
        value = value[4:]
    return value


def _default_categories():
    # dict insertion order를 유지해 display_order를 안정적으로 부여한다.
    seen = {}
    for code, name in CATEGORY_NORMALIZATION.values():
        if code and code not in seen:
            seen[code] = name or code
    return list(seen.items())


def _ensure_default_categories(apps):
    Category = apps.get_model("articles", "Category")

    existing_codes = set(
        Category.objects.exclude(code__isnull=True)
        .exclude(code="")
        .values_list("code", flat=True)
    )
    max_order = Category.objects.order_by("-display_order").values_list("display_order", flat=True).first()
    next_order = (max_order or 0) + 1

    for code, name in _default_categories():
        if code in existing_codes:
            continue
        Category.objects.get_or_create(
            code=code,
            defaults={
                "name": name,
                "display_order": next_order,
                "is_active": True,
            },
        )
        existing_codes.add(code)
        next_order += 1


def _normalize_categories(apps):
    Article = apps.get_model("articles", "Article")
    Category = apps.get_model("articles", "Category")

    categories = list(Category.objects.all().order_by("id"))
    for category in categories:
        source_key = category.code or category.name
        normalized = CATEGORY_NORMALIZATION.get(source_key)
        if not normalized:
            continue

        target_code, target_name = normalized
        if not target_code:
            continue

        duplicate = Category.objects.filter(code=target_code).exclude(id=category.id).first()
        if duplicate:
            Article.objects.filter(category_id=category.id).update(category_id=duplicate.id)
            if target_name and duplicate.name != target_name:
                duplicate.name = target_name
                duplicate.save(update_fields=["name"])
            category.delete()
            continue

        changed_fields = []
        if category.code != target_code:
            category.code = target_code
            changed_fields.append("code")
        if target_name and category.name != target_name:
            category.name = target_name
            changed_fields.append("name")
        if changed_fields:
            category.save(update_fields=changed_fields)


def _normalize_sources(apps):
    Article = apps.get_model("articles", "Article")
    Source = apps.get_model("articles", "Source")

    sources = list(Source.objects.all().order_by("id"))
    for source in sources:
        normalized_name = SOURCE_NAME_ALIASES.get(source.name, source.name)
        normalized_domain = _normalize_domain(source.domain)

        duplicate_by_domain = None
        if normalized_domain:
            duplicate_by_domain = (
                Source.objects.filter(domain=normalized_domain).exclude(id=source.id).first()
            )
        if duplicate_by_domain:
            Article.objects.filter(source_id=source.id).update(source_id=duplicate_by_domain.id)
            source.delete()
            continue

        duplicate_by_name = None
        if normalized_name:
            duplicate_by_name = (
                Source.objects.filter(name=normalized_name).exclude(id=source.id).first()
            )
        if duplicate_by_name:
            Article.objects.filter(source_id=source.id).update(source_id=duplicate_by_name.id)
            if normalized_domain and duplicate_by_name.domain != normalized_domain:
                domain_conflict = (
                    Source.objects.filter(domain=normalized_domain)
                    .exclude(id=duplicate_by_name.id)
                    .exists()
                )
                if not domain_conflict:
                    duplicate_by_name.domain = normalized_domain
                    duplicate_by_name.save(update_fields=["domain"])
            source.delete()
            continue

        changed_fields = []
        if normalized_name and source.name != normalized_name:
            source.name = normalized_name
            changed_fields.append("name")
        if normalized_domain and source.domain != normalized_domain:
            source.domain = normalized_domain
            changed_fields.append("domain")
        if changed_fields:
            source.save(update_fields=changed_fields)


def normalize_category_and_source_data(apps, schema_editor):
    _ensure_default_categories(apps)
    _normalize_categories(apps)
    _normalize_sources(apps)


class Migration(migrations.Migration):
    dependencies = [
        ("articles", "0003_optimize_pgvector"),
    ]

    operations = [
        migrations.RunPython(normalize_category_and_source_data, migrations.RunPython.noop),
    ]

