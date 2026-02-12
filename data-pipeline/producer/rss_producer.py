"""RSS 뉴스 수집 프로듀서

RSS 피드에서 뉴스를 파싱하여 Kafka 토픽으로 전송하는 프로듀서.
단독 실행(standalone) 모드와 Django management command 연동 모드를 모두 지원한다.

사용법 (단독 실행):
    python -m producer.rss_producer                 # 전체 카테고리 수집
    python -m producer.rss_producer --category IT_science  # 특정 카테고리
    python -m producer.rss_producer --dry-run       # 수집만, 전송 안 함
    python -m producer.rss_producer --once          # 1회 수집 후 종료
"""

import argparse
import json
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, Generator, List, Optional, Set
from urllib.parse import urlparse

# 프로젝트 루트를 sys.path에 추가 (단독 실행 시)
_project_root = str(Path(__file__).resolve().parent.parent)
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

from common.logger import get_logger
import config

logger = get_logger("rss_producer")

# 선택적 의존 패키지 (모듈 레벨에서 import하여 테스트에서 패치 가능)
try:
    import feedparser
except ImportError:
    feedparser = None  # type: ignore

try:
    import requests
    from bs4 import BeautifulSoup
except ImportError:
    requests = None  # type: ignore
    BeautifulSoup = None  # type: ignore


# ============================================================
# RSS 피드 파서
# ============================================================


class RSSParser:
    """RSS 피드를 파싱하여 뉴스 항목을 추출한다."""

    def __init__(self, user_agent: str = "", timeout: int = 10):
        self.user_agent = user_agent
        self.timeout = timeout

    def parse_feed(self, url: str) -> Generator[Dict, None, None]:
        """RSS 피드 URL을 파싱하여 뉴스 항목을 제너레이터로 반환한다."""
        if feedparser is None or requests is None:
            logger.error("feedparser, requests 패키지가 필요합니다.")
            return

        try:
            # 1. requests로 먼저 가져오기 (User-Agent 헤더 필수)
            headers = {"User-Agent": self.user_agent or "Mozilla/5.0"}
            response = requests.get(url, headers=headers, timeout=self.timeout)
            response.raise_for_status()
            content = response.content
        except Exception as e:
            logger.warning("RSS 피드 다운로드 실패: %s — %s", url, e)
            return

        # 2. feedparser로 파싱 (문자열 전달)
        feed = feedparser.parse(content)

        if feed.bozo and not feed.entries:
            # XML 파싱 에러가 있어도 entries가 있으면 무시하고 진행
            logger.warning("RSS 피드 파싱 경고 (무시됨): %s — %s", url, feed.bozo_exception)

        if not feed.entries:
            logger.warning("RSS 피드에 항목이 없습니다: %s", url)
            return

        for entry in feed.entries:
            yield self._extract_entry(entry)

    def _extract_entry(self, entry) -> Dict:
        """feedparser entry에서 필요한 필드를 추출한다."""
        # published 날짜 파싱
        published = ""
        if hasattr(entry, "published_parsed") and entry.published_parsed:
            published = datetime(*entry.published_parsed[:6]).isoformat()
        elif hasattr(entry, "updated_parsed") and entry.updated_parsed:
            published = datetime(*entry.updated_parsed[:6]).isoformat()

        # 작성자 추출
        author = ""
        if hasattr(entry, "author"):
            author = entry.author
        elif hasattr(entry, "source") and hasattr(entry.source, "title"):
            author = entry.source.title

        # 요약문 HTML 태그 제거 및 정제
        summary_raw = getattr(entry, "summary", "")
        summary_clean = self._clean_html(summary_raw)

        return {
            "title": getattr(entry, "title", ""),
            "link": getattr(entry, "link", ""),
            "summary": summary_clean,
            "published": published,
            "author": author,
            "source_name": self._extract_source_name(entry),
        }

    def _clean_html(self, raw_html: str) -> str:
        """HTML 태그를 제거하고 텍스트만 추출한다."""
        if not raw_html:
            return ""
        if BeautifulSoup:
            soup = BeautifulSoup(raw_html, "html.parser")
            return soup.get_text(strip=True)
        return raw_html

    def _extract_source_name(self, entry) -> str:
        """RSS entry에서 뉴스 소스명을 추출한다."""
        if hasattr(entry, "source") and hasattr(entry.source, "title"):
            return entry.source.title
        return ""


# ============================================================
# 기사 본문 크롤러
# ============================================================


