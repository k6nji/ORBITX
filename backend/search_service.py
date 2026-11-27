
"""ORBITX - Web Search and Source Fetching Service."""

from __future__ import annotations

import logging
from typing import Any, Dict
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup
from ddgs import DDGS


logger = logging.getLogger("ORBITX.SearchService")


class SearchService:
    """Search the web, prioritize useful sources, and fetch readable pages."""

    OFFICIAL_DOMAINS = {
        "python.org",
        "docs.python.org",
        "developer.mozilla.org",
        "docs.github.com",
        "learn.microsoft.com",
        "developers.google.com",
        "docs.oracle.com",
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
    }

    LOWER_PRIORITY_DOMAINS = {
        "grokipedia.com",
    }

    def __init__(
        self,
        max_results: int = 5,
        timeout: int = 15,
        session: Any = None,
    ) -> None:
        self.max_results = max_results
        self.timeout = timeout
        self.session = session or requests.Session()
        self.headers = {
            "User-Agent": (
                "Mozilla/5.0 (compatible; ORBITX Research Bot/1.0)"
            )
        }

    @staticmethod
    def _valid_url(url: str) -> bool:
        try:
            parsed = urlparse(url)
            return (
                parsed.scheme in ("http", "https")
                and bool(parsed.netloc)
            )
        except (TypeError, ValueError):
            return False

    def _resolve_url(self, raw_url: str) -> str:
        """Resolve relative DuckDuckGo redirect URLs to their final URL."""
        raw_url = str(raw_url or "").strip()

        if not raw_url:
            return ""

        # Direct HTTP/HTTPS links need no redirect resolution.
        if self._valid_url(raw_url):
            return raw_url

        # Convert protocol-relative or relative links into absolute URLs.
        candidate = urljoin("https://duckduckgo.com", raw_url)

        if not self._valid_url(candidate):
            logger.warning(
                "Could not construct a valid URL from: %s",
                raw_url,
            )
            return ""

        parsed = urlparse(candidate)
        host = (parsed.hostname or "").lower()

        # Only resolve relative DuckDuckGo redirect links.
        if host not in {"duckduckgo.com", "www.duckduckgo.com"}:
            logger.warning(
                "Skipping unsupported relative URL: %s",
                raw_url,
            )
            return ""

        try:
            response = self.session.get(
                candidate,
                headers=self.headers,
                timeout=self.timeout,
                allow_redirects=True,
                stream=True,
            )

            final_url = str(response.url or "").strip()
            response.close()

            final_host = (
                urlparse(final_url).hostname or ""
            ).lower()

            if (
                self._valid_url(final_url)
                and final_host not in {
                    "duckduckgo.com",
                    "www.duckduckgo.com",
                }
            ):
                logger.info(
                    "Redirect resolved | Original: %s | Final: %s",
                    raw_url,
                    final_url,
                )
                return final_url

            logger.warning(
                "Redirect did not produce an external URL | Original: %s | Final: %s",
                raw_url,
                final_url,
            )

        except requests.RequestException as exc:
            logger.warning(
                "Redirect resolution failed | URL: %s | Error: %s",
                candidate,
                exc,
            )

        return ""

    @staticmethod
    def _get_domain(url: str) -> str:
        """Extract a normalized hostname from a URL."""
        try:
            hostname = urlparse(url).hostname or ""
            hostname = hostname.lower().strip(".")
            if hostname.startswith("www."):
                hostname = hostname[4:]
            return hostname
        except (TypeError, ValueError):
            return ""

    @staticmethod
    def _matches_domain(domain: str, trusted_domain: str) -> bool:
        """Match a domain without accepting misleading suffixes."""
        return (
            domain == trusted_domain
            or domain.endswith("." + trusted_domain)
        )

    @classmethod
    def _source_priority(cls, url: str) -> int:
        """
        Return a ranking priority, not a factual trust score.

        Lower values are placed earlier in search results.
        """
        domain = cls._get_domain(url)

        if not domain:
            return 4

        if any(
            cls._matches_domain(domain, item)
            for item in cls.LOWER_PRIORITY_DOMAINS
        ):
            return 4

        if any(
            cls._matches_domain(domain, item)
            for item in cls.OFFICIAL_DOMAINS
        ):
            return 0

        if domain.endswith(".gov") or ".gov." in domain:
            return 0

        if domain.endswith(".edu") or ".edu." in domain:
            return 1

        if any(
            cls._matches_domain(domain, item)
            for item in cls.RESEARCH_DOMAINS
        ):
            return 1

        if domain.startswith("docs.") or domain.startswith("developer."):
            return 2

        return 3

    def search(self, query: str) -> Dict[str, Any]:
        """Search the web and prioritize official and research sources."""
        query = str(query).strip()

        if not query:
            raise ValueError("Search query must not be empty.")

        logger.info("Starting web search | Query: %s", query)

        try:
            with DDGS() as ddgs:
                results = list(
                    ddgs.text(query, max_results=self.max_results)
                )

            sources = []

            for item in results:
                # DDGS versions may expose the link under different keys.
                raw_url = (
                    item.get("href")
                    or item.get("url")
                    or item.get("link")
                    or ""
                )

                url = self._resolve_url(raw_url)

                if not self._valid_url(url):
                    logger.warning(
                        "Skipping result with unresolved URL: %s",
                        raw_url,
                    )
                    continue

                sources.append({
                    "title": str(item.get("title") or "").strip(),
                    "url": url,
                    "publisher": self._get_domain(url),
                    "snippet": str(item.get("body") or "").strip(),
                    "search_status": "found",
                    "fetch_status": "not_attempted",
                    "verified": False,
                    "source_priority": self._source_priority(url),
                })

            sources.sort(
                key=lambda source: source["source_priority"]
            )

            logger.info(
                "Web search completed | Results: %s | Usable sources: %s",
                len(results),
                len(sources),
            )

            if not sources:
                logger.warning(
                    "Web search returned no usable sources | Query: %s",
                    query,
                )

            return {
                "status": "completed" if sources else "no_results",
                "query": query,
                "sources": sources,
                "result_count": len(sources),
                "limitations": (
                    []
                    if sources
                    else ["No usable search results were returned."]
                ),
            }

        except Exception as exc:
            logger.exception(
                "Web search failed for query: %s",
                query,
            )

            return {
                "status": "error",
                "query": query,
                "sources": [],
                "result_count": 0,
                "limitations": [
                    "Web search could not be completed."
                ],
                "error": f"{type(exc).__name__}: {exc}",
            }

    def fetch(self, source: Dict[str, Any]) -> Dict[str, Any]:
        """Fetch one page and extract readable text."""
        result = dict(source)
        url = str(result.get("url") or "").strip()

        result.update({
            "fetch_status": "failed",
            "content": "",
            "http_status": None,
            "verified": False,
        })

        if not self._valid_url(url):
            result["fetch_error"] = "Invalid HTTP/HTTPS URL."

            logger.warning(
                "Skipping page fetch because URL is invalid: %s",
                url,
            )

            return result

        logger.info("Fetching source | URL: %s", url)

        try:
            response = self.session.get(
                url,
                headers=self.headers,
                timeout=self.timeout,
            )

            result["http_status"] = response.status_code
            response.raise_for_status()
            response.encoding = response.apparent_encoding

            content_type = response.headers.get("Content-Type", "")

            if "text/html" not in content_type.lower():
                result["fetch_error"] = (
                    "The URL did not return an HTML page."
                )

                logger.warning(
                    "Unsupported content type | URL: %s | Type: %s",
                    url,
                    content_type,
                )

                return result

            soup = BeautifulSoup(response.text, "html.parser")

            for element in soup([
                "script",
                "style",
                "nav",
                "footer",
                "header",
                "noscript",
                "svg",
            ]):
                element.decompose()

            title = (
                soup.title.get_text(" ", strip=True)
                if soup.title
                else ""
            )

            text = soup.get_text(" ", strip=True)

            result.update({
                "title": title or result.get("title", ""),
                "content": text[:12000],
                "fetch_status": "fetched" if text else "empty",
                "publisher": self._get_domain(url),
                "verified": False,
            })

            if not text:
                result["fetch_error"] = (
                    "No readable page text was extracted."
                )

                logger.warning(
                    "No readable text extracted | URL: %s",
                    url,
                )
            else:
                logger.info(
                    "Page fetched successfully | URL: %s | Characters: %s",
                    url,
                    len(text),
                )

        except requests.RequestException as exc:
            result["fetch_error"] = (
                f"{type(exc).__name__}: {exc}"
            )

            logger.warning(
                "Page fetch failed | URL: %s | HTTP status: %s | Error: %s",
                url,
                result.get("http_status"),
                exc,
            )

        except Exception as exc:
            result["fetch_error"] = (
                f"{type(exc).__name__}: {exc}"
            )

            logger.exception(
                "Unexpected page fetching error | URL: %s",
                url,
            )

        return result

    def search_and_fetch(self, query: str) -> Dict[str, Any]:
        """Search, prioritize results, and fetch returned sources."""

        logger.info("Starting search_and_fetch | Query: %s", query)

        search_result = self.search(query)

        if search_result["status"] == "error":
            logger.error(
                "Search failed; fetching skipped | Error: %s",
                search_result.get("error"),
            )
            return search_result

        fetched = [
            self.fetch(source)
            for source in search_result["sources"]
        ]

        fetched_count = sum(
            source["fetch_status"] == "fetched"
            for source in fetched
        )

        logger.info(
            "Search and fetch completed | Found: %s | Fetched: %s",
            len(fetched),
            fetched_count,
        )

        return {
            **search_result,
            "sources": fetched,
            "fetched_count": fetched_count,
            "limitations": search_result["limitations"] + [
                "Fetching a page does not independently verify every claim.",
                "Source priority is a ranking heuristic, not proof of reliability.",
            ],
        }
