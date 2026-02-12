"""
ANI News Intelligence 부하 테스트 (Locust)

100명 동시 사용자, 5분 지속 부하 테스트를 수행합니다.
목표: P95 < 200ms, P99 < 500ms, 에러율 < 1%

사용법:
    # Locust 설치
    pip install locust

    # 웹 UI 모드 (http://localhost:8089)
    locust -f backend/tests/load/locustfile.py --host=http://localhost:8000

    # 커맨드라인 모드 (100유저, 5분)
    locust -f backend/tests/load/locustfile.py \\
        --host=http://localhost:8000 \\
        --users 100 --spawn-rate 10 --run-time 5m \\
        --headless --csv=load_test_result
"""

import random

from locust import HttpUser, between, task


class AnonymousNewsUser(HttpUser):
    """비인증 사용자 시나리오

    기사 목록 탐색, 검색, 시장 정보 조회를 수행합니다.
    """

    weight = 7  # 전체 사용자 중 70%
    wait_time = between(1, 3)

    # 검색 키워드 풀
    SEARCH_KEYWORDS = [
        "경제", "AI", "반도체", "테슬라", "삼성", "금리",
        "환율", "부동산", "클라우드", "자율주행",
    ]

    # 카테고리 풀
    CATEGORIES = [
        "economy", "IT_science", "politics", "society",
        "sports", "culture", "world", "industry",
    ]

    @task(5)
    def 기사_목록_조회(self):
        """기사 목록 API (가장 빈번한 요청)"""
        category = random.choice(self.CATEGORIES + [""])
        sort = random.choice(["latest", "popular"])
        page = random.randint(1, 3)
        params = {"sort": sort, "page": page, "page_size": 10}
        if category:
            params["category"] = category
        self.client.get("/api/v1/articles/", params=params, name="/api/v1/articles/")

    @task(3)
    def 기사_검색(self):
        """기사 검색 API"""
        keyword = random.choice(self.SEARCH_KEYWORDS)
        self.client.get(
            "/api/v1/articles/search",
            params={"q": keyword},
            name="/api/v1/articles/search",
        )

    @task(2)
    def 시장_지수_조회(self):
        """시장 지수 API"""
        self.client.get("/api/v1/market/indices", name="/api/v1/market/indices")

    @task(2)
    def 트렌딩_종목_조회(self):
        """트렌딩 종목 API"""
        self.client.get("/api/v1/market/trending", name="/api/v1/market/trending")

    @task(1)
    def 기사_상세_조회(self):
        """기사 상세 API (ID는 1~50 범위 가정)"""
        article_id = random.randint(1, 50)
        self.client.get(
            f"/api/v1/articles/{article_id}",
            name="/api/v1/articles/[id]",
        )


class AuthenticatedNewsUser(HttpUser):
    """인증 사용자 시나리오

    로그인 후 기사 탐색, 좋아요, 대시보드, 채팅 세션 조회를 수행합니다.
    """

    weight = 3  # 전체 사용자 중 30%
    wait_time = between(2, 5)

    # 테스트용 인증 토큰 (데모 계정)
    token = None

    def on_start(self):
        """사용자 세션 시작 시 로그인"""
        res = self.client.post(
            "/api/v1/auth/login",
            json={
                "email": "demo@aninews.kr",
                "password": "Demo1234!",
            },
            name="/api/v1/auth/login",
        )
        if res.status_code == 200:
            try:
                data = res.json()
                # JSON:API 응답에서 토큰 추출
                tokens = data.get("data", {}).get("tokens", data.get("data", {}))
                self.token = tokens.get("access_token", "")
            except Exception:
                self.token = ""

    @property
    def _auth_headers(self):
        """인증 헤더"""
        if self.token:
            return {"Authorization": f"Bearer {self.token}"}
        return {}

    @task(4)
    def 기사_목록_조회(self):
        """인증 사용자 기사 목록 (좋아요 상태 포함)"""
        self.client.get(
            "/api/v1/articles/",
            params={"sort": "latest", "page_size": 10},
            headers=self._auth_headers,
            name="/api/v1/articles/ [auth]",
        )

    @task(2)
    def 대시보드_조회(self):
        """개인 대시보드 조회"""
        self.client.get(
            "/api/v1/dashboard/",
            headers=self._auth_headers,
            name="/api/v1/dashboard/",
        )

    @task(1)
    def 채팅_세션_목록(self):
        """채팅 세션 목록 조회"""
        self.client.get(
            "/api/v1/chat/sessions",
            headers=self._auth_headers,
            name="/api/v1/chat/sessions",
        )

    @task(1)
    def 기사_좋아요_토글(self):
        """기사 좋아요 (POST → DELETE)"""
        article_id = random.randint(1, 30)
        # 좋아요
        self.client.post(
            f"/api/v1/articles/{article_id}/like",
            headers=self._auth_headers,
            name="/api/v1/articles/[id]/like [POST]",
        )
        # 좋아요 취소
        self.client.delete(
            f"/api/v1/articles/{article_id}/like",
            headers=self._auth_headers,
            name="/api/v1/articles/[id]/like [DELETE]",
        )

    @task(1)
    def 대시보드_통계_조회(self):
        """대시보드 요약 통계"""
        self.client.get(
            "/api/v1/dashboard/stats",
            headers=self._auth_headers,
            name="/api/v1/dashboard/stats",
        )
