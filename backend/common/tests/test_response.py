"""공통 응답 래퍼 단위 테스트"""

from unittest.mock import MagicMock

from django.test import TestCase

from common.response import error_response, paginated_response, success_response


class SuccessResponseTest(TestCase):
    """success_response 함수 검증"""

    def test_기본_성공_응답(self):
        """data만 전달해도 올바른 응답 구조를 반환한다"""
        resp = success_response({"key": "value"})
        self.assertEqual(resp.status_code, 200)
        data = resp.data
        self.assertTrue(data["success"])
        self.assertEqual(data["data"]["key"], "value")
        self.assertIn("meta", data)
        self.assertIn("timestamp", data["meta"])

    def test_커스텀_상태코드(self):
        """status_code를 지정하면 해당 코드로 응답한다"""
        resp = success_response({"id": 1}, status_code=201)
        self.assertEqual(resp.status_code, 201)

    def test_메시지_포함(self):
        """message를 전달하면 응답에 포함된다"""
        resp = success_response({}, message="완료")
        self.assertIn("message", resp.data)
        self.assertEqual(resp.data["message"], "완료")

    def test_메시지_없으면_미포함(self):
        """message가 None이면 응답에 포함되지 않는다"""
        resp = success_response({})
        self.assertNotIn("message", resp.data)

    def test_추가_메타_병합(self):
        """meta를 전달하면 기본 메타에 병합된다"""
        resp = success_response({}, meta={"extra": "info"})
        self.assertEqual(resp.data["meta"]["extra"], "info")
        self.assertIn("timestamp", resp.data["meta"])

    def test_request에서_request_id_추출(self):
        """request 객체에서 request_id를 추출한다"""
        mock_request = MagicMock()
        mock_request.request_id = "req_abc123"
        resp = success_response({}, request=mock_request)
        self.assertEqual(resp.data["meta"]["request_id"], "req_abc123")

    def test_request_없으면_request_id_None(self):
        """request가 None이면 request_id는 None이다"""
        resp = success_response({})
        self.assertIsNone(resp.data["meta"]["request_id"])


class ErrorResponseTest(TestCase):
    """error_response 함수 검증"""

    def test_기본_에러_응답(self):
        """에러 코드와 메시지가 올바르게 포함된다"""
        resp = error_response("TEST_ERROR", "테스트 에러")
        self.assertEqual(resp.status_code, 400)
        data = resp.data
        self.assertFalse(data["success"])
        self.assertEqual(data["error"]["code"], "TEST_ERROR")
        self.assertEqual(data["error"]["message"], "테스트 에러")

    def test_커스텀_상태코드(self):
        resp = error_response("NOT_FOUND", "없음", status_code=404)
        self.assertEqual(resp.status_code, 404)

    def test_details_포함(self):
        """details를 전달하면 에러 정보에 포함된다"""
        details = [{"field": "email", "message": "필수"}]
        resp = error_response("VALIDATION", "검증 실패", details=details)
        self.assertEqual(resp.data["error"]["details"], details)

    def test_details_없으면_미포함(self):
        """details가 None이면 에러 정보에 포함되지 않는다"""
        resp = error_response("ERR", "에러")
        self.assertNotIn("details", resp.data["error"])

    def test_meta_포함(self):
        """에러 응답에도 meta가 포함된다"""
        resp = error_response("ERR", "에러")
        self.assertIn("meta", resp.data)
        self.assertIn("timestamp", resp.data["meta"])


class PaginatedResponseTest(TestCase):
    """paginated_response 함수 검증"""

    def test_기본_페이지네이션_응답(self):
        """data와 pagination이 올바르게 포함된다"""
        pagination = {
            "type": "offset",
            "current_page": 1,
            "per_page": 20,
            "total_pages": 5,
            "total_count": 100,
        }
        resp = paginated_response([{"id": 1}], pagination)
        self.assertEqual(resp.status_code, 200)
        data = resp.data
        self.assertTrue(data["success"])
        self.assertEqual(data["pagination"]["type"], "offset")
        self.assertEqual(data["pagination"]["total_count"], 100)

    def test_links_포함(self):
        """links를 전달하면 _links 키로 응답에 포함된다"""
        pagination = {"type": "cursor"}
        links = {"next": "/api/articles?cursor=abc"}
        resp = paginated_response([], pagination, links=links)
        self.assertIn("_links", resp.data)
        self.assertEqual(resp.data["_links"]["next"], "/api/articles?cursor=abc")

    def test_links_없으면_미포함(self):
        """links가 None이면 _links가 응답에 포함되지 않는다"""
        resp = paginated_response([], {"type": "cursor"})
        self.assertNotIn("_links", resp.data)
