from base64 import b64encode
from html import escape
from pathlib import Path
from typing import get_args

import streamlit as st

from models.card_themes import THEMES, card_backgrounds
from models.schemas import DesignTheme, GameCard

LABELS = {
    "title": ("Game title", "שם המשחק"),
    "audience": ("Audience", "קהל יעד"),
    "participants": ("Number of participants", "מספר משתתפים"),
    "min_age": ("Minimum age", "גיל מינימלי"),
    "max_age": ("Maximum age", "גיל מקסימלי"),
    "duration_minutes": ("Duration (minutes)", "משך בדקות"),
    "card_count": ("Number of cards", "מספר קלפים"),
    "game_type": ("Game type", "סוג משחק"),
    "difficulty": ("Difficulty", "רמת קושי"),
    "language": ("Game language", "שפת המשחק"),
    "theme": ("Design theme", "סגנון עיצוב"),
    "additional_info": ("Additional information (optional)", "מידע נוסף (אופציונלי)"),
    "en": ("English", "אנגלית"),
    "he": ("Hebrew", "עברית"),
    "family": ("Family", "משפחה"),
    "class": ("Class", "כיתה"),
    "camp": ("Camp", "קייטנה"),
    "group": ("Group", "קבוצה"),
    "trivia": ("Trivia", "טריוויה"),
    "riddle": ("Riddle", "חידה"),
    "task": ("Task", "משימה"),
    "mixed": ("Mixed", "משולב"),
    "easy": ("Easy", "קל"),
    "medium": ("Medium", "בינוני"),
    "hard": ("Hard", "קשה"),
    "elegant": ("Elegant", "אלגנטי"),
    "royal": ("Royal", "יוקרתי"),
    "bloom": ("Bloom", "פריחה אומנותית"),
    "theme_sample": ("Which planet is called the Red Planet?", "איזה כוכב לכת נקרא כוכב הלכת האדום?"),
    "fun": ("Fun", "כיפי"),
    "classic": ("Classic", "קלאסי"),
    "intro": ("Create a card game for your group, then review and print it.",
              "צרו משחק קלפים לקבוצה שלכם, בדקו אותו והדפיסו."),
    "setup": ("Create your game", "יצירת משחק"),
    "generate": ("Generate game", "יצירת משחק"),
    "new": ("Start a new game", "התחלת משחק חדש"),
    "blank": ("Enter a game title.", "יש להזין שם למשחק."),
    "ages": ("Minimum age must be at most maximum age.", "הגיל המינימלי חייב להיות קטן מהגיל המקסימלי או שווה לו."),
    "invalid_form": ("Check the request fields and try again.", "יש לבדוק את פרטי הבקשה ולנסות שוב."),
    "loading_title": ("Your game is coming to life...", "המשחק שלכם מקבל חיים..."),
    "loading_detail": ("Creating a special experience for you", "יוצרים עבורכם חוויה מיוחדת"),
    "approving": ("Confirming approval…", "האישור בתהליך…"),
    "configuration": ("Set OPENAI_API_KEY in the environment or .env, then try again.",
                      "יש להגדיר OPENAI_API_KEY בסביבה או בקובץ .env ולנסות שוב."),
    "agent_error": ("The game service could not finish. Start a new game to try again.",
                    "שירות המשחק לא הצליח לסיים. אפשר להתחיל משחק חדש ולנסות שוב."),
    "validation_failed": ("The draft still failed validation after retries. Adjust the request and try again.",
                          "הטיוטה לא עברה אימות לאחר מספר ניסיונות. אפשר לעדכן את הבקשה ולנסות שוב."),
    "instructions": ("Instructions", "הוראות"),
    "answers": ("Show answers", "הצגת תשובות"),
    "answer": ("Answer", "תשובה"),
    "card": ("Card {number}", "קלף {number}"),
    "points": ("Points {points}", "נקודות {points}"),
    "review": ("Review your game", "סקירת המשחק"),
    "approve": ("Approve game", "אישור המשחק"),
    "changes": ("Request changes", "בקשת שינויים"),
    "feedback": ("What would you like to change?", "מה תרצו לשנות?"),
    "feedback_required": ("Enter feedback before submitting.", "יש להזין משוב לפני השליחה."),
    "submit": ("Submit feedback", "שליחת משוב"),
    "approved": ("Game approved.", "המשחק אושר."),
    "export": ("Create PDF", "יצירת PDF"),
    "exporting": ("Preparing your PDF…", "קובץ ה-PDF בהכנה…"),
    "download": ("Download PDF", "הורדת PDF"),
    "font_error": ("A suitable Hebrew and English font is required. Install one or add assets/fonts/GameFont.ttf, then try again.",
                   "נדרש גופן שתומך בעברית ובאנגלית. יש להתקין גופן מתאים או להוסיף assets/fonts/GameFont.ttf ולנסות שוב."),
    "overflow": ("Card {number} is too long to print. Start a new game and ask for shorter card text and options.",
                 "קלף {number} ארוך מדי להדפסה. אפשר להתחיל משחק חדש ולבקש קלפים ואפשרויות קצרים יותר."),
    "pdf_error": ("PDF creation failed. Try creating the PDF again.", "יצירת ה-PDF נכשלה. אפשר לנסות שוב."),
}

