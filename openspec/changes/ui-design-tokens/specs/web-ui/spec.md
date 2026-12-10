## ADDED Requirements

### Requirement: One token set styles the web UI

The web UI SHALL take every color, space and radius from one set of design tokens, and Streamlit's native widgets SHALL use the same palette.

#### Scenario: No inline colors

- **WHEN** the frontend module is scanned for hex color literals outside the theme module
- **THEN** none are found

#### Scenario: Readable text

- **WHEN** body or muted text is drawn on the page background
- **THEN** its contrast ratio is at least 4.5:1
