from contextlib import nullcontext
from html import escape
import re
from typing import get_args

import streamlit as st
from pydantic import ValidationError

from models.card_themes import card_backgrounds
from models.schemas import DesignTheme, Game, GameCard, GameRequest
from services import pdf_service

from studio_ui import (
    STAGES, brand_header, landing, loading_panel, progress, request_summary,
    screen_content, success_panel, theme_gallery, theme_style, translate,
)


INITIAL_WORKFLOW = {
    "request": None,
    "thread_id": None,
    "game": None,
    "status": "landing",
    "validation_errors": (),
    "human_feedback": "",
    "approved": False,
    "pdf_bytes": None,
    "workflow_error": None,
}


STEP_FIELDS = (
    (("audience", "participants"), ("min_age", "max_age")),
    (("title",), ("game_type", "difficulty"), ("duration_minutes", "card_count"),
     ("language",), ("additional_info",)),
    (("theme",),),
)
REQUEST_FIELDS = tuple(field for step in STEP_FIELDS for row in step for field in row)
DEFAULT_REQUEST = {
    "title": "",
    "audience": "family",
    "participants": 4,
    "min_age": 8,
    "max_age": 12,
    "duration_minutes": 30,
    "card_count": 9,
    "game_type": "mixed",
    "difficulty": "medium",
    "theme": "elegant",
    "additional_info": "",
}


def reset_game() -> None:
    state = st.session_state
    state.update(INITIAL_WORKFLOW)
    state.pop("feedback_open", None)
    state.pop("feedback_input", None)
    state.pop("show_answers", None)


def start_wizard() -> None:
    reset_game()
    st.session_state.update(
        status="setup", wizard_step=0,
        draft={**DEFAULT_REQUEST, "language": st.session_state.ui_language},
    )


def request_widget(name: str, default: str | int) -> str | int:
    field = GameRequest.model_fields[name]
    label = translate(name)
    if field.annotation is int:
        constraint = field.metadata[0]
        minimum = constraint.ge if hasattr(constraint, "ge") else constraint.gt + 1
        return st.number_input(label, min_value=minimum, value=default, step=1, key=name)
    if field.annotation is str:
        widget = st.text_area if name == "additional_info" else st.text_input
        return widget(label, value=default, key=name)

    options = get_args(DesignTheme if name == "theme" else field.annotation)
    widget = st.radio if name == "theme" else st.selectbox
    labels = {option: translate(option) for option in options}
    index = options.index(default) if default in options else 0
    return widget(label, options, index=index, format_func=labels.__getitem__, key=name)


def validate_request(values: dict[str, str | int], stage: int) -> str | None:
    if stage in (0, 3) and values["min_age"] > values["max_age"]:
        return "ages"
    if stage in (1, 3) and not values["title"].strip():
        return "blank"
    return None


def move_to_step(step: int) -> None:
    st.session_state.wizard_step = step
    st.rerun()


def request_wizard() -> None:
    state = st.session_state
    step = state.wizard_step
    stage = STAGES[step]
    values = state.draft
    progress(step)
    with st.container(key="wizard"):
        with screen_content(stage):
            st.html(f'<h1 class="wizard-title">{translate(stage + "_step")}</h1>'
                    f'<p class="wizard-description">{translate(stage + "_detail")}</p>')
            if stage == "summary":
                request_summary(REQUEST_FIELDS, values)
                for index, column in enumerate(st.columns(3)):
                    label = translate("edit", step=translate(STAGES[index] + "_step"))
                    if column.button(label, key=f"edit_{STAGES[index]}"):
                        move_to_step(index)
            else:
                if stage == "design":
                    theme_gallery()
                for row in STEP_FIELDS[step]:
                    if len(row) == 1:
                        name = row[0]
                        values[name] = request_widget(name, values[name])
                    else:
                        for column, name in zip(st.columns(len(row)), row):
                            with column:
                                values[name] = request_widget(name, values[name])
        with st.container(key="wizard_nav"):
            previous, forward = st.columns(2)
            if step and previous.button(translate("previous"), key="previous"):
                move_to_step(step - 1)
            final = stage == "summary"
            if forward.button(
                translate("generate" if final else "next"),
                key="generate" if final else "next", type="primary",
            ):
                error = validate_request(values, step)
                if error:
                    st.error(translate(error))
                elif not final:
                    move_to_step(step + 1)
                else:
                    try:
                        request = GameRequest.model_validate({**values, "title": values["title"].strip()})
                    except ValidationError:
                        st.error(translate("invalid_form"))
                        return
                    reset_game()
                    state.request = request
                    queue_generation("generating")