LABELS.update({
    "headline": ("Small moments. Unforgettable experiences.", "רגעים קטנים. חוויות בלתי נשכחות."),
    "create": ("Create Game", "ליצירת משחק"),
    "another": ("Create Another Game", "ליצירת משחק נוסף"),
    "interface": ("Interface language / שפת הממשק", "שפת הממשק / Interface language"),
    "collection": ("Choose your kind of play", "איזה משחק מתאים לכם?"),
    "trivia_detail": ("Put curious minds to the test.", "בחנו את הידע עם שאלות מסקרנות."),
    "riddle_detail": ("Make room for a little mystery.", "פתרו חידות והשאירו מקום לקצת מסתורין."),
    "task_detail": ("Get everyone in on the action.", "שלבו את כולם במשימות קבוצתיות."),
    "mixed_detail": ("Bring all three styles to the table.", "שלבו שאלות, חידות ומשימות במשחק אחד."),
    "audience_step": ("Audience", "קהל יעד"),
    "content_step": ("Game content", "תוכן המשחק"),
    "design_step": ("Design", "עיצוב"),
    "summary_step": ("Summary", "סיכום"),
    "audience_detail": ("Who will be playing?", "מי ישתתף במשחק?"),
    "content_detail": ("Set the pace, style, and language of your game.", "בחרו את הקצב, הסגנון והשפה של המשחק."),
    "design_detail": ("Choose the look of your cards and printable PDF.", "בחרו את מראה הקלפים וקובץ ה-PDF להדפסה."),
    "summary_detail": ("Check the details before creating your game.", "בדקו את הפרטים לפני יצירת המשחק."),
    "previous": ("Previous", "הקודם"),
    "next": ("Next", "הבא"),
    "edit": ("Edit {step}", "עריכת {step}"),
    "progress": ("Game creation steps", "שלבי יצירת המשחק"),
    "empty": ("None", "ללא"),
    "ready": ("Ready to play", "מוכנים לשחק"),
    "approved_detail": ("Your game is approved and ready to print.", "המשחק אושר ומוכן להדפסה."),
})

STAGES = ("audience", "content", "design", "summary")
CHOICES = {
    "audience", "game_type", "difficulty", "language", "theme",
}
STYLE_PATH = Path(__file__).with_name("studio.css")

PALETTE = {
    "cream": "#FAF7F2",
    "beige": "#E8D9CB",
    "rose": "#D5B0A8",
    "gold": "#B49A70",
    "brown": "#49382F",
}


