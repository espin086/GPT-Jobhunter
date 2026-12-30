# 0011 Pause JSearch after repeated rate limits

Proposed for [#165](https://github.com/espin086/GPT-Jobhunter/issues/165).
Supersedes the retry behavior in ADR 0004.

## Context

All titles and fallback terms use the same RapidAPI key. The final HTTP 429 could trigger an unbounded loop.

## Decision

After three retries stop the search and load previously fetched pages. Pause requests in this process for at least a minute. Honor longer numeric Retry-After values immediately. Report the interruption separately from the result count.

## Options considered

Continuing with another title spends the same quota. A shared store could coordinate multiple workers but adds another dependency.

## Consequences

A process restart clears the cooldown. A partial search can have both `success` and `rate_limited` set.

## Revisit when

Multiple workers regularly share a quota or each user supplies a different key.
