"""
Design tokens and CSS for the Streamlit frontend.

The tokens come from the ui-ux-designs repo (design-system/tokens.css): dark first, one
4 px spacing scale, one radius. Every color, space and radius the frontend draws comes from
here; streamlit_app.py uses the classes below and never a raw color.

Keep the colors in step with .streamlit/config.toml, which themes Streamlit's own widgets.
"""

import streamlit as st

TOKENS_CSS = """
:root {
  /* Color: dark first. Contrast ratios are against --color-bg. */
  --color-bg: #0d1117;
  --color-surface: #161b22;
  --color-border: #30363d;
  --color-text: #e6edf3;        /* 16.0:1 */
  --color-text-muted: #9198a1;  /* 6.5:1 */
  --color-accent: #58a6ff;      /* 7.5:1 */
  --color-accent-contrast: #0d1117;
  --color-success: #3fb950;
  --color-warning: #d29922;     /* added for medium match and hybrid; 7.4:1 */
  --color-danger: #ff7b72;

  /* Type */
  --font-sans: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
  --text-sm: 0.875rem;
  --text-md: 1rem;
  --text-lg: 1.25rem;
  --text-xl: 2rem;

  /* Space (4 px scale) */
  --space-1: 0.25rem;
  --space-2: 0.5rem;
  --space-3: 0.75rem;
  --space-4: 1rem;
  --space-6: 1.5rem;
  --space-8: 2rem;

  /* Shape */
  --radius: 8px;
  --radius-pill: 999px;
  --focus-ring: 0 0 0 3px color-mix(in srgb, var(--color-accent) 55%, transparent);
}
"""

