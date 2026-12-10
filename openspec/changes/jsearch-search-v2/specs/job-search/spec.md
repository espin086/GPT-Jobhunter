## ADDED Requirements

### Requirement: Search uses the current JSearch endpoint

The search SHALL call JSearch's `/search-v2` endpoint and read the job list from `data.jobs`.

#### Scenario: Search returns postings

- **WHEN** a user searches for a job title with a valid RapidAPI key and a JSearch subscription
- **THEN** the postings in `data.jobs` are returned to the pipeline
