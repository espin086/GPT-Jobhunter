"""Shared JSearch retry policy for the CLI and the extraction pipeline."""

import logging
import random
import time
from contextvars import ContextVar

import requests

MAX_RETRIES = 3
INITIAL_BACKOFF = 2.0
MAX_BACKOFF = 60.0

# One RapidAPI key per process. Keep the result of each search request-local,
# even if transforming partial results takes longer than the cooldown.
_retry_at = 0.0
rate_limited = ContextVar("jsearch_rate_limited", default=False)


class RateLimited(requests.RequestException):
    pass


def request_page(send, delay):
    global _retry_at
    for attempt in range(MAX_RETRIES + 1):
        if attempt == 0 and delay > 0 and time.monotonic() >= _retry_at:
            time.sleep(delay)
        if time.monotonic() < _retry_at:
            raise RateLimited("JSearch is cooling down after HTTP 429")
        response = send()
        if response.status_code != 429:
            response.raise_for_status()
            return response

        retry_after = response.headers.get("Retry-After", "")
        seconds = int(retry_after) if retry_after.isdecimal() else 0
        if attempt == MAX_RETRIES or seconds > MAX_BACKOFF:
            cooldown = max(MAX_BACKOFF, seconds)
            _retry_at = max(_retry_at, time.monotonic() + cooldown)
            raise RateLimited(
                f"JSearch HTTP 429. Pausing requests for {cooldown:g}s",
                response=response,
            )

        backoff = INITIAL_BACKOFF * 2**attempt
        wait = max(
            seconds, min(MAX_BACKOFF, backoff + random.uniform(0, backoff * 0.1))
        )
        logging.warning(
            "JSearch HTTP 429. Retrying in %.2fs (%d/%d)",
            wait,
            attempt + 1,
            MAX_RETRIES,
        )
        time.sleep(wait)
