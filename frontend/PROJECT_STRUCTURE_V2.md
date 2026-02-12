# ANI News Frontend V2 - 프로젝트 구조

## 기술 스택

| 기술         | 버전 | 용도                  |
| ------------ | ---- | --------------------- |
| Vue          | 3.5+ | 프론트엔드 프레임워크 |
| TypeScript   | 5.6+ | 정적 타입 시스템      |
| Vite         | 6.0+ | 빌드 도구             |
| Pinia        | 2.3+ | 상태 관리             |
| Vue Router   | 4.5+ | 라우팅                |
| Tailwind CSS | 3.4+ | CSS 프레임워크        |
| Axios        | 1.7+ | HTTP 클라이언트       |
| Vitest       | 2.1+ | 테스트 프레임워크     |

---

## 디렉토리 구조

```
src/
    __tests__/      # 테스트 파일

    app/            # 앱을 실행시키고 앱 전체에 통틀어 적용시키는 모든 요소 (routing, global styles, provider)
        main.ts
        App.vue
        styles/main.css
        providers/routers.ts

    pages/          # 페이지 별 페이지 컴포넌트(ui/)와 페이지 내에서만 관리하는 복잡한 로직(lib/)
        chat/
            ui/ChatPage.vue
        explorer/
            ui/ExplorerPage.vue
        main/
            ui/MainPage.vue
        settings/
            ui/SettingsPage.vue

    widgets/        # 복잡하고 큰 기능이 담긴 컴포넌트
        chat-input/
            ui/ChattingInput.vue

    features/       # 사용자가 가치를 얻기 위해 수행하는 구체적인 행동 별로 수행하는 컴포넌트(UI)와 비즈니스 로직(lib/), POST, PUT, DELETE API (/api)
        send-chat/
            api/sendChat.ts
            ui/SendChatButton.vue
            lib/parsingChat.ts

    entites/        # 도메인 별 GET API (/api), 도메인 별 전역 상태, 타입 등 (model/), 도메인 별 컴포넌트
        chat/
            api/getChattings.ts
            ui/ChatMessage.vue
            model/types.ts

    shared/         # 비즈니스와 분리된 공용으로 사용하는 컴포넌트(ui/)와 로직(lib/)
        ui/         # 도메인을 모르는 순수 컴포넌트 (Button, Modal, Input)
        api/        # 기본 API 설정 (Axios 인스턴스, 공통 에러 처리)
        lib/        # 공통 유틸리티 함수, 커스텀 훅 (date-formatter, useLocalStorage)
        assets/     # 이미지, 아이콘, 전역 폰트
        constants/  # 앱 전체 공용 상수 (API_URL, PAGINATION_SIZE)
```