class ArticleCrawler:
    """기사 URL에서 본문을 크롤링한다."""

    def __init__(self, user_agent: str = "", timeout: int = 10, max_retries: int = 3):
        self.user_agent = user_agent
        self.timeout = timeout
        self.max_retries = max_retries

    def crawl(self, url: str) -> Dict[str, str]:
        """기사 URL에서 본문 텍스트와 카테고리를 추출한다.
        
        Returns:
            {"content": "...", "category": "..."}
        """
        if requests is None or BeautifulSoup is None:
            logger.error("requests, beautifulsoup4 패키지가 필요합니다")
            return {"content": "", "category": ""}

        # Google News URL 디코딩
        target_url = self._decode_google_news_url(url)
        if target_url != url:
            logger.debug("URL 디코딩: %s -> %s", url[:50], target_url[:50])

        headers = {"User-Agent": self.user_agent} if self.user_agent else {}

        for attempt in range(1, self.max_retries + 1):
            try:
                response = requests.get(
                    target_url, headers=headers, timeout=self.timeout, allow_redirects=True
                )
                response.raise_for_status()

                # 인코딩 처리 개선:
                # requests는 헤더에 charset이 없으면 ISO-8859-1(Latin-1)로 설정함.
                # 한국어 사이트는 보통 UTF-8 아니면 EUC-KR이므로, ISO-8859-1인 경우에만 자동 감지 사용.
                # (newsworks.co.kr 처럼 헤더가 UTF-8인데 apparent_encoding이 엉뚱하게 감지되는 경우 방지)
                if response.encoding == 'ISO-8859-1':
                    response.encoding = response.apparent_encoding

                soup = BeautifulSoup(response.text, "html.parser")
                content = self._extract_content(soup)
                category = self._extract_category(soup)
                image_url = self._extract_image_url(soup)
                return {"content": content, "category": category, "image_url": image_url}

            except Exception as e:
                logger.warning(
                    "본문 크롤링 실패 (시도 %d/%d): %s — %s",
                    attempt,
                    self.max_retries,
                    target_url,
                    e,
                )
                if attempt < self.max_retries:
                    time.sleep(1 * attempt)  # 지수 백오프

        return {"content": "", "category": ""}

    def _decode_google_news_url(self, url: str) -> str:
        """Google News RSS URL에서 실제 기사 URL을 추출한다."""
        if "news.google.com/rss/articles/" not in url:
            return url

        # 1. googlenewsdecoder 라이브러리 사용 (강력한 디코딩)
        try:
            from googlenewsdecoder import new_decoderv1
            decoded = new_decoderv1(url)
            if decoded.get("status"):
                return decoded["decoded_url"]
        except ImportError as e:
            if not getattr(self, "_warned_missing_decoder", False):
                logger.warning("googlenewsdecoder 라이브러리 로드 실패(상세): %s. 기본 디코딩을 시도합니다.", e)
                # 경고를 한 번만 출력하도록 플래그 설정
                self._warned_missing_decoder = True
        except Exception as e:
            logger.debug("googlenewsdecoder 실행 실패: %s", e)

        # 2. 기본 Base64 decoding (Fallback)
        try:
            base64_part = url.split("/articles/")[1].split("?")[0]
            # Base64 패딩 보정
            pad = len(base64_part) % 4
            if pad:
                base64_part += "=" * (4 - pad)
            
            import base64
            import re
            
            decoded = base64.urlsafe_b64decode(base64_part)
            # Protobuf 바이너리에서 URL 패턴(http/https) 검색
            # URL에 포함될 수 있는 문자: 영문, 숫자, -, ., /, %, _, ?, &, =, +, :
            urls = re.findall(rb'(https?://[\w\-\./%_?=&+:]+)', decoded)
            
            if urls:
                # 첫 번째 발견된 URL을 사용 (보통 원본 링크임)
                return urls[0].decode('utf-8', errors='ignore')
                
        except Exception as e:
            logger.warning("Google News URL 디코딩 실패(%s): %s", url[:30], e)
        
        return url

    def _extract_category(self, soup) -> str:
        """HTML에서 기사 카테고리(Breadcrumb)를 추출한다."""
        categories = []

        # 1. Meta tag (article:section) - 가장 표준적
        meta_section = soup.find("meta", property="article:section")
        if meta_section:
            content = meta_section.get('content', '').strip()
            if content:
                # 너무 긴 메타 태그는 제외 (설명문일 수 있음)
                if len(content) < 30:
                    categories.append(content)

        # 2. JSON-LD BreadcrumbList (구조화 데이터) - 정확도 높음
        try:
            scripts = soup.find_all('script', type='application/ld+json')
            for script in scripts:
                script_content = script.string
                if not script_content: continue
                
                try:
                    data = json.loads(script_content)
                except json.JSONDecodeError:
                    continue
                
                # 리스트 형태 처리
                if isinstance(data, list):
                    items = data
                else:
                    items = [data]
                    
                for item in items:
                    if item.get('@type') == 'BreadcrumbList':
                        crumb_list = item.get('itemListElement', [])
                        # Position 순 정렬
                        try:
                            crumb_list.sort(key=lambda x: int(x.get('position', 0)))
                        except (ValueError, TypeError):
                            pass
                            
                        names = [c.get('name') for c in crumb_list if c.get('name')]
                        if names:
                            # '홈'이나 'Home'은 제외하고 연결
                            filtered_names = [n for n in names if n not in ['홈', 'Home', 'HOME']]
                            if filtered_names:
                                categories.append(" > ".join(filtered_names))
        except Exception:
            pass

        # 3. CSS Selectors (일반적인 패턴)
        selectors = [
            ".location", ".breadcrumb", "#breadcrumb", ".path", 
            ".loc", ".navi", ".navigation", 
            "div[class*='breadcrumb']", "ul[class*='breadcrumb']",
            ".article_head .category", ".tit_view .cate"
        ]
        
        for selector in selectors:
            try:
                elements = soup.select(selector)
                for el in elements:
                    text = el.get_text(" > ", strip=True)
                    # 노이즈 필터링
                    if 2 < len(text) < 100 and "홈" not in text:
                        categories.append(text)
            except Exception:
                pass
        
        # 우선순위: JSON-LD > CSS > Meta (상세도 기준)
        # ' > '가 포함된 것(상세 경로)을 우선 선택
        for cat in categories:
            if " > " in cat:
                return cat
        
        # 없으면 짧은 것(메타태그 등) 중 첫 번째 반환
        if categories:
            return categories[0]
            
        return ""

    def _is_valid_image(self, url: str) -> bool:
        """이미지 URL의 유효성을 검사한다 (제외 키워드 포함)."""
        if not url or url.startswith("data:"):
            return False
            
        lower_url = url.lower()
        # 제외 대상 키워드
        exclude_keywords = [
            "logo", "icon", "banner", "button", "ad", "tracking", 
            "placeholder", "no_image", "default_thumb", "profile"
        ]
        if any(x in lower_url for x in exclude_keywords):
            return False
            
        return True

    def _extract_image_url(self, soup) -> str:
        """HTML에서 기사 대표 이미지(썸네일) URL을 추출한다."""
        # 1. Open Graph Image (가장 정확함)
        og_image = soup.find("meta", property="og:image")
        if og_image:
            image_url = og_image.get("content", "").strip()
            if self._is_valid_image(image_url):
                return image_url

        # 2. Twitter Image
        twitter_image = soup.find("meta", attrs={"name": "twitter:image"})
        if twitter_image:
            image_url = twitter_image.get("content", "").strip()
            if self._is_valid_image(image_url):
                return image_url

        # 3. 본문 내 첫 번째 큰 이미지 (Fallback)
        # 아이콘, 배너 광고 등을 피하기 위해 크기 속성이 있거나 본문 영역 내에 있는 것을 선호
        try:
            images = soup.find_all("img")
            for img in images:
                src = img.get("src", "")
                if not self._is_valid_image(src):
                    continue
                    
                # 너비/높이 속성이 있으면 확인 (작은 이미지는 제외)
                width = img.get("width")
                height = img.get("height")
                if width and width.isdigit() and int(width) < 200:
                    continue
                # height and height.isdigit() and int(height) < 200:
                if height and height.isdigit() and int(height) < 200:
                    continue
                
                # URL이 절대 경로인지 확인 (상대 경로일 경우 처리가 복잡해질 수 있음)
                if src.startswith("http"):
                    return src
        except Exception:
            pass

        return ""

    def _extract_content(self, soup) -> str:
        """HTML에서 기사 본문을 추출한다.

        4-Tier 전략:
          Tier 1 — 언론사별 정확한 본문 ID/class (threshold 50자)
          Tier 2 — 일반적인 본문 패턴 (threshold 100자)
          Tier 3 — <article> 태그 (threshold 100자)
          Tier 4 — <p> 태그 밀도 기반 (최후 수단)
        """
        # 불필요한 태그/요소 제거 (광고, 네비게이션, 스크립트 등)
        for tag in soup.find_all(
            ["script", "style", "nav", "footer", "header", "aside", "iframe", "form"]
        ):
            tag.decompose()

        # 사이드바, 위젯, 관련기사 영역 제거 (class 기반)
        # 주의: 너무 일반적인 키워드는 본문 div를 삭제할 수 있으므로 구체적으로 지정
        sidebar_classes = [
            "sidebar", "side-bar", "side_bar",
            "aside-content", "aside_content",
            "widget", "popular-news", "popular_news",
            "related-news", "related_news", "related-article",
            "recommend-news", "recommend_news",
            "ranking", "banner", "ad-box", "ad_box",
            "hotissue", "most_view", "most-view",
            "headline-list", "headline_list",
            "side-contents", "side_contents",
            "sec_body", "da_corp_body",  # 동아일보 사이드 위젯
        ]
        for tag in soup.find_all(True, class_=lambda x: x and any(
            cls in (x if isinstance(x, list) else x.split())
            for cls in sidebar_classes
        )):
            tag.decompose()

        # ── Tier 1: 언론사별 정확한 본문 영역 (최소 50자) ──
        tier1_selectors = [
            # KBS
            "#cont_newstext", ".detail-body", ".view_con_text",
            # 중앙일보
            "#article_body", ".article_body",
            # 한국경제
            "#articlebody",
            # 연합뉴스
            "#newsEndContents", ".story-news",
            # 한겨레
            ".article-text", ".text",
            # 노컷뉴스
            "#pnlContent",
            # 매일경제
            "#article_body",
            # 헤럴드경제
            "#articleText", "#category-1",
            # MBC
            "#iMNewsBody", ".news_cnt_detail_wrap", ".news_txt",
            # SBS
            ".w_article_cont .text_area", ".article_cont_area",
            # JTBC
            ".article_content",
            # 동아일보
            "#contents", ".article_txt", ".view_body",
            # 조선일보
            ".article-body__content", ".article__body",
            # 나우뉴스(서울신문)
            "#articleContent",
            # 일반
            "#articleBody", "#article-view-content-div",
        ]

        for selector in tier1_selectors:
            try:
                selected = soup.select_one(selector)
                if selected:
                    text = self._clean_text(selected)
                    if len(text) > 50:
                        return text
            except Exception:
                continue

        # ── Tier 2: 일반적인 본문 CSS 클래스 (최소 100자) ──
        tier2_selectors = [
            ".article_view", ".article-view", ".article-body",
            ".article-content", ".article_content",
            ".news_view", ".news_body", ".art_body",
            ".view_content", ".content_view", ".view_con_wrap",
            ".read_body", ".read_news_text",
            ".div_layout", ".post-content", ".entry-content",
            ".main-content", ".news-article",
        ]

        for selector in tier2_selectors:
            try:
                selected = soup.select_one(selector)
                if selected:
                    text = self._clean_text(selected)
                    if len(text) > 100:
                        return text
            except Exception:
                continue

        # ── Tier 3: <article> 태그 (최소 100자) ──
        article_tag = soup.find("article")
        if article_tag:
            text = self._clean_text(article_tag)
            if len(text) > 100:
                return text

        # ── Tier 4: <p> 태그 밀도 기반 (최후의 수단) ──
        # 노이즈성 짧은 문장은 무시하며, 본문 문단만 수집
        noise_markers = [
            "광고", "기자", "구독", "무단", "저작권", "제공합니다",
            "읽어주기", "AI 서비스", "댓글", "공유",
        ]
        paragraphs = soup.find_all("p")
        valid_paragraphs = []
        for p in paragraphs:
            text = p.get_text(strip=True)
            if len(text) < 30:
                continue
            if any(marker in text for marker in noise_markers):
                continue
            valid_paragraphs.append(text)
        
        if valid_paragraphs:
            combined = "\n\n".join(valid_paragraphs)
            return self._clean_joined_text(combined)
        
        # ── Tier 5: div 스캔 (JS 렌더링 사이트 대응) ──
        # 조선일보, 동아일보 등 <p> 태그 없이 JS로 렌더링되는 사이트 대응
        # id/class에 본문 관련 키워드가 있는 div 중 가장 긴 것을 선택
        content_keywords = ["text", "body", "cont", "article", "news"]
        best_div = None
        best_len = 0
        try:
            for div in soup.find_all(["div", "section"]):
                div_id = div.get("id", "") or ""
                div_classes = div.get("class", []) or []
                div_class = " ".join(div_classes) if isinstance(div_classes, list) else str(div_classes)
                combined = f"{div_id} {div_class}".lower()
                if not any(kw in combined for kw in content_keywords):
                    continue
                text = self._clean_text(div)
                if len(text) > best_len and len(text) > 100:
                    best_div = text
                    best_len = len(text)
        except Exception:
            pass
        
        if best_div:
            return best_div
        
        return ""

    def _clean_joined_text(self, text: str) -> str:
        """이미 join된 텍스트에 클리닝 로직을 적용한다."""
        import re
        import unicodedata

        text = unicodedata.normalize("NFKC", text)
        text = text.replace("\xa0", " ").replace("&nbsp;", " ").replace("NBSP", "")

        # Cut-off
        cutoff_keywords = [
            "이 기사 어땠나요", "연관기사", "관련 뉴스", "관련뉴스", "관련 기사",
            "많이 본 뉴스", "다른 기사 보기", "저작권자", "지금 뜨는 뉴스",
        ]
        for kw in cutoff_keywords:
            idx = text.find(kw)
            if idx != -1:
                text = text[:idx]
                break

        # Regex patterns
        patterns = [
            r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}',
            r'취재\s*:\s*.*', r'자료제공\s*:\s*.*',
            r'취재:.*자료제공:.*',
            r'.* 기자\s*$', r'.* 선임기자\s*$',
            r'^[가-힣]{2,5}\s?(선임)?기자\s*$',
            r'사진=.*', r'사진 제공=.*',
            r'Copyright .*', r'ⓒ .*',
            r'\[.*?\]',
            r'^저작권자 .*', r'.* 무단전재 .*',
        ]
        for pat in patterns:
            text = re.sub(pat, '', text, flags=re.MULTILINE | re.IGNORECASE)

        text = re.sub(r'\n\s*\n', '\n\n', text)
        return text.strip()

    def _clean_text(self, element) -> str:
        """HTML 요소에서 텍스트를 추출하고 불필요한 패턴을 제거한다."""
        if not element:
            return ""

        # 1. 내부의 불필요한 태그 추가 제거
        for tag in element.find_all(["script", "style", "iframe", "form", "button", "input", "textarea"]):
            tag.decompose()
            
        # 클래스명으로 광고/메타데이터 의심 요소 제거
        for tag in element.find_all(True, class_=lambda x: x and any(c in x for c in ["ad", "advertisement", "reporter", "date", "media", "link", "byline", "caption", "reaction", "comment"])):
            tag.decompose()

        text = element.get_text("\n", strip=True)
        
        # 1.5. NBSP 및 특수 공백 처리
        import unicodedata
        text = unicodedata.normalize("NFKC", text)
        text = text.replace("\xa0", " ").replace("&nbsp;", " ").replace("NBSP", "")

        # 2. Cut-off keywords (이 문구 이후로는 전부 삭제 - Footer)
        # 주의: 문장 중간에 끼어있어도 잘라버림
        cutoff_keywords_strong = [
            "이 기사 어땠나요", "연관기사", "관련 뉴스", "관련뉴스", "관련 기사", "많이 본 뉴스", 
            "당신의 의견을 남겨주세요", "좋아요 훌륭해요", "공감순", "최신순",
            "기자 프로필", "구독", "메일요청", "후속요청", "재생목록", "맨위로",
            "다른 기사 보기", "저작권자", "지금 뜨는 뉴스", "주요뉴스"
        ]
        
        # 2.5. Line-skip keywords (이 문구가 있는 줄만 삭제 - Header/Misc)
        skip_keywords = [
            "기사 스크랩", "공유", "댓글", "클린뷰", "프린트", "글자 크기", 
            "보내기", "이메일", "페이스북", "트위터", "카카오톡", "닫기", "close",
            "확대", "축소", "복사", "URL", "스크랩", "글자크기 설정",
            "다크모드", "폰트크기", "북마크", "공유하기", "기사반응",  # UI 버튼
        ]
        
        # 2.6. Line-contains keywords (이 문구가 포함된 줄 삭제 - 강력함)
        remove_if_contains = [
            "읽어주기 기능", "브라우저에서만 사용하실 수 있습니다",  # TTS 안내
            "AI 서비스", "OpenAI", "요약 내용은", "본문을 함께 읽어야",  # AI 요약 안내
            "배포 금지", "무단 전재", "재배포 금지",  # 권리/약관
            "동의하는 것으로 간주", "서비스이용정책",  # 약관
            "우리동네 소식통", "동영상을 퍼가면",  # 위젯/안내
            "기사 더보기", "무단전재", "많이 본KBS",  # 기타 찌꺼기
            "각 플랫폼에서", "글자크기",  # UI
            "폰트크기", "다크모드",  # UI 버튼
        ]
        
        lines = text.split('\n')
        cleaned_lines = []
        
        cut_mode = False
        for line in lines:
            stripped = line.strip()
            if not stripped:
                continue
            
            # Cut-off 체크 (Mid-line cut support)
            for kw in cutoff_keywords_strong:
                idx = line.find(kw)
                if idx != -1:
                    # 유효한 본문 중간에 우연히 섞일 가능성(ex: '구독경제') 배제 위해
                    # 키워드 앞에 공백이 없거나, 문장이 길면 조심해야 함.
                    # 하지만 '연관기사' 같은 건 강력하게 잘라도 됨.
                    if len(line) > 50 and kw in ["구독", "맨위로"]:
                        continue # 긴 문장 속 짧은 키워드는 스킵 (오탐 방지)

                    if idx > 0:
                        cleaned_lines.append(line[:idx].strip())
                    cut_mode = True
                    break
            
            if cut_mode:
                break
            
            # Skip 체크 (Exact Match)
            should_skip = False
            for kw in skip_keywords:
                if stripped == kw or stripped.lower() == kw.lower(): 
                    should_skip = True
                    break
            if should_skip:
                continue
                
            # Contains 체크 (Partial Match - 강력한 필터)
            for kw in remove_if_contains:
                if kw in stripped:
                    should_skip = True
                    break
            if should_skip:
                continue

            # 라인별 필터링
            if stripped.startswith("#"): continue
            if stripped.startswith("http"): continue
            if len(stripped) <= 1: continue  # 단일 문자 (폰트크기 버튼 '가' 등)
            if stripped in ["좋아요", "훌륭해요", "화나요", "후속요청", "재생목록"]: continue
            if stripped.endswith("기자"): continue
            
            # v4: 사진 캡션 필터링
            lower_stripped = stripped.lower()
            if lower_stripped.startswith("photo") or lower_stripped.startswith("사진"):
                if len(stripped) < 100: 
                    continue

            cleaned_lines.append(line)
        
        text = "\n".join(cleaned_lines)

        # 3. 텍스트 불필요 패턴 제거 (Regex)
        import re
        
        patterns = [
            r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}',  # 이메일
            r'트위터\s*:\s*.*', r'페이스북\s*:\s*.*',                  # SNS
            r'취재\s*:\s*.*', r'자료제공\s*:\s*.*',                 # 취재/자료제공 (시작부터 끝까지)
            r'취재:.*자료제공:.*',                                 # 붙어있는 경우 (강력 제거)
            r'.* 기자\s*$', r'.* 선임기자\s*$',                    # 기자 정보 (상세)
            r'.* 기자입니다\.$', r'.* 취재했습니다\.$', r'.* 기사를 썼습니다\.$', # 자기소개형 기자 바이오
            r'^[가-힣]{2,5}\s?(선임)?기자\s*$',                     # 이름+기자만 있는 줄
            r'사진=.*', r'사진 제공=.*',                          # 사진 출처
            r'Copyright .*', r'ⓒ .*',                           # 저작권
            r'Your browser does not support.*',                  # 오디오/비디오 지원 문구
            r'^audio$', r'^element\.$',                          # 오디오 UI 잔여물
            r'^\d{1,2}:\d{2}$',                                  # 재생 시간 (0:00)
            r'^본문$',                                           # "본문" 라벨
            r'기사를 읽어드립니다',                                 # TTS 문구
            r'등록 \d{4}-\d{2}-\d{2}.*', r'수정 \d{4}-\d{2}-\d{2}.*', # 날짜 정보
            r'^광고$', r'^\[광고\]',                              # 광고 문구
            r'\[.*?\]',                                         # 대괄호 포함 문구 (ex: [단독])
            r'^\d+\s*/\s*\d+$',                                  # 댓글 카운트 (0/300)
            r'^저작권자 .*', r'.* 무단전재 .*',                    # 저작권 추가 필터
        ]
        
        for pat in patterns:
            text = re.sub(pat, '', text, flags=re.MULTILINE | re.IGNORECASE)

        # 4. 공백 정리
        text = re.sub(r'\n\s*\n', '\n\n', text)
        
        return text.strip()


