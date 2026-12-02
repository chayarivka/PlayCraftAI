from html import escape
import re
from typing import get_args

import streamlit as st
from pydantic import ValidationError

from models.schemas import Game, GameCard, GameRequest
from services import pdf_service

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
    "generating": ("Creating your game…", "המשחק בהכנה…"),
    "revising": ("Updating your game…", "המשחק מתעדכן…"),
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

CSS = """
<style>
.stApp { background: linear-gradient(145deg, #f4efff, #fafffc 62%, #fff5ee); }
[data-testid="stMainBlockContainer"] {
    max-width: 72rem; padding-top: 2rem; padding-bottom: 3rem;
}
[data-testid="stForm"], .game-instructions {
    background: #ffffffd9; border: 1px solid #ded7ec; border-radius: 1.2rem;
    padding: clamp(1rem, 3vw, 1.6rem);
}
.stButton button, .stFormSubmitButton button, .stDownloadButton button {
    border-radius: .8rem;
}
.stButton button[kind="primary"], .stFormSubmitButton button[kind="primary"] {
    background: #67469d; border-color: #67469d; color: white;
}
.theme-grid, .card-grid {
    display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 15rem), 1fr));
    gap: .85rem; margin-block: .5rem;
}
.theme-sample, .game-card {
    border: 1px solid var(--edge); background: var(--paper); color: var(--ink);
    border-radius: 1rem; padding: 1rem; overflow-wrap: anywhere;
}
.theme-sample { border-inline-start-width: .35rem; font-weight: 650; }
.game-card header {
    display: flex; flex-wrap: wrap; justify-content: space-between; gap: .35rem;
    font-size: .85rem; font-weight: 650; margin-bottom: .65rem;
}
.game-card p, .game-instructions p { white-space: pre-wrap; margin: 0; }
.game-card ul { padding-inline-start: 1.25rem; margin-block: .5rem; }
.game-card p.answer { margin-top: .75rem; }
</style>
"""

INITIAL_WORKFLOW = {
    "request": None,
    "thread_id": None,
    "game": None,
    "status": "setup",
    "validation_errors": (),
    "human_feedback": "",
    "approved": False,
    "pdf_bytes": None,
    "workflow_error": None,
}


def translate(key: str, **values: object) -> str:
    return LABELS[key][st.session_state.get("ui_language", "en") == "he"].format(**values)


def reset_game() -> None:
    state = st.session_state
    state.update(INITIAL_WORKFLOW)
    state.pop("feedback_open", None)
    state.pop("feedback_input", None)
    state.pop("show_answers", None)


def theme_style(theme: str) -> str:
    colors = pdf_service.THEMES[theme]
    return f'--paper:{colors["background"]};--edge:{colors["border"]};--ink:{colors["text"]}'


def request_form() -> None:
    st.header(translate("setup"))
    samples = "".join(
        f'<div class="theme-sample" style="{theme_style(theme)}">{translate(theme)}</div>'
        for theme in pdf_service.THEMES
    )
    st.html(f'<div class="theme-grid">{samples}</div>')

    with st.form("game_request", border=False):
        fields = GameRequest.model_fields
        values = {"title": st.text_input(translate("title"), key="title").strip()}
        rows = (
            (("audience", "family"), ("participants", 4)),
            (("min_age", 8), ("max_age", 12)),
            (("duration_minutes", 30), ("card_count", 9)),
            (("game_type", "mixed"), ("difficulty", "medium")),
            (("language", st.session_state.ui_language), ("theme", "elegant")),
        )
        for row in rows:
            for column, (name, default) in zip(st.columns(2), row):
                with column:
                    field = fields[name]
                    if field.annotation is int:
                        constraint = field.metadata[0]
                        minimum = constraint.ge if hasattr(constraint, "ge") else constraint.gt + 1
                        values[name] = st.number_input(
                            translate(name), min_value=minimum, value=default, step=1, key=name
                        )
                    else:
                        options = get_args(field.annotation)
                        values[name] = st.selectbox(
                            translate(name), options, index=options.index(default),
                            format_func=translate, key=name,
                        )
        values["additional_info"] = st.text_area(translate("additional_info"), key="additional_info")
        submitted = st.form_submit_button(translate("generate"), type="primary")

    if submitted:
        if not values["title"]:
            st.error(translate("blank"))
        elif values["min_age"] > values["max_age"]:
            st.error(translate("ages"))
        else:
            try:
                request = GameRequest.model_validate(values)
            except ValidationError:
                st.error(translate("invalid_form"))
                return
            reset_game()
            st.session_state.request = request
            run_agent("generating")


