## Why

The Streamlit UI hard-codes about 40 light-theme colors and gradients inline, so job cards, the ATS score, onboarding steps and the tracker each look different, several text colors fall below 4.5:1 contrast, and Streamlit's own widgets ignore the custom styles. Job seekers read the match scores and cards all day; mismatched, low-contrast styling makes them slower to scan. Closes #195.

## What Changes

- A new `jobhunter/frontend/theme.py` holds the design tokens from the ui-ux-designs repo (dark; Streamlit sets one widget theme per app, so the light variant is left out) and every CSS rule the frontend uses.
- `.streamlit/config.toml` gives Streamlit's native widgets the same palette.
- `streamlit_app.py` replaces inline hex colors and gradients with token-based classes.
- The README screenshots are retaken from the new UI.

## Impact

- Affected: `jobhunter/frontend/`, `.streamlit/config.toml`, `README.md`, `images/`. No backend, API or data changes.
