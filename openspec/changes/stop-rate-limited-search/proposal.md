## Why

In #165 the final 429 is caught as another retryable error and the attempt counter stops advancing.

## What Changes

Bound retries in both clients, stop remaining titles on exhaustion, load earlier pages and show a distinct rate limit warning.

## Impact

The search response gains a default-false `rate_limited` flag. The cooldown covers one process.
