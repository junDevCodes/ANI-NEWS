# Datasets

이 폴더에 SSAFY 제공 데이터셋 파일을 넣어주세요.

## 필요 파일

- `ssafy_dataset_news_2025` — 뉴스 기사 CSV (파이프 `|` 구분자)

## 사용법

```bash
cd data-pipeline
py producer/dataset_loader.py datasets/ssafy_dataset_news_2025
```

> **주의**: 데이터셋 파일은 `.gitignore`에 의해 Git에 업로드되지 않습니다.
