"""dashboard API 엔드포인트 테스트"""

from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from accounts.factories import UserFactory
from articles.factories import ArticleFactory, CategoryFactory, LikeInteractionFactory, ReadInteractionFactory
from chat.factories import ChatMessageFactory, ChatSessionFactory


# ============================================================
# 대시보드 뷰 테스트
# ============================================================


class DashboardViewTest(TestCase):
    """GET /api/v1/dashboard/ 대시보드 조회 테스트"""

    def setUp(self):
        self.client = APIClient()
        self.url = reverse("dashboard:dashboard")
        self.user = UserFactory()

    def test_미인증_사용자_401(self):
        """미인증 사용자는 401을 반환받는다"""
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_대시보드_조회_성공(self):
        """인증 사용자가 대시보드를 조회한다"""
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        data = response.data["data"]
        self.assertIn("category_preferences", data)
        self.assertIn("keyword_preferences", data)
        self.assertIn("reading_history", data)
        self.assertIn("liked_articles", data)
        self.assertIn("chat_stats", data)

    def test_카테고리_선호도_포함(self):
        """좋아요 기반 카테고리 선호도가 포함된다"""
        cat = CategoryFactory(code="dash_tech", name="기술")
        article = ArticleFactory(category=cat, url="https://dash.test/1")
        LikeInteractionFactory(user=self.user, article=article)
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url)
        prefs = response.data["data"]["category_preferences"]
        self.assertIn("기술", prefs)

    def test_좋아요_기사_포함(self):
        """좋아요한 기사 목록이 포함된다"""
        article = ArticleFactory(
            title="좋아요 기사", url="https://dash.test/like"
        )
        LikeInteractionFactory(user=self.user, article=article)
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url)
        liked = response.data["data"]["liked_articles"]
        self.assertEqual(len(liked), 1)

    def test_채팅_통계_포함(self):
        """채팅 세션/메시지 통계가 포함된다"""
        session = ChatSessionFactory(user=self.user)
        ChatMessageFactory(session=session)
        ChatMessageFactory(session=session)
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url)
        stats = response.data["data"]["chat_stats"]
        self.assertEqual(stats["total_sessions"], 1)
        self.assertEqual(stats["total_messages"], 2)

    def test_빈_데이터_대시보드(self):
        """데이터가 없는 새 사용자도 정상 조회된다"""
        new_user = UserFactory()
        self.client.force_authenticate(user=new_user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data["data"]
        self.assertEqual(data["category_preferences"], {})
        self.assertEqual(data["liked_articles"], [])


# ============================================================
# 대시보드 통계 뷰 테스트
# ============================================================


class DashboardStatsViewTest(TestCase):
    """GET /api/v1/dashboard/stats 대시보드 통계 조회 테스트"""

    def setUp(self):
        self.client = APIClient()
        self.url = reverse("dashboard:dashboard-stats")
        self.user = UserFactory()

    def test_미인증_사용자_401(self):
        """미인증 사용자는 401을 반환받는다"""
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_통계_조회_성공(self):
        """인증 사용자가 통계를 조회한다"""
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data["data"]
        self.assertIn("total_read", data)
        self.assertIn("total_liked", data)
        self.assertIn("top_category", data)
        self.assertIn("top_keyword", data)

    def test_읽은_기사_수(self):
        """total_read에 읽은 기사 수가 반영된다"""
        article1 = ArticleFactory(url="https://stats.test/1")
        article2 = ArticleFactory(url="https://stats.test/2")
        ReadInteractionFactory(user=self.user, article=article1)
        ReadInteractionFactory(user=self.user, article=article2)
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url)
        self.assertEqual(response.data["data"]["total_read"], 2)

    def test_좋아요_수(self):
        """total_liked에 좋아요 수가 반영된다"""
        article = ArticleFactory(url="https://stats.test/like")
        LikeInteractionFactory(user=self.user, article=article)
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url)
        self.assertEqual(response.data["data"]["total_liked"], 1)

    def test_주요_카테고리(self):
        """top_category에 가장 많이 좋아요한 카테고리가 반영된다"""
        cat = CategoryFactory(code="stats_tech", name="기술")
        for i in range(3):
            article = ArticleFactory(category=cat, url=f"https://stats.test/cat{i}")
            LikeInteractionFactory(user=self.user, article=article)
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.url)
        self.assertEqual(response.data["data"]["top_category"], "기술")
