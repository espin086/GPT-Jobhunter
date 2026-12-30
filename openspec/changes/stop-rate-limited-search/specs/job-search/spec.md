## MODIFIED Requirements

### Requirement: Pacing and retry

The search pipeline SHALL pause two seconds before a page request and retry HTTP 429 at most three times with exponential backoff starting at two seconds. It SHALL respect a numeric Retry-After and start the cooldown immediately for waits over 60 seconds.

#### Scenario: Rate limit clears

- **WHEN** JSearch succeeds within the retry budget
- **THEN** the search continues with that page and `rate_limited` is false

#### Scenario: Rate limit persists

- **WHEN** JSearch exhausts the retries or requests a wait over 60 seconds
- **THEN** the system logs the limit, stops all remaining pages, titles and fallbacks, and processes the postings already fetched
- **AND** the response reports the count, `rate_limited` true and a warning even when the count is zero

#### Scenario: Another search during cooldown

- **WHEN** the same process receives a search before the longer of 60 seconds and the requested delay has elapsed
- **THEN** it returns the warning without contacting JSearch
