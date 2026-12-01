"""ORBITX - Multi-Source Search (Google News RSS + Wikipedia) and Fetching Service."""

from __future__ import annotations

import logging
import re
import time
from typing import Any, Dict, List
from urllib.parse import quote, urlparse

from bs4 import BeautifulSoup
import requests


logger = logging.getLogger("ORBITX.SearchService")


class SearchService:
    """Search Google News RSS and Wikipedia, rank sources, and fetch pages."""

    RSS_URL = "https://news.google.com/rss/search"
    WIKIPEDIA_API_TEMPLATE = "https://{lang}.wikipedia.org/w/api.php"

    OFFICIAL_DOMAINS = {
        "python.org",
        "docs.python.org",
        "developer.mozilla.org",
        "docs.github.com",
        "learn.microsoft.com",
        "developers.google.com",
        "docs.oracle.com",
        "ftc.gov",
        "cisa.gov",
        "nist.gov",
    }

    RESEARCH_DOMAINS = {
        "arxiv.org",
        "doi.org",
        "acm.org",
        "ieee.org",
        "nature.com",
        "science.org",
        "springer.com",
        "sciencedirect.com",
        "pubmed.ncbi.nlm.nih.gov",
        "wikipedia.org",
    }

    LOWER_PRIORITY_DOMAINS = {
        "grokipedia.com",
    }

    ARABIC_STOPWORDS = {
        "في",
        "من",
        "إلى",
        "على",
        "عن",
        "مع",
        "أو",
        "و",
        "ثم",
        "ما",
        "ماذا",
        "كيف",
        "لماذا",
        "متى",
        "أين",
        "هل",
        "هذا",
        "هذه",
        "ذلك",
        "تلك",
        "الذي",
        "التي",
        "الذين",
        "أهم",
        "أحدث",
        "بين",
        "حول",
        "ضمن",
        "بشكل",
        "بعض",
        "كل",
    }

    ENGLISH_STOPWORDS = {
        "the",
        "and",
        "for",
        "with",
        "from",
        "that",
        "this",
        "what",
        "which",
        "how",
        "why",
        "when",
        "where",
        "are",
        "was",
        "were",
        "been",
        "being",
        "have",
        "has",
        "had",
        "into",
        "about",
        "between",
        "latest",
        "key",
        "most",
    }

    def __init__(
        self,
        max_results: int = 5,
        timeout: int = 20,
        session: Any = None,
        max_retries: int = 2,
        retry_delay: float = 1.0,
    ) -> None:
        self.max_results = max_results
        self.timeout = timeout
        self.session = session or requests.Session()
        self.max_retries = max(0, max_retries)
        self.retry_delay = max(0.0, retry_delay)

        self.headers = {
            "User-Agent": (
                "ORBITX-ResearchBot/1.0 "
                "(Mozilla/5.0; +https://github.com/k6nji/ORBITX)"
            ),
            "Accept-Language": "en-US,en;q=0.9,ar;q=0.8",
        }

    @staticmethod
    def _valid_url(url: str) -> bool:
        try:
            parsed = urlparse(url)
            return parsed.scheme in ("http", "https") and bool(parsed.netloc)
        except (TypeError, ValueError):
            return False

    @staticmethod
    def _get_domain(url: str) -> str:
        try:
            hostname = (urlparse(url).hostname or "").lower().strip(".")
            if hostname.startswith("www."):
                hostname = hostname[4:]
            return hostname
        except (TypeError, ValueError):
            return ""

    @classmethod
    def _is_google_news_url(cls, url: str) -> bool:
        domain = cls._get_domain(url)
        return domain == "news.google.com" or domain.endswith(".news.google.com")

    @staticmethod
    def _matches_domain(domain: str, trusted_domain: str) -> bool:
        return domain == trusted_domain or domain.endswith("." + trusted_domain)

    @classmethod
    def _source_priority(cls, url: str) -> int:
        """Ranking heuristic, not a factual trust score."""
        domain = cls._get_domain(url)
        if not domain:
            return 4
        if any(cls._matches_domain(domain, item) for item in cls.LOWER_PRIORITY_DOMAINS):
            return 4
        if any(cls._matches_domain(domain, item) for item in cls.OFFICIAL_DOMAINS):
            return 0
        if domain.endswith(".gov"):
            return 0
        if domain.endswith(".edu"):
            return 1
        if any(cls._matches_domain(domain, item) for item in cls.RESEARCH_DOMAINS):
            return 1
        if domain.startswith(("docs.", "developer.")):
            return 2
        return 3

    @staticmethod
    def _detect_wiki_lang(query: str) -> str:
        """Choose Arabic Wikipedia if Arabic script is present, otherwise English."""
        return "ar" if re.search(r"[\u0600-\u06FF]", query) else "en"

    @staticmethod
    def _is_arabic_text(text: str) -> bool:
        """Return True if Arabic characters are present in text."""
        return bool(re.search(r"[\u0600-\u06FF]", text or ""))

    @classmethod
    def _extract_query_keywords(cls, query: str) -> List[str]:
        """Extract meaningful keywords from the query for lightweight relevance filtering."""
        tokens = re.findall(r"[\u0600-\u06FF]{2,}|[A-Za-z0-9_.-]{2,}", str(query or "").lower())
        keywords: List[str] = []
        for token in tokens:
            normalized = re.sub(r"^ال", "", token) if cls._is_arabic_text(token) else token
            if token in cls.ARABIC_STOPWORDS or normalized in cls.ARABIC_STOPWORDS:
                continue
            if token in cls.ENGLISH_STOPWORDS:
                continue
            if normalized and normalized not in keywords:
                keywords.append(normalized)
        return keywords

    @classmethod
    def _is_relevant_to_query(cls, query: str, item: Dict[str, Any]) -> bool:
        """Check whether a candidate source shares meaningful keywords with the query."""
        keywords = cls._extract_query_keywords(query)
        if not keywords:
            return True

        haystack = " ".join(
            [
                str(item.get("title") or ""),
                str(item.get("snippet") or ""),
                str(item.get("url") or ""),
            ]
        ).lower()

        return any(kw in haystack for kw in keywords)

    def _get_with_retries(self, url: str, **kwargs: Any) -> Any:
        """Send an HTTP request with limited retries."""
        total_attempts = self.max_retries + 1

        for attempt in range(1, total_attempts + 1):
            try:
                return self.session.get(url, **kwargs)
            except requests.RequestException:
                if attempt >= total_attempts:
                    raise
                delay = self.retry_delay * (2 ** (attempt - 1))
                logger.warning(
                    "Request failed. Retrying (%s/%s) in %.1f seconds.",
                    attempt,
                    self.max_retries,
                    delay,
                )
                time.sleep(delay)

        raise requests.RequestException("Request failed.")

    def _search_google_news(self, query: str) -> List[Dict[str, Any]]:
        """Search Google News RSS and return normalized source items."""
        is_ar = self._is_arabic_text(query)
        params = (
            {
                "q": query,
                "hl": "ar",
                "gl": "SA",
                "ceid": "SA:ar",
            }
            if is_ar
            else {
                "q": query,
                "hl": "en-US",
                "gl": "US",
                "ceid": "US:en",
            }
        )

        response = self._get_with_retries(
            self.RSS_URL,
            params=params,
            headers=self.headers,
            timeout=self.timeout,
        )
        response.raise_for_status()

        soup = BeautifulSoup(response.content, "xml")
        items = soup.find_all("item")

        results: List[Dict[str, Any]] = []
        for item in items:
            title_tag = item.find("title")
            link_tag = item.find("link")
            source_tag = item.find("source")
            description_tag = item.find("description")
            date_tag = item.find("pubDate")

            title = title_tag.get_text(" ", strip=True) if title_tag else ""
            url = link_tag.get_text(strip=True) if link_tag else ""

            if not title or not self._valid_url(url):
                continue

            publisher = (
                source_tag.get_text(" ", strip=True)
                if source_tag
                else self._get_domain(url)
            )
            publisher_url = source_tag.get("url", "") if source_tag else ""

            description = ""
            if description_tag:
                description = BeautifulSoup(
                    description_tag.get_text(),
                    "html.parser",
                ).get_text(" ", strip=True)

            priority_url = (
                publisher_url if self._valid_url(publisher_url) else url
            )

            results.append(
                {
                    "title": title,
                    "url": url,
                    "publisher": publisher,
                    "publisher_url": publisher_url,
                    "snippet": description,
                    "published_at": (
                        date_tag.get_text(strip=True) if date_tag else ""
                    ),
                    "search_status": "found",
                    "fetch_status": "not_attempted",
                    "verified": False,
                    "source_priority": self._source_priority(priority_url),
                }
            )

        return results

    def _search_wikipedia(self, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        """Search Wikipedia via MediaWiki Action API as a free fallback/supplement."""
        lang = self._detect_wiki_lang(query)
        api_url = self.WIKIPEDIA_API_TEMPLATE.format(lang=lang)
        base_page_url = f"https://{lang}.wikipedia.org/wiki/"

        response = self._get_with_retries(
            api_url,
            params={
                "action": "query",
                "list": "search",
                "srsearch": query,
                "srlimit": max(1, min(limit, 10)),
                "format": "json",
                "utf8": 1,
            },
            headers=self.headers,
            timeout=self.timeout,
        )
        response.raise_for_status()

        data = response.json()
        search_items = (data.get("query") or {}).get("search") or []

        results: List[Dict[str, Any]] = []
        for entry in search_items:
            title = str(entry.get("title") or "").strip()
            if not title:
                continue

            slug = quote(title.replace(" ", "_"), safe="():/@!$&'*+,;=-._~")
            url = f"{base_page_url}{slug}"
            if not self._valid_url(url):
                continue

            raw_snippet = str(entry.get("snippet") or "")
            snippet = BeautifulSoup(raw_snippet, "html.parser").get_text(
                " ", strip=True
            )
            timestamp = str(entry.get("timestamp") or "")

            results.append(
                {
                    "title": title,
                    "url": url,
                    "publisher": f"Wikipedia ({lang.upper()})",
                    "publisher_url": f"https://{lang}.wikipedia.org",
                    "snippet": snippet,
                    "published_at": timestamp,
                    "search_status": "found",
                    "fetch_status": "not_attempted",
                    "verified": False,
                    "source_priority": self._source_priority(url),
                }
            )

        return results

    def search(self, query: str) -> Dict[str, Any]:
        """Search Google News RSS with automatic Wikipedia fallback."""
        query = str(query).strip()
        if not query:
            raise ValueError("Search query must not be empty.")

        logger.info("Starting multi-source search | Query: %s", query)

        combined: List[Dict[str, Any]] = []
        seen_urls = set()
        errors: List[str] = []
        used_providers: List[str] = []

        # 1. Google News RSS
        try:
            rss_results = self._search_google_news(query)
            used_providers.append("google_news_rss")
            for src in rss_results:
                if src["url"] not in seen_urls:
                    seen_urls.add(src["url"])
                    combined.append(src)
        except requests.RequestException as exc:
            logger.warning("Google News RSS request failed | Query: %s", query)
            errors.append(f"Google News RSS: {type(exc).__name__}: {exc}")
        except Exception as exc:
            logger.warning("Unexpected RSS search error | Query: %s", query)
            errors.append(f"Google News RSS: {type(exc).__name__}: {exc}")

        # 2. Wikipedia fallback when RSS yields too few results
        if len(combined) < self.max_results:
            try:
                wiki_results = self._search_wikipedia(
                    query, limit=self.max_results
                )
                used_providers.append("wikipedia")
                for src in wiki_results:
                    if src["url"] not in seen_urls:
                        seen_urls.add(src["url"])
                        combined.append(src)
            except requests.RequestException as exc:
                logger.warning("Wikipedia search failed | Query: %s", query)
                errors.append(f"Wikipedia: {type(exc).__name__}: {exc}")
            except Exception as exc:
                logger.warning("Unexpected Wikipedia search error | Query: %s", query)
                errors.append(f"Wikipedia: {type(exc).__name__}: {exc}")

        relevant = [src for src in combined if self._is_relevant_to_query(query, src)]
        candidates = relevant if relevant else combined

        candidates.sort(key=lambda source: source["source_priority"])
        sources = candidates[: self.max_results]

        if sources:
            return {
                "status": "completed",
                "query": query,
                "sources": sources,
                "result_count": len(sources),
                "providers": used_providers,
                "limitations": [],
            }

        if errors and not used_providers:
            return {
                "status": "error",
                "query": query,
                "sources": [],
                "result_count": 0,
                "fetched_count": 0,
                "failed_fetch_count": 0,
                "rss_only_count": 0,
                "limitations": [
                    "Search providers could not be reached.",
                    "Check the network connection.",
                ],
                "error": " | ".join(errors),
            }

        return {
            "status": "no_results",
            "query": query,
            "sources": [],
            "result_count": 0,
            "limitations": ["No usable results returned from search providers."],
            "error": " | ".join(errors) if errors else None,
        }

    def fetch(self, source: Dict[str, Any]) -> Dict[str, Any]:
        """Fetch a publisher page and extract readable text."""
        result = dict(source)
        url = str(result.get("url") or "").strip()

        result.update(
            {
                "fetch_status": "failed",
                "content": "",
                "http_status": None,
                "verified": False,
            }
        )

        if not self._valid_url(url):
            result["fetch_error"] = "Invalid HTTP/HTTPS URL."
            return result

        logger.info("Fetching source | URL: %s", url)

        try:
            response = self._get_with_retries(
                url,
                headers=self.headers,
                timeout=self.timeout,
                allow_redirects=True,
            )

            result["http_status"] = response.status_code
            response.raise_for_status()

            final_url = getattr(response, "url", url)

            if self._is_google_news_url(final_url):
                result["fetch_status"] = "rss_only"
                result["content"] = result.get("snippet", "")
                result["fetch_error"] = (
                    "Google News returned an intermediate page; "
                    "the original publisher article was not fetched."
                )
                return result

            content_type = response.headers.get("Content-Type", "")
            if "text/html" not in content_type.lower():
                result["fetch_error"] = "The URL did not return an HTML page."
                return result

            response.encoding = response.apparent_encoding

            page = BeautifulSoup(response.text, "html.parser")
            for element in page(
                ["script", "style", "nav", "footer", "header", "noscript", "svg"]
            ):
                element.decompose()

            page_title = page.title.get_text(" ", strip=True) if page.title else ""
            text = page.get_text(" ", strip=True)

            if not text:
                result["fetch_status"] = "empty"
                result["fetch_error"] = "No readable page text was extracted."
                return result

            if self._valid_url(final_url):
                result["url"] = final_url
                result["publisher_domain"] = self._get_domain(final_url)

            result.update(
                {
                    "title": result.get("title") or page_title,
                    "content": text[:12000],
                    "fetch_status": "fetched",
                    "verified": False,
                }
            )

            logger.info(
                "Page fetched | URL: %s | Characters: %s",
                result["url"],
                len(text),
            )

        except requests.RequestException as exc:
            result["fetch_error"] = f"{type(exc).__name__}: {exc}"
            logger.warning("Page fetch failed | URL: %s | Error: %s", url, exc)

        except Exception as exc:
            result["fetch_error"] = f"{type(exc).__name__}: {exc}"
            logger.exception("Unexpected page fetching error | URL: %s", url)

        return result

    def search_and_fetch(self, query: str) -> Dict[str, Any]:
        """Search, prioritize results, and fetch returned sources."""
        logger.info("Starting search_and_fetch | Query: %s", query)

        search_result = self.search(query)

        if search_result["status"] != "completed":
            logger.error(
                "Search did not complete | Error: %s",
                search_result.get("error"),
            )
            return {
                **search_result,
                "fetched_count": 0,
                "failed_fetch_count": 0,
                "rss_only_count": 0,
            }

        fetched = [self.fetch(source) for source in search_result["sources"]]

        fetched_count = sum(
            source["fetch_status"] == "fetched" for source in fetched
        )
        rss_only_count = sum(
            source["fetch_status"] == "rss_only" for source in fetched
        )
        failed_count = sum(
            source["fetch_status"] not in ("fetched", "rss_only")
            for source in fetched
        )

        logger.info(
            "Search and fetch completed | Found: %s | "
            "Fetched: %s | RSS only: %s | Failed: %s",
            len(fetched),
            fetched_count,
            rss_only_count,
            failed_count,
        )

        is_ar = self._is_arabic_text(query)
        default_limitations = (
            [
                "يجمع البحث بين خلاصات أخبار RSS ومقالات ويكيبيديا.",
                "بعض روابط الأخبار قد لا تعيد التوجيه إلى المقال الكامل في موقع الناشر.",
                "جلب الصفحة لا يتحقق بشكل مستقل من صحة الادعاءات الواردة فيها.",
                "أولوية المصدر هي معيار ترتيب تقديري وليست إثباتًا لموثوقية المعلومة.",
            ]
            if is_ar
            else [
                "Search combines news RSS feeds and Wikipedia articles.",
                "Some news links may not redirect to full publisher articles.",
                "Fetching a page does not independently verify its claims.",
                "Source priority is a ranking heuristic, not proof of reliability.",
            ]
        )

        return {
            **search_result,
            "sources": fetched,
            "fetched_count": fetched_count,
            "failed_fetch_count": failed_count,
            "rss_only_count": rss_only_count,
            "limitations": search_result["limitations"] + default_limitations,
        }