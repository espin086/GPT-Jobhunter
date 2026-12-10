"""The frontend draws every color from the theme tokens (openspec change ui-design-tokens)."""

import re
from pathlib import Path

FRONTEND = Path(__file__).resolve().parents[1] / "jobhunter" / "frontend"
COLOR_LITERAL = re.compile(
    r"#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?\b|rgba?\(|linear-gradient"
)


def _luminance(hex_color: str) -> float:
    channels = [int(hex_color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [
        c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels
    ]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def _contrast(a: str, b: str) -> float:
    hi, lo = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def _token(name: str) -> str:
    css = (FRONTEND / "theme.py").read_text()
    return re.search(rf"--{name}:\s*(#[0-9a-fA-F]{{6}})", css).group(1)


def test_app_has_no_inline_color_literals():
    lines = (FRONTEND / "streamlit_app.py").read_text().splitlines()
    hits = [
        f"{n}: {line.strip()}"
        for n, line in enumerate(lines, 1)
        if COLOR_LITERAL.search(line)
    ]
    assert hits == [], "use a class from theme.py instead:\n" + "\n".join(hits)


def test_text_tokens_meet_contrast_on_background_and_surface():
    for background in ("color-bg", "color-surface"):
        for text in (
            "color-text",
            "color-text-muted",
            "color-accent",
            "color-success",
            "color-warning",
            "color-danger",
        ):
            ratio = _contrast(_token(text), _token(background))
            assert ratio >= 4.5, f"{text} on {background} is {ratio:.1f}:1"


def test_streamlit_config_matches_tokens():
    config = (FRONTEND.parents[1] / ".streamlit" / "config.toml").read_text()
    for key, token in [
        ("primaryColor", "color-accent"),
        ("backgroundColor", "color-bg"),
        ("secondaryBackgroundColor", "color-surface"),
        ("textColor", "color-text"),
    ]:
        assert f'{key} = "{_token(token)}"' in config


def test_component_rules_use_radius_tokens():
    css = (FRONTEND / "theme.py").read_text().split("COMPONENTS_CSS", 1)[1]
    values = re.findall(r"border-radius:\s*([^;]+);", css)
    raw = [v for v in values if not v.startswith("var(--radius")]
    assert raw == [], f"use --radius or --radius-pill: {raw}"