def queue_generation(operation: str, feedback: str = "") -> None:
    st.session_state.update(status=operation, human_feedback=feedback)
    st.rerun()


def run_agent(operation: str, feedback: str = "") -> None:
    state = st.session_state
    state.update(
        status=operation, approved=False, pdf_bytes=None, workflow_error=None,
        validation_errors=(), human_feedback=feedback,
    )
    loading = st.empty()
    if operation != "approving":
        loading.html(loading_panel())
    try:
        with st.spinner(translate("approving")) if operation == "approving" else nullcontext():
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
    finally:
        loading.empty()
    st.rerun()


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


def game_preview(game: Game, request: GameRequest) -> None:
    direction = "rtl" if request.language == "he" else "ltr"
    title = "" if st.session_state.approved else f'<h1 class="preview-title">{escape(game.title)}</h1>'
    st.html(
        f'<section dir="{direction}" lang="{request.language}">'
        f'{title}'
        f'<div class="game-instructions"><h3>{translate("instructions")}</h3>'
        f'<p><bdi>{escape(game.instructions)}</bdi></p></div></section>'
    )
    show_answers = st.toggle(translate("answers"), key="show_answers")
    backgrounds = card_backgrounds(request.theme)
    cards = "".join(
        card_markup(card, index + 1, show_answers, backgrounds[index % len(backgrounds)])
        for index, card in enumerate(game.cards)
    )
    st.html(
        f'<div dir="{direction}" lang="{request.language}" class="card-grid" data-theme="{request.theme}" '
        f'style="{theme_style(request.theme)}">{cards}</div>'
    )


def review_controls() -> None:
    st.html(f'<h2>{translate("review")}</h2>')
    approve, revise = st.columns(2)
    if approve.button(translate("approve"), key="approve", type="primary"):
        run_agent("approving")
    if revise.button(translate("changes"), key="changes"):
        st.session_state.feedback_open = True
    if st.session_state.get("feedback_open"):
        with st.form("revision", clear_on_submit=True):
            feedback = st.text_area(translate("feedback"), key="feedback_input").strip()
            submitted = st.form_submit_button(translate("submit"), type="primary")
        if submitted:
            if feedback:
                st.session_state.feedback_open = False
                queue_generation("revising", feedback)
            else:
                st.error(translate("feedback_required"))


def export_controls() -> None:
    state = st.session_state
    if state.approved is not True:
        return
    if state.pdf_bytes is None and st.button(translate("export"), key="export", type="primary"):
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
        else:
            st.rerun()
    if state.pdf_bytes is not None:
        st.download_button(
            translate("download"), state.pdf_bytes, "playcraft-game.pdf", "application/pdf",
            on_click="ignore", type="primary",
        )


def main() -> None:
    st.set_page_config(page_title="PlayCraft AI", layout="wide")
    state = st.session_state
    if "status" not in state:
        reset_game()
    brand_header()

    if state.status == "landing":
        if landing():
            start_wizard()
            st.rerun()
    elif state.status in {"setup", "validation_failed", "error"}:
        if state.status == "validation_failed":
            st.error(translate("validation_failed"))
        if state.workflow_error:
            st.error(translate(state.workflow_error))
        request_wizard()
        if state.status != "setup":
            st.button(translate("new"), key="new_game", on_click=start_wizard)
    elif state.status in {"generating", "revising"}:
        run_agent(state.status, state.human_feedback)
    elif state.status == "review":
        with screen_content("review"):
            game_preview(state.game, state.request)
        with st.container(key="review_actions"):
            review_controls()
        st.button(translate("new"), key="new_game", on_click=start_wizard)
    elif state.status == "approved" and state.approved is True:
        with screen_content("approved"):
            success_panel(state.game.title)
            with st.container(key="approved_actions"):
                request_summary(("game_type", "card_count", "duration_minutes", "theme"),
                                state.request.model_dump())
                export, create = st.columns(2)
                with export:
                    export_controls()
                create.button(translate("another"), key="new_game", on_click=start_wizard)
            game_preview(state.game, state.request)


if __name__ == "__main__":
    main()
