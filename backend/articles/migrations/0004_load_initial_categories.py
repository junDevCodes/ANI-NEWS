from django.db import migrations

def load_initial_categories(apps, schema_editor):
    Category = apps.get_model('articles', 'Category')
    
    categories = [
        (1, "사회"),
        (2, "정치"),
        (3, "산업"),
        (4, "국제"),
        (5, "증권"),
        (6, "경제"),
        (7, "경제·금융"),
        (8, "사회일반"),
        (9, "경제일반"),
        (10, "문화·스포츠"),
        (11, "부동산"),
        (12, "교육"),
        (13, "스포츠"),
        (14, "오피니언"),
        (15, "문화일반"),
        (16, "IT·과학"),
        (17, "생활문화"),
        (18, "연예"),
    ]
    
    for pk, name in categories:
        Category.objects.get_or_create(
            id=pk,
            defaults={
                'code': name,
                'name': name,
                'display_order': pk,
                'is_active': True
            }
        )

def remove_categories(apps, schema_editor):
    Category = apps.get_model('articles', 'Category')
    # 마이그레이션 롤백 시 데이터 삭제 여부는 정책에 따라 다르나, 
    # 여기서는 데이터 보존을 위해 비워둠 (필요시 delete logic 추가 가능)
    pass

class Migration(migrations.Migration):

    dependencies = [
        ('articles', '0003_optimize_pgvector'),
    ]

    operations = [
        migrations.RunPython(load_initial_categories, remove_categories),
    ]