# Original line art used across the brand, collection, and workflow screens.
SPARKLE = '<path d="M16 3c0 8 5 13 13 13-8 0-13 5-13 13 0-8-5-13-13-13 8 0 13-5 13-13Z"/>'
ICONS = {
    "trivia": '<circle cx="16" cy="16" r="12"/><path d="M12 12a4 4 0 1 1 6 3.5c-2 1-2 2-2 3"/><circle cx="16" cy="23" r=".7"/>',
    "riddle": '<path d="m16 3 13 13-13 13L3 16Z"/><path d="m16 9 7 7-7 7-7-7Z"/>',
    "task": '<path d="M6 25 25 6M12 6h13v13"/><path d="M5 9v10m-4-5h8"/>',
    "mixed": '<rect x="5" y="7" width="14" height="20" rx="2" transform="rotate(-13 12 17)"/>'
             '<rect x="15" y="5" width="12" height="20" rx="2" transform="rotate(12 21 15)"/>',
    "approved": '<circle cx="16" cy="16" r="12"/><path d="m10 16 4 4 8-8"/>',
}

LOGO = (
    '<svg viewBox="0 0 52 48" width="48" height="44" aria-hidden="true" fill="none" '
    'stroke="currentColor" stroke-width="1.4">'
    '<rect x="6" y="10" width="23" height="32" rx="4" transform="rotate(-15 18 26)"/>'
    '<rect fill="var(--cream)" x="16" y="8" width="23" height="32" rx="4" transform="rotate(11 27 24)"/>'
    '<path d="m27 17 5 7-5 7-5-7Z"/><g transform="translate(34 0) scale(.55)">'
    f'{SPARKLE}</g></svg>'
)

HERO_ART = """
<svg class="hero-art" viewBox="0 0 495 430" aria-hidden="true" fill="none">
  <defs>
    <filter id="card-shadow" x="-.25" y="-.25" width="1.5" height="1.5">
      <feDropShadow dx="0" dy="10" stdDeviation="7" flood-color="var(--brown)" flood-opacity=".15"/>
    </filter>
    <pattern id="studio-pattern" width="19" height="19" patternUnits="userSpaceOnUse">
      <path d="M9.5 3 16 9.5 9.5 16 3 9.5Z" stroke="var(--gold)" stroke-opacity=".42"/>
    </pattern>
  </defs>
  <circle cx="254" cy="212" r="177" fill="var(--beige)" opacity=".6"/>
  <circle cx="254" cy="212" r="164" stroke="var(--gold)" stroke-dasharray="2 6"/>
  <g filter="url(#card-shadow)" transform="translate(97 116) rotate(-23 86 123)">
    <rect width="172" height="246" rx="15" fill="var(--brown)" stroke="var(--gold)"/>
    <rect x="10" y="10" width="152" height="226" rx="10" fill="url(#studio-pattern)" stroke="var(--gold)"/>
  </g>
  <g filter="url(#card-shadow)" transform="translate(259 91) rotate(21 84 123)">
    <rect width="168" height="246" rx="15" fill="var(--rose)" stroke="var(--gold)"/>
    <rect x="11" y="11" width="146" height="224" rx="9" stroke="var(--brown)" stroke-opacity=".4"/>
    <path d="M84 20v206M25 123h118" stroke="var(--brown)" stroke-opacity=".3"/>
  </g>
  <g filter="url(#card-shadow)" transform="translate(180 79) rotate(-6 84 127)">
    <rect width="168" height="254" rx="15" fill="var(--cream)" stroke="var(--gold)"/>
    <rect x="10" y="10" width="148" height="234" rx="10" stroke="var(--gold)"/>
    <path d="m27 22 5 8-5 8-5-8Zm114 194 5 8-5 8-5-8Z" fill="var(--brown)"/>
    <circle cx="84" cy="127" r="59" stroke="var(--gold)" stroke-dasharray="2 4"/>
    <circle cx="84" cy="127" r="49" stroke="var(--gold)"/>
    <path d="M84 85c0 29 13 42 42 42-29 0-42 13-42 42 0-29-13-42-42-42 29 0 42-13 42-42Z"
          fill="var(--rose)" stroke="var(--brown)" stroke-width="1.2"/>
    <path d="M84 106v42m-21-21h42" stroke="var(--brown)" stroke-opacity=".55"/>
  </g>
  <path d="M109 54q0 21 21 21-21 0-21 21 0-21-21-21 21 0 21-21Zm294 266q0 19 19 19-19 0-19 19 0-19-19-19 19 0 19-19Z"
        fill="var(--gold)"/>
  <circle cx="391" cy="66" r="3" fill="var(--brown)"/>
  <circle cx="85" cy="348" r="3" fill="var(--brown)"/>
</svg>
"""