# ============================================================
# Kafka 프로듀서 래퍼 (confluent-kafka)
# ============================================================


class KafkaNewsProducer:
    """confluent-kafka 기반 뉴스 메시지 프로듀서.

    멱등성(idempotence)을 활성화하여 정확히 한 번(exactly-once) 전송을 보장한다.
    카테고리 코드를 파티션 키로 사용하여 같은 카테고리 기사가 동일 파티션에 저장된다.
    """

    def __init__(self, bootstrap_servers: str, topic: str):
        self.topic = topic
        self._producer = None
        self._bootstrap_servers = bootstrap_servers
        self._delivery_errors: List[str] = []

    def _get_producer(self):
        """confluent-kafka Producer를 지연 초기화한다."""
        if self._producer is None:
            try:
                from confluent_kafka import Producer
            except ImportError:
                logger.error("confluent-kafka 패키지가 필요합니다: pip install confluent-kafka")
                raise

            self._producer = Producer({
                'bootstrap.servers': self._bootstrap_servers,
                'acks': 'all',
                'retries': 3,
                'retry.backoff.ms': 1000,
                'enable.idempotence': True,
                'max.in.flight.requests.per.connection': 5,
                'compression.type': 'lz4',
                'linger.ms': 50,
                'batch.size': 65536,
                'delivery.timeout.ms': 30000,
            })
        return self._producer

    def _delivery_callback(self, err, msg):
        """메시지 전송 결과 콜백."""
        if err is not None:
            self._delivery_errors.append(str(err))
            logger.error("Kafka 전송 실패: %s", err)
        else:
            logger.debug(
                "Kafka 전송 성공: topic=%s, partition=%s, offset=%s",
                msg.topic(), msg.partition(), msg.offset(),
            )

    def send(self, message: Dict) -> bool:
        """단일 메시지를 Kafka 토픽으로 전송한다."""
        try:
            producer = self._get_producer()
            value = json.dumps(message, ensure_ascii=False).encode("utf-8")
            # 카테고리 코드를 파티션 키로 사용
            key = (message.get("category") or "unknown").encode("utf-8")

            self._delivery_errors.clear()
            producer.produce(
                self.topic,
                value=value,
                key=key,
                callback=self._delivery_callback,
            )
            # 즉시 전송 완료 대기
            producer.flush(timeout=10)

            return len(self._delivery_errors) == 0
        except Exception as e:
            logger.error("Kafka 전송 실패: %s", e)
            return False

    def flush(self):
        """버퍼에 남은 메시지를 모두 전송한다."""
        if self._producer:
            self._producer.flush()

    def close(self):
        """프로듀서를 종료한다."""
        if self._producer:
            self._producer.flush()
            self._producer = None


