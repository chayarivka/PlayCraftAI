"""Shared palette and card backgrounds for the web studio and PDF export."""

THEMES = {
    "elegant": {
        "background": "#F8E8E3",
        "border": "#B88B7B",
        "text": "#594039"
    },
    "fun": {
        "background": "#E3F2FD",
        "border": "#42A5F5",
        "text": "#174A75"
    },
    "classic": {
        "background": "#FFFFFF",
        "border": "#555555",
        "text": "#222222"
    },
    "royal": {
        "background": "#142B29",
        "border": "#C8AB6E",
        "text": "#FAF4E7",
        "accent": "#10201E",
    },
    "bloom": {
        "background": "#FBF7EE",
        "border": "#B9C5AB",
        "text": "#46523F",
        "accent": "#D9A99A",
        "pink": "#F5E8E2",
    },
}


def card_backgrounds(theme: str) -> tuple[str, ...]:
    colors = THEMES[theme]
    if theme == "bloom":
        return colors["background"], colors["pink"], colors["border"]
    return (colors["background"],)
