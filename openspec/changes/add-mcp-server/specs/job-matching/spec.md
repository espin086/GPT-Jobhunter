## MODIFIED Requirements

### Requirement: Filters

The system SHALL filter the listing and the count by minimum score, company, title,
location (matched against city, state or country), job type, remote flag, minimum salary
and maximum salary. Text filters SHALL match as substrings. The remote flag SHALL match the
values the importer stores ("Remote", "Not Remote") and the legacy values ("Yes", "No").

#### Scenario: Location filter

- **WHEN** a client lists postings with `location=Texas`
- **THEN** only postings whose city, state or country contains "Texas" are returned

#### Scenario: Remote filter on imported postings

- **WHEN** a client lists postings with `is_remote=true` and the stored postings hold "Remote", "Not Remote", "Yes" and "No"
- **THEN** exactly the postings holding "Remote" or "Yes" are returned