# ============================================================
# URL 중복 검사기
# ============================================================


class URLDeduplicator:
    """수집된 URL의 중복을 검사한다."""

    def __init__(self):
        # 메모리 기반 중복 검사용 세트
        self._seen_urls: Set[str] = set()
        self._lock = threading.Lock()

    def is_duplicate(self, url: str) -> bool:
        """URL이 이미 처리되었는지 확인한다."""
        normalized = self._normalize_url(url)
        with self._lock:
            if normalized in self._seen_urls:
                return True
            self._seen_urls.add(normalized)
            return False

    def add_existing_urls(self, urls: List[str]):
        """기존에 저장된 URL 목록을 중복 검사 세트에 추가한다."""
        with self._lock:
            for url in urls:
                self._seen_urls.add(self._normalize_url(url))

    def _normalize_url(self, url: str) -> str:
        """URL을 정규화한다 (쿼리 파라미터 정렬, 트레일링 슬래시 제거)."""
        parsed = urlparse(url)
        # 스킴 + 호스트 + 경로 (트레일링 슬래시 제거)
        normalized = f"{parsed.scheme}://{parsed.netloc}{parsed.path.rstrip('/')}"
        return normalized.lower()

    @property
    def seen_count(self) -> int:
        return len(self._seen_urls)