# A tint is a status color mixed into the surface, so badges stay readable on dark.
COMPONENTS_CSS = """
.block-container { padding-top: var(--space-8); padding-bottom: var(--space-8); }

/* Header */
.main-header {
  font-size: var(--text-xl); font-weight: 700; text-align: center;
  color: var(--color-text); margin: 0 0 var(--space-1); letter-spacing: -0.01em;
}
.main-header .accent { color: var(--color-accent); }
.subtitle {
  font-size: var(--text-md); color: var(--color-text-muted);
  text-align: center; margin: 0 0 var(--space-8);
}
.muted { color: var(--color-text-muted); font-size: var(--text-sm); }

/* Streamlit buttons: quiet by default, accent on primary */
.stButton > button, .stDownloadButton > button, .stFormSubmitButton > button {
  width: 100%; font-weight: 600; border-radius: var(--radius);
  background: var(--color-surface); color: var(--color-text);
  border: 1px solid var(--color-border);
}
.stButton > button:hover, .stDownloadButton > button:hover, .stFormSubmitButton > button:hover {
  border-color: var(--color-accent); color: var(--color-accent);
}
.stButton > button[kind="primary"], .stFormSubmitButton > button[kind="primaryFormSubmit"] {
  background: var(--color-accent); color: var(--color-accent-contrast); border-color: var(--color-accent);
}
.stButton > button[kind="primary"]:hover, .stFormSubmitButton > button[kind="primaryFormSubmit"]:hover {
  color: var(--color-accent-contrast);
  background: color-mix(in srgb, var(--color-accent) 85%, var(--color-text));
}
button:focus-visible, a:focus-visible { outline: none; box-shadow: var(--focus-ring); }

/* Link styled as the primary button (Apply, PDF) */
.btn-link {
  display: block; width: 100%; text-align: center; font-weight: 600; cursor: pointer;
  padding: var(--space-2) var(--space-4); border-radius: var(--radius); border: 0;
  background: var(--color-accent); color: var(--color-accent-contrast) !important;
  text-decoration: none !important; font: inherit;
}
.btn-link:hover { background: color-mix(in srgb, var(--color-accent) 85%, var(--color-text)); }
.no-link { padding: var(--space-2); text-align: center; color: var(--color-text-muted); }

/* Sidebar user chip */
.user-chip {
  background: var(--color-surface); border: 1px solid var(--color-border);
  border-left: 3px solid var(--color-accent); border-radius: var(--radius);
  padding: var(--space-3) var(--space-4); margin-bottom: var(--space-4);
}
.user-chip .name { font-weight: 600; font-size: var(--text-sm); color: var(--color-text); }
.user-chip .email { font-size: 0.75rem; color: var(--color-text-muted); }

/* Job card */
.job-card {
  background: var(--color-surface); border: 1px solid var(--color-border);
  border-radius: var(--radius); padding: var(--space-6); margin-bottom: var(--space-3);
  transition: border-color 0.15s ease;
}
.job-card:hover { border-color: var(--color-accent); }
.job-card-top {
  display: flex; justify-content: space-between; align-items: flex-start;
  flex-wrap: wrap; gap: var(--space-2);
}
.job-title { font-size: var(--text-lg); font-weight: 700; color: var(--color-text); margin: var(--space-3) 0 var(--space-1); line-height: 1.3; }
.job-company { font-size: var(--text-md); color: var(--color-accent); font-weight: 600; margin-bottom: var(--space-2); }
.job-meta {
  color: var(--color-text-muted); font-size: var(--text-sm); margin-top: var(--space-2);
  display: flex; flex-wrap: wrap; gap: var(--space-3); align-items: center;
}
.job-date { color: var(--color-text-muted); font-size: var(--text-sm); }

/* Pills: match score and badges */
.match-score, .job-badge {
  display: inline-block; border-radius: var(--radius-pill); font-weight: 600; font-size: var(--text-sm);
  padding: var(--space-1) var(--space-3); border: 1px solid transparent;
}
.match-high, .badge-salary {
  color: var(--color-success); border-color: color-mix(in srgb, var(--color-success) 40%, transparent);
  background: color-mix(in srgb, var(--color-success) 12%, var(--color-surface));
}
.match-medium, .badge-hybrid {
  color: var(--color-warning); border-color: color-mix(in srgb, var(--color-warning) 40%, transparent);
  background: color-mix(in srgb, var(--color-warning) 12%, var(--color-surface));
}
.match-low, .badge-onsite {
  color: var(--color-text-muted); border-color: var(--color-border); background: var(--color-bg);
}
.badge-remote {
  color: var(--color-accent); border-color: color-mix(in srgb, var(--color-accent) 40%, transparent);
  background: color-mix(in srgb, var(--color-accent) 12%, var(--color-surface));
}

/* Callouts: onboarding steps, keyword swaps, ATS tips */
.callout {
  background: var(--color-surface); border: 1px solid var(--color-border);
  border-left: 3px solid var(--color-border); border-radius: var(--radius);
  padding: var(--space-3) var(--space-4); margin-bottom: var(--space-2); color: var(--color-text);
}
.callout-success { border-left-color: var(--color-success); }
.callout-warning { border-left-color: var(--color-warning); }
.callout-accent { border-left-color: var(--color-accent); }
.callout .status { margin-left: var(--space-2); color: var(--color-text-muted); }
.callout-success .status { color: var(--color-success); }
.callout-warning .status { color: var(--color-warning); }
.callout .detail { display: block; margin-top: var(--space-1); color: var(--color-text-muted); font-size: var(--text-sm); }
.kw-old { color: var(--color-danger); text-decoration: line-through; }
.kw-arrow { margin: 0 var(--space-2); color: var(--color-text-muted); }
.kw-new { color: var(--color-success); font-weight: 600; }

/* ATS score */
.ats-score {
  text-align: center; padding: var(--space-8) var(--space-4); margin-bottom: var(--space-4);
  background: var(--color-surface); border: 1px solid var(--color-border); border-radius: var(--radius);
}
.ats-score .value { font-size: 4rem; font-weight: 700; line-height: 1; }
.ats-score .label { font-size: var(--text-md); color: var(--color-text-muted); margin-top: var(--space-2); }
.ats-score .verdict { font-size: var(--text-lg); font-weight: 600; margin-top: var(--space-2); }
.score-excellent { color: var(--color-success); }
.score-good { color: var(--color-accent); }
.score-fair { color: var(--color-warning); }
.score-poor { color: var(--color-danger); }

/* Missing keyword chips */
.keyword-chip {
  text-align: center; font-weight: 600; font-size: var(--text-sm);
  padding: var(--space-2) var(--space-3); margin-bottom: var(--space-2); border-radius: var(--radius-pill);
  color: var(--color-accent); border: 1px solid color-mix(in srgb, var(--color-accent) 40%, transparent);
  background: color-mix(in srgb, var(--color-accent) 12%, var(--color-surface));
}

/* Job tracker lanes */
.lane-header {
  background: var(--color-surface); border: 1px solid var(--color-border);
  border-top: 3px solid var(--lane-color, var(--color-border)); border-radius: var(--radius);
  padding: var(--space-3); margin-bottom: var(--space-4);
}
.lane-header h4 { margin: 0; color: var(--color-text); font-size: var(--text-md); }
.lane-header p { margin: 0; color: var(--color-text-muted); font-size: var(--text-sm); }
.lane-apply { --lane-color: var(--color-accent); }
.lane-hr_screen { --lane-color: var(--color-warning); }
.lane-round_1 { --lane-color: color-mix(in srgb, var(--color-accent) 50%, var(--color-success)); }
.lane-round_2 { --lane-color: var(--color-success); }
.lane-rejected { --lane-color: var(--color-danger); }
.lane-card {
  background: var(--color-bg); border: 1px solid var(--color-border); border-radius: var(--radius);
  padding: var(--space-3); margin-bottom: var(--space-2);
}
.lane-card .title { font-weight: 600; color: var(--color-text); margin-bottom: var(--space-1); }
.lane-card .company { color: var(--color-text-muted); font-size: var(--text-sm); margin-bottom: var(--space-2); }
.lane-card .match { font-size: 0.8rem; color: var(--color-text-muted); }

@media (prefers-reduced-motion: reduce) { .job-card { transition: none; } }
@media (forced-colors: active) { button:focus-visible, a:focus-visible { outline: 2px solid CanvasText; } }
"""


def apply_theme() -> None:
    """Inject the tokens and component CSS into the page. Call once, after set_page_config."""
    st.markdown(f"<style>{TOKENS_CSS}{COMPONENTS_CSS}</style>", unsafe_allow_html=True)


def ats_score_class(score: int) -> str:
    """Map an ATS score (0-100) to its color class."""
    if score >= 80:
        return "score-excellent"
    if score >= 60:
        return "score-good"
    if score >= 40:
        return "score-fair"
    return "score-poor"