def translate(key: str, **values: object) -> str:
    return LABELS[key][st.session_state.get("ui_language", "en") == "he"].format(**values)


def svg_image(markup: str, class_name: str) -> str:
    # Streamlit sanitizes inline SVG in HTML. These static assets render as local data images.
    for color, hex_value in PALETTE.items():
        markup = markup.replace(f"var(--{color})", hex_value)
    markup = markup.replace("currentColor", PALETTE["brown"])
    svg = markup.replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" ', 1)
    encoded = b64encode(svg.encode()).decode()
    return f'<img class="{class_name}" src="data:image/svg+xml;base64,{encoded}" alt="">'


def icon(name: str) -> str:
    return svg_image(
        '<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        f'stroke-width="1.3" stroke-linecap="round">{ICONS[name]}</svg>',
        "studio-icon",
    )


def brand_header() -> None:
    st.html(STYLE_PATH)
    state = st.session_state
    state.setdefault("ui_language", "en")
    direction = "rtl" if state.ui_language == "he" else "ltr"
    align = "right" if direction == "rtl" else "left"
    palette = "".join(f"--{name}: {color};" for name, color in PALETTE.items())
    st.html(f'<style>.stApp {{ {palette} }} '
            f'[data-testid="stMainBlockContainer"] {{ direction: {direction}; '
            f'--hero-align: {align}; }}</style>')
    with st.container(key="brand_bar"):
        brand, language = st.columns([3, 2], vertical_alignment="center")
        brand.html(f'<div class="brand" dir="ltr">{svg_image(LOGO, "studio-logo")}<span>PlayCraft AI</span></div>')
        language.selectbox(
            translate("interface"), ("en", "he"), key="ui_language",
            format_func={"en": "English", "he": "עברית"}.get,
            label_visibility="collapsed",
        )


def landing() -> bool:
    with st.container(key="hero"):
        copy, art = st.columns([1, 1], vertical_alignment="center")
        with copy:
            st.html(
                '<p class="hero-tagline" lang="en" dir="ltr">THE ART OF PLAY.</p>'
                f'<h1 class="hero-title" lang="{st.session_state.ui_language}">{translate("headline")}</h1>'
                f'<p class="hero-intro">{translate("intro")}</p>'
            )
            create = st.button(translate("create"), key="create_game", type="primary")
        art.html(svg_image(HERO_ART, "hero-art"))
    entries = "".join(
        f'<article class="collection-card">{icon(kind)}<h3>{translate(kind)}</h3>'
        f'<p>{translate(kind + "_detail")}</p></article>'
        for kind in ("trivia", "riddle", "task", "mixed")
    )
    st.html(f'<section><h2 class="collection-title">{translate("collection")}</h2>'
            f'<div class="collection-grid">{entries}</div></section>')
    return create


def screen_content(screen: str):
    # A new screen mounts a new block. Widget reruns keep the current block mounted.
    return st.container(key=f"studio_enter_{screen}")