# ============================================================
# PostgreSQL 중복 검사기 (DB 기반)
# ============================================================


class PostgreSQLDeduplicator(URLDeduplicator):
    """PostgreSQL DB에서 기존 URL을 조회하여 중복 검사한다."""

    def __init__(self, db_config: Optional[Dict] = None):
        super().__init__()
        self._db_config = db_config

    def load_existing_urls(self):
        """DB에서 기존 기사 URL을 로드하여 중복 검사 세트에 추가한다."""
        if not self._db_config:
            logger.warning("DB 설정이 없어 기존 URL 로드를 건너뛱니다")
            return

        try:
            import psycopg2
        except ImportError:
            logger.warning("psycopg2 패키지가 없어 DB 중복 검사를 건너뛱니다")
            return

        try:
            conn = psycopg2.connect(
                host=self._db_config.get("host", "localhost"),
                port=self._db_config.get("port", "5432"),
                database=self._db_config.get("name", "custom_news"),
                user=self._db_config.get("user", "ssafy"),
                password=self._db_config.get("password", "ssafy"),
            )
            cursor = conn.cursor()
            cursor.execute("SELECT url FROM mynews_article WHERE deleted_at IS NULL")
            urls = [row[0] for row in cursor.fetchall()]
            self.add_existing_urls(urls)
            logger.info("DB에서 기존 URL %d건 로드 완료", len(urls))
            cursor.close()
            conn.close()
        except Exception as e:
            logger.warning("DB URL 로드 실패 (메모리 중복검사로 대체): %s", e)


