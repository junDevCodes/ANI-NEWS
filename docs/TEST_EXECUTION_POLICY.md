# 테스트 실행 정책

최종 갱신: 2026-02-06

## 핵심 원칙
- `backend`와 `data-pipeline`는 동일한 top-level 패키지명(`common`)을 사용하므로, 루트에서 `pytest` 단일 명령으로 동시 수집 실행하지 않는다.
- 테스트는 도메인별로 분리 실행한다.

## 표준 실행 순서
1. `python -m pytest backend -q`
2. `python -m pytest data-pipeline -q`
3. `cd frontend && npm run type-check`
4. `cd frontend && npm run test -- --run`

## 권장 실행 방법
- 루트에서 아래 스크립트를 사용한다.

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run_all_tests.ps1
```

## CI 정책
- GitHub Actions `ci.yml`에서 `backend-test`, `pipeline-test`, `frontend-test`를 분리된 Job으로 실행한다.
- 도메인별 테스트 격리를 유지하고, 하나의 Job에서 루트 `pytest`를 호출하지 않는다.