def run_agent(operation: str, feedback: str = "") -> None:
    state = st.session_state
    state.update(
        status=operation, approved=False, pdf_bytes=None, workflow_error=None,
        validation_errors=(), human_feedback=feedback,
    )
    try:
        with st.spinner(translate(operation)):
            # Load configuration on demand so the form works without API credentials.
            from services import game_service

            if operation == "generating":
                state.thread_id, result = game_service.start_game(state.request)
            else:
                result = game_service.review_game(
                    state.thread_id, approved=operation == "approving", feedback=feedback
                )
            state.validation_errors = result.get("validation_errors", [])
            game = result.get("game")
            state.game = None
            if state.validation_errors:
                state.status = "validation_failed"
            elif game and result.get("__interrupt__"):
                state.game = Game.model_validate(game)
                state.status = "review"
            elif operation == "approving" and game and result.get("approved") is True:
                state.game = Game.model_validate(game)
                state.update(status="approved", approved=True)
            else:
                state.update(status="error", workflow_error="agent_error")
    except Exception as error:
        message = "configuration" if isinstance(error, ValueError) and (
            str(error) == "OPENAI_API_KEY is missing"
        ) else "agent_error"
        state.update(status="error", workflow_error=message, game=None)
    st.rerun()


def card_markup(card: GameCard, number: int, show_answers: bool) -> str:
    options = ""
    if card.card_type == "trivia" and card.options:
        options = "<ul>" + "".join(f"<li>{escape(option)}</li>" for option in card.options) + "</ul>"
    answer = ""
    if show_answers and card.answer:
        answer = f'<p class="answer"><strong>{translate("answer")}</strong> · {escape(card.answer)}</p>'
    return (
        '<article class="game-card"><header>'
        f'<span>{translate("card", number=number)} · {translate(card.card_type)}</span>'
        f'<span>{translate("points", points=card.points)}</span></header>'
        f'<p>{escape(card.content)}</p>{options}{answer}</article>'
    )


def game_preview(game: Game, request: GameRequest) -> None:
    show_answers = st.toggle(translate("answers"), key="show_answers")
    direction = "rtl" if request.language == "he" else "ltr"
    cards = "".join(card_markup(card, number, show_answers) for number, card in enumerate(game.cards, 1))
    st.html(
        f'<section dir="{direction}" lang="{request.language}">'
        f'<h2>{escape(game.title)}</h2>'
        f'<div class="game-instructions"><h3>{translate("instructions")}</h3>'
        f'<p>{escape(game.instructions)}</p></div>'
        f'<div class="card-grid" style="{theme_style(request.theme)}">{cards}</div></section>'
    )


def review_controls() -> None:
    st.header(translate("review"))
    approve, revise = st.columns(2)
    if approve.button(translate("approve"), key="approve", type="primary"):
        run_agent("approving")
    if revise.button(translate("changes"), key="changes"):
        st.session_state.feedback_open = True
    if st.session_state.get("feedback_open"):
        with st.form("revision", clear_on_submit=True):
            feedback = st.text_area(translate("feedback"), key="feedback_input").strip()
            submitted = st.form_submit_button(translate("submit"))
        if submitted:
            if feedback:
                st.session_state.feedback_open = False
                run_agent("revising", feedback)
            else:
                st.error(translate("feedback_required"))


def export_controls() -> None:
    state = st.session_state
    st.success(translate("approved"))
    if state.pdf_bytes is None and st.button(translate("export"), key="export"):
        try:
            with st.spinner(translate("exporting")):
                state.pdf_bytes = pdf_service.generate_pdf(state.game, state.request, state.approved)
        except FileNotFoundError:
            st.error(translate("font_error"))
        except ValueError as error:
            match = re.match(r"Card (\d+) is too long for the PDF layout\.", str(error))
            st.error(translate("overflow", number=match[1]) if match else translate("pdf_error"))
        except Exception:
            st.error(translate("pdf_error"))
    if state.pdf_bytes is not None:
        st.download_button(
            translate("download"), state.pdf_bytes, "playcraft-game.pdf", "application/pdf",
            on_click="ignore",
        )


def main() -> None:
    st.set_page_config(page_title="PlayCraftAI", layout="wide")
    if "status" not in st.session_state:
        reset_game()
    st.selectbox(
        "Interface language / שפת הממשק", ("en", "he"), key="ui_language",
        format_func={"en": "English", "he": "עברית"}.get, width=260,
    )
    direction = "rtl" if st.session_state.ui_language == "he" else "ltr"
    st.html(CSS + f'<style>[data-testid="stMainBlockContainer"] {{ direction: {direction}; }}</style>')
    st.title("PlayCraftAI", anchor=False)
    st.caption(translate("intro"))

    state = st.session_state
    if state.status != "setup":
        st.button(translate("new"), key="new_game", on_click=reset_game)
    if state.status == "validation_failed":
        st.error(translate("validation_failed"))
    if state.workflow_error:
        st.error(translate(state.workflow_error))
    if state.status in {"setup", "validation_failed", "error"}:
        request_form()
    elif state.status in {"review", "approved"}:
        game_preview(state.game, state.request)
        if state.status == "review":
            review_controls()
        elif state.approved is True:
            export_controls()


if __name__ == "__main__":
    main()