# ============================================================
# RSS 뉴스 프로듀서 (메인 오케스트레이터)
# ============================================================


class RSSNewsProducer:
    """RSS 피드에서 뉴스를 수집하여 Kafka로 전송하는 프로듀서.

    Attributes:
        rss_feeds: 카테고리별 RSS 피드 URL 딕셔너리
        kafka_producer: Kafka 전송 인스턴스
        deduplicator: URL 중복 검사기
        parser: RSS 파싱기
        crawler: 기사 본문 크롤러
    """

    # 카테고리 매핑 (RSS Key -> 데이터셋 카테고리)
    CATEGORY_MAP = {
        "top_stories": "others",
        "IT_science": "IT·과학",
        "economy": "경제",
        "society": "사회",
        "life_culture": "생활문화",
        "world": "국제",
        "politics": "정치",
        "sports": "스포츠",
        "entertainment": "연예",
    }

    def __init__(
        self,
        rss_feeds: Dict[str, str],
        kafka_bootstrap_servers: str = "localhost:9092",
        kafka_topic: str = "news",
        db_config: Optional[Dict] = None,
        crawl_content: bool = False,
        user_agent: str = "",
        http_timeout: int = 10,
        http_max_retries: int = 3,
    ):
        self.rss_feeds = rss_feeds
        self.crawl_content = crawl_content

        self.parser = RSSParser(user_agent=user_agent, timeout=http_timeout)
        self.crawler = ArticleCrawler(
            user_agent=user_agent,
            timeout=http_timeout,
            max_retries=http_max_retries,
        )
        self.kafka_producer = KafkaNewsProducer(kafka_bootstrap_servers, kafka_topic)

        # DB 기반 중복 검사
        if db_config:
            self.deduplicator = PostgreSQLDeduplicator(db_config)
            self.deduplicator.load_existing_urls()
        else:
            self.deduplicator = URLDeduplicator()

    def collect_and_produce(
        self,
        category: Optional[str] = None,
        dry_run: bool = False,
    ) -> Dict[str, int]:
        """RSS 피드를 수집하고 Kafka로 전송한다.

        Args:
            category: 특정 카테고리만 수집 (None이면 전체)
            dry_run: True면 Kafka 전송 없이 수집 결과만 반환

        Returns:
            카테고리별 수집 건수 딕셔너리 + 요약 정보
        """
        # 수집 대상 카테고리 결정
        if category:
            if category not in self.rss_feeds:
                logger.error("알 수 없는 카테고리: %s (사용 가능: %s)", category, ", ".join(self.rss_feeds.keys()))
                return {"error": f"알 수 없는 카테고리: {category}"}
            feeds = {category: self.rss_feeds[category]}
        else:
            feeds = self.rss_feeds

        stats = {
            "total_parsed": 0,
            "total_new": 0,
            "total_sent": 0,
            "total_skipped": 0,
            "total_failed": 0,
            "by_category": {},
        }

        for cat_code, feed_url in feeds.items():
            # Dataset 카테고리 명으로 변환
            dataset_category = self.CATEGORY_MAP.get(cat_code, cat_code)
            logger.info("카테고리 수집 중: %s (%s) -> %s", cat_code, feed_url, dataset_category)

            cat_stats = self._collect_category(cat_code, feed_url, dry_run, dataset_category)
            stats["by_category"][cat_code] = cat_stats
            stats["total_parsed"] += cat_stats["parsed"]
            stats["total_new"] += cat_stats["new"]
            stats["total_sent"] += cat_stats["sent"]
            stats["total_skipped"] += cat_stats["skipped"]
            stats["total_failed"] += cat_stats["failed"]

        return stats

    def _collect_category(
        self, category_key: str, feed_url: str, dry_run: bool, dataset_category: str
    ) -> Dict[str, int]:
        """단일 카테고리의 RSS 피드를 수집한다."""
        logger.info("[%s] RSS 피드 수집 시작: %s", category_key, feed_url[:80])

        cat_stats = {
            "parsed": 0,
            "new": 0,
            "sent": 0,
            "skipped": 0,
            "skipped_old": 0,
            "skipped_dup": 0,
            "failed": 0,
        }

        for item in self.parser.parse_feed(feed_url):
            cat_stats["parsed"] += 1

            # URL 중복 검사
            if not item.get("link"):
                cat_stats["skipped"] += 1
                continue

            # 날짜 필터링 (너무 오래된 기사 스킵)
            published_str = item.get("published")
            if not published_str:
                # 날짜 없으면 스킵 (최신순 보장 위해)
                cat_stats["skipped"] += 1
                continue

            try:
                pub_date = datetime.fromisoformat(published_str)
                # 타임존 정보가 있으면 제거 (naive comparison)
                if pub_date.tzinfo:
                    pub_date = pub_date.replace(tzinfo=None)
                
                # 현재 시간과의 차이 계산 (UTC 기준)
                now_utc = datetime.utcnow()
                age = now_utc - pub_date
                max_age = getattr(config, "RSS_MAX_AGE_HOURS", 24)
                
                if age.total_seconds() > max_age * 3600:
                    if cat_stats["skipped_old"] < 3: # 디버깅용 로그 (처음 3개만)
                        logger.info("오래된 기사 스킵(DEBUG): %s | Pub: %s | Now: %s | Age: %.1fh | Max: %dh", 
                                     item.get("title", "")[:15], pub_date, now_utc, age.total_seconds() / 3600, max_age)
                    cat_stats["skipped"] += 1
                    cat_stats["skipped_old"] += 1
                    continue
                
                valid_published = pub_date.isoformat()
            except Exception as e:
                # 날짜 파싱 실패 시 안전하게 스킵
                logger.debug("날짜 파싱 실패(스킵): %s - %s", published_str, e)
                cat_stats["skipped"] += 1
                cat_stats["skipped_old"] += 1
                continue

            if self.deduplicator.is_duplicate(item["link"]):
                cat_stats["skipped"] += 1
                cat_stats["skipped_dup"] += 1
                continue

            cat_stats["new"] += 1

            link = item["link"]
            
            # 기사 본문 크롤링 (옵션)
            message = {}
            if self.crawl_content:
                # 3. 기사 본문 및 이미지 크롤링
                crawled_data = self.crawler.crawl(link)
                content = crawled_data.get("content", "")
                image_url = crawled_data.get("image_url", "")
                
                # 디버깅용 로그 추가
                if image_url:
                    logger.info("  [DEBUG] 이미지 추출 성공: %s", image_url)
                else:
                    logger.debug("  [DEBUG] 이미지 추출 실패(empty): %s", link)
                
                # 상세 카테고리 (Breadcrumb) 저장 -> category_str 필드에 매핑
                category_str = crawled_data.get("category", "")

                if not content:
                    logger.warning("본문 추출 실패 (건너뜀): %s", link)
                    cat_stats["skipped"] += 1 # 본문 없으면 스킵
                    continue

                # 4. 메시지 생성
                message = {
                    "title": item["title"],
                    "link": link,
                    "summary": item["summary"],
                    "content": content,
                    "published": valid_published or datetime.now().isoformat(),
                    "author": item["author"],
                    "source_name": item["source_name"],
                    "category": dataset_category, # RSS 피드에서 얻은 대분류 카테고리
                    "category_str": category_str, # 크롤링으로 얻은 상세 카테고리
                    "image_url": image_url,
                    "collected_at": datetime.now().isoformat(),
                }
            else:
                # 본문 크롤링을 하지 않는 경우, RSS 피드 정보만으로 메시지 생성
                message = {
                    "title": item["title"],
                    "link": link,
                    "summary": item["summary"],
                    "content": item.get("description", ""), # RSS description을 content로 사용
                    "published": valid_published or datetime.now().isoformat(),
                    "author": item["author"],
                    "source_name": item["source_name"],
                    "category": dataset_category,
                    "category_str": "", # 본문 크롤링 안하면 상세 카테고리 없음
                    "image_url": "", # 본문 크롤링 안하면 이미지 URL 없음
                    "collected_at": datetime.now().isoformat(),
                }

            if dry_run:
                logger.info(
                    "  [DRY-RUN] %s - %s (Cat: %s)", 
                    message["title"][:30], 
                    message["link"][:50],
                    message.get("category_str", "N/A")
                )
                cat_stats["sent"] += 1
            else:
                if self.kafka_producer.send(message):
                    cat_stats["sent"] += 1
                else:
                    cat_stats["failed"] += 1

        logger.info(
            "[%s] 수집 완료: 파싱 %d건, 신규 %d건, 전송 %d건, 스킵 %d건(오래됨:%d, 중복:%d), 실패 %d건",
            category_key,
            cat_stats["parsed"],
            cat_stats["new"],
            cat_stats["sent"],
            cat_stats["skipped"],
            cat_stats.get("skipped_old", 0),
            cat_stats.get("skipped_dup", 0),
            cat_stats["failed"],
        )
        return cat_stats

    def run_loop(
        self,
        category: Optional[str] = None,
        interval: int = 300,
        dry_run: bool = False,
    ):
        """주기적으로 RSS 피드를 수집하는 루프를 실행한다.

        Args:
            category: 특정 카테고리만 수집
            interval: 수집 간격 (초)
            dry_run: 전송 없이 수집만
        """
        logger.info("RSS 수집 루프 시작 (간격: %d초, dry_run: %s)", interval, dry_run)

        try:
            while True:
                stats = self.collect_and_produce(category=category, dry_run=dry_run)
                logger.info(
                    "수집 사이클 완료: 신규 %d건 / 전체 파싱 %d건",
                    stats.get("total_new", 0),
                    stats.get("total_parsed", 0),
                )
                logger.info("다음 수집까지 %d초 대기...", interval)
                time.sleep(interval)
        except KeyboardInterrupt:
            logger.info("사용자 중단 (Ctrl+C)")
        finally:
            self.kafka_producer.close()
            logger.info("프로듀서 종료")

    def close(self):
        """리소스를 정리한다."""
        self.kafka_producer.close()


