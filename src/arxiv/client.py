"""Async arXiv API client with rate limiting."""

from __future__ import annotations

import asyncio
import time
from typing import Any

import aiohttp
import structlog
from src.arxiv.parser import ArxivParser
from src.types.paper import Paper

logger = structlog.get_logger()

ARXIV_API_BASE = "https://export.arxiv.org/api/query"
REQUEST_DELAY = 3.0  # Minimum seconds between requests


class ArxivClient:
    """Async arXiv API client with strict rate limiting."""

    def __init__(
        self,
        delay_seconds: float = REQUEST_DELAY,
        max_retries: int = 5,
        circuit_breaker_threshold: int = 5,
        circuit_breaker_duration: float = 300.0,
    ):
        """
        Initialize arXiv client.

        Args:
            delay_seconds: Minimum delay between API requests (arXiv requires 1 per 3 seconds)
            max_retries: Maximum retry attempts for rate-limited responses
            circuit_breaker_threshold: Number of consecutive 429s before opening circuit
            circuit_breaker_duration: Seconds to keep circuit open
        """
        self._delay_seconds = delay_seconds
        self._max_retries = max_retries
        self._circuit_threshold = circuit_breaker_threshold
        self._circuit_duration = circuit_breaker_duration

        self._semaphore = asyncio.Semaphore(1)  # 1 concurrent request
        self._failure_count = 0
        self._circuit_open_until = 0.0
        self._last_request_time = 0.0

    @property
    def is_circuit_open(self) -> bool:
        """Check if circuit breaker is currently open."""
        return time.time() < self._circuit_open_until

    async def search(
        self,
        query: str,
        max_results: int = 10,
        start: int = 0,
        sort_by: str = "submittedDate",
        sort_order: str = "descending",
    ) -> list[Paper]:
        """
        Search arXiv and return parsed Paper objects.

        Args:
            query: Search query (e.g., "all:machine learning")
            max_results: Maximum number of results (max 2000 per request)
            start: Starting index for pagination
            sort_by: Sort field (submittedDate, relevance, lastUpdatedDate)
            sort_order: Sort order (ascending, descending)

        Returns:
            List of Paper objects
        """
        xml_response = await self._fetch_xml(query, max_results, start, sort_by, sort_order)
        return ArxivParser.parse(xml_response)

    async def search_all(
        self,
        query: str,
        max_results: int = 10,
    ) -> list[Paper]:
        """
        Fetch all results, automatically handling pagination.

        For queries returning >2000 results, this method will fetch
        all pages sequentially with proper rate limiting.

        Args:
            query: Search query
            max_results: Maximum total papers to fetch

        Returns:
            List of Paper objects (may be fewer than max_results if API returns less)
        """
        all_papers: list[Paper] = []
        page_size = min(2000, max_results)  # arXiv max per request
        start = 0

        while len(all_papers) < max_results:
            remaining = max_results - len(all_papers)
            current_page = min(page_size, remaining)

            papers = await self.search(query, max_results=current_page, start=start)

            if not papers:
                break  # EOF

            all_papers.extend(papers)

            # Check if we got fewer than requested (indicates EOF)
            if len(papers) < current_page:
                break

            start += page_size

        return all_papers[:max_results]

    async def _fetch_xml(
        self,
        query: str,
        max_results: int,
        start: int,
        sort_by: str,
        sort_order: str,
    ) -> str:
        """Fetch XML from arXiv API with rate limiting and retry logic."""
        # Check circuit breaker
        if self.is_circuit_open:
            wait_time = self._circuit_open_until - time.time()
            raise RuntimeError(
                f"Circuit breaker is open. Retry after {int(wait_time)} seconds."
            )

        async with self._semaphore:
            # Enforce minimum delay between requests
            await self._enforce_delay()

            return await self._fetch_with_retry(
                query, max_results, start, sort_by, sort_order
            )

    async def _enforce_delay(self) -> None:
        """Ensure minimum delay between API requests (wall-clock time)."""
        elapsed = time.time() - self._last_request_time
        if elapsed < self._delay_seconds:
            await asyncio.sleep(self._delay_seconds - elapsed)
        self._last_request_time = time.time()

    async def _fetch_with_retry(
        self,
        query: str,
        max_results: int,
        start: int,
        sort_by: str,
        sort_order: str,
        attempt: int = 0,
    ) -> str:
        """Fetch with exponential backoff on rate limit errors."""
        params: dict[str, Any] = {
            "search_query": query,
            "start": start,
            "max_results": min(max_results, 2000),  # arXiv max
            "sortBy": sort_by,
            "sortOrder": sort_order,
        }

        url = ARXIV_API_BASE
        timeout = aiohttp.ClientTimeout(total=30)

        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params, timeout=timeout) as resp:
                    if resp.status == 429:
                        return await self._handle_rate_limit(
                            query, max_results, start, sort_by, sort_order, attempt
                        )

                    if resp.status != 200:
                        text = await resp.text()
                        raise RuntimeError(f"HTTP {resp.status}: {text[:200]}")

                    self._failure_count = 0
                    return await resp.text()

        except aiohttp.ClientError as e:
            logger.error("fetch_error", attempt=attempt, error=str(e))
            raise RuntimeError(f"Network error: {e}") from e

    async def _handle_rate_limit(
        self,
        query: str,
        max_results: int,
        start: int,
        sort_by: str,
        sort_order: str,
        attempt: int,
    ) -> str:
        """Handle 429 response with exponential backoff and circuit breaker."""
        self._failure_count += 1

        # Check if we should open the circuit breaker
        if self._failure_count >= self._circuit_threshold:
            self._circuit_open_until = time.time() + self._circuit_duration
            logger.error(
                "circuit_breaker_opened",
                failures=self._failure_count,
                retry_after=self._circuit_duration,
            )
            raise RuntimeError(
                f"Too many rate limit errors ({self._failure_count}). "
                f"Circuit breaker activated. Retry after {int(self._circuit_duration)} seconds."
            )

        # Exponential backoff: 2s, 4s, 8s, 16s... max 60s
        base_delay = min(2 ** (attempt + 1), 60)
        jitter = asyncio.get_event_loop().time() % 1  # Add jitter to avoid thundering herd
        delay = base_delay + jitter

        logger.warning(
            "rate_limited",
            attempt=attempt + 1,
            max_retries=self._max_retries,
            retry_after=delay,
        )

        if attempt >= self._max_retries - 1:
            raise RuntimeError(
                f"Rate limited after {self._max_retries} retries. "
                "Try again later or reduce request frequency."
            )

        await asyncio.sleep(delay)

        return await self._fetch_with_retry(
            query, max_results, start, sort_by, sort_order, attempt + 1
        )