def progress(current: int) -> None:
    items = "".join(
        f'<li class="{("current" if index == current else "done" if index < current else "pending")}"'
        f'{(" aria-current=\"step\"" if index == current else "")}>'
        f'<span>{index + 1}</span><strong>{translate(stage + "_step")}</strong></li>'
        for index, stage in enumerate(STAGES)
    )
    st.html(f'<ol class="studio-progress" aria-label="{translate("progress")}">{items}</ol>')


def theme_style(theme: str) -> str:
    colors = THEMES[theme]
    style = f'--paper:{colors["background"]};--edge:{colors["border"]};--ink:{colors["text"]}'
    if "accent" in colors:
        style += f';--accent:{colors["accent"]}'
    return style


def card_markup(card: GameCard, number: int, show_answers: bool, background: str) -> str:
    options = ""
    if card.card_type == "trivia" and card.options:
        options = "<ul>" + "".join(f"<li><bdi>{escape(option)}</bdi></li>" for option in card.options) + "</ul>"
    answer = ""
    if show_answers and card.answer:
        answer = f'<p class="answer"><strong>{translate("answer")}</strong> · <bdi>{escape(card.answer)}</bdi></p>'
    return (
        f'<article class="game-card" style="--paper:{background}"><header>'
        f'<span>{translate("card", number=number)} · {translate(card.card_type)}</span>'
        f'<span>{translate("points", points=card.points)}</span></header>'
        f'<p><bdi>{escape(card.content)}</bdi></p>{options}{answer}</article>'
    )


def theme_gallery(selected: str) -> DesignTheme:
    themes = get_args(DesignTheme)
    sample = GameCard(card_type="trivia", content=translate("theme_sample"), points=5)
    panels = []
    for theme in themes:
        backgrounds = card_backgrounds(theme)
        colors = THEMES[theme]
        palette = backgrounds if theme == "bloom" else (colors["background"], colors["border"], colors["text"])
        swatches = "".join(f'<span style="background:{color}"></span>' for color in palette)
        panels.append(
            f'<div class="theme-sample" data-theme="{theme}" style="{theme_style(theme)}">'
            f'{card_markup(sample, 1, False, backgrounds[0])}'
            f'<h3>{translate(theme)}</h3><div class="theme-swatches">{swatches}</div></div>'
        )
    labels = {theme: translate(theme) for theme in themes}
    with st.container(key="theme_picker"):
        st.html(f'<div class="theme-grid" aria-hidden="true">{"".join(panels)}</div>')
        return st.radio(
            translate("theme"), themes, label_visibility="collapsed", key="theme",
            index=themes.index(selected) if selected in themes else 0, format_func=labels.__getitem__,
        )


def request_summary(fields: tuple[str, ...], values: dict[str, str | int]) -> None:
    entries = []
    for field in fields:
        value = values[field]
        if field in CHOICES:
            value = translate(str(value))
        entries.append(
            f'<div><dt>{translate(field)}</dt><dd><bdi>'
            f'{escape(str(value) if value != "" else translate("empty"))}</bdi></dd></div>'
        )
    st.html(f'<dl class="request-summary">{"".join(entries)}</dl>')


def loading_panel() -> str:
    language = st.session_state.ui_language
    direction = "rtl" if language == "he" else "ltr"
    cards = "".join(
        f'<span class="motion-card"><span>{symbol}</span></span>'
        for symbol in ("✧", "?", "?", "?", "✧")
    )
    return (
        f'<section class="loading-panel" role="status" lang="{language}" dir="{direction}">'
        f'<div class="card-motion" aria-hidden="true">{cards}</div>'
        f'<h1>{translate("loading_title")}</h1>'
        f'<p>{translate("loading_detail")}</p></section>'
    )


def success_panel(title: str) -> None:
    st.html(
        f'<section class="approval-panel">{icon("approved")}'
        f'<p class="approval-title">{translate("ready")}</p>'
        f'<h1 dir="auto">{escape(title)}</h1>'
        f'<p>{translate("approved_detail")}</p></section>'
    )