# ============================================================
# CLI 엔트리포인트
# ============================================================


def main():
    """커맨드라인에서 직접 실행 시 엔트리포인트."""
    import config

    parser = argparse.ArgumentParser(description="RSS 뉴스 수집 프로듀서")
    parser.add_argument(
        "--category",
        type=str,
        default=None,
        help="수집할 카테고리 코드 (미지정 시 전체)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="실제 Kafka 전송 없이 수집 결과만 출력",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="1회 수집 후 종료 (기본: 루프 실행)",
    )
    parser.add_argument(
        "--skip-crawl",
        action="store_true",
        help="본문 및 이미지 크롤링을 건너뜁니다. (기본값: 크롤링 수행)",
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=config.RSS_POLL_INTERVAL,
        help=f"수집 간격 초 (기본: {config.RSS_POLL_INTERVAL})",
    )

    args = parser.parse_args()

    # DB 설정
    db_config = {
        "host": config.DB_HOST,
        "port": config.DB_PORT,
        "name": config.DB_NAME,
        "user": config.DB_USERNAME,
        "password": config.DB_PASSWORD,
    }

    producer = RSSNewsProducer(
        rss_feeds=config.RSS_FEEDS,
        kafka_bootstrap_servers=config.KAFKA_BOOTSTRAP_SERVERS,
        kafka_topic=config.KAFKA_TOPIC_NEWS,
        db_config=db_config,
        crawl_content=not args.skip_crawl,
        user_agent=config.HTTP_USER_AGENT,
        http_timeout=config.HTTP_TIMEOUT,
        http_max_retries=config.HTTP_MAX_RETRIES,
    )

    if args.once:
        stats = producer.collect_and_produce(
            category=args.category, dry_run=args.dry_run
        )
        _print_stats(stats)
        producer.close()
    else:
        producer.run_loop(
            category=args.category,
            interval=args.interval,
            dry_run=args.dry_run,
        )


def _print_stats(stats: Dict):
    """수집 통계를 출력한다."""
    print("\n" + "=" * 50)
    print("RSS 수집 결과")
    print("=" * 50)
    print(f"  전체 파싱:  {stats.get('total_parsed', 0):,}건")
    print(f"  신규 수집:  {stats.get('total_new', 0):,}건")
    print(f"  전송 성공:  {stats.get('total_sent', 0):,}건")
    print(f"  중복 스킵:  {stats.get('total_skipped', 0):,}건")
    print(f"  전송 실패:  {stats.get('total_failed', 0):,}건")
    print("-" * 50)
    for cat, cat_stats in stats.get("by_category", {}).items():
        print(f"  [{cat}] 파싱: {cat_stats['parsed']}, 신규: {cat_stats['new']}, 전송: {cat_stats['sent']}")
    print("=" * 50)


if __name__ == "__main__":
    # Windows 콘솔 인코딩 호환성 패치
    import sys
    if sys.platform.startswith('win'):
        try:
            sys.stdout.reconfigure(encoding='utf-8')
            sys.stderr.reconfigure(encoding='utf-8')
        except Exception:
            pass
            
    main()
