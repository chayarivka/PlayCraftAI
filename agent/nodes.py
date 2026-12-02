import json

from config import llm, MAX_RETRIES
from models.schemas import Game
from agent.state import GameState
from agent.prompts import GAME_SYSTEM_PROMPT
from langgraph.types import interrupt


game_llm = llm.with_structured_output(Game)


def generate_game(state: GameState) -> dict:
    data = {
        "request": state["request"].model_dump(),
        "previous_game": (
            state["game"].model_dump()
            if state["game"] else None
        ),
        "validation_errors": state["validation_errors"],
        "human_feedback": state["human_feedback"]
    }

    messages = [
        ("system", GAME_SYSTEM_PROMPT),
        ("human", json.dumps(data, ensure_ascii=False))
    ]

    game = game_llm.invoke(messages)

    requested_count = state["request"].card_count

    if len(game.cards) > requested_count:
        game.cards = game.cards[:requested_count]

    return {"game": game}

def validate_game(state: GameState) -> dict:
    game = state["game"]
    request = state["request"]
    errors = []

    if game is None:
        return {"validation_errors": ["No game generated"]}

    if len(game.cards) != request.card_count:
        errors.append(
            f"Expected {request.card_count} cards, "
            f"got {len(game.cards)}"
        )

    seen = set()

    for index, card in enumerate(game.cards, start=1):
        content = card.content.strip().casefold()

        if content in seen:
            errors.append(f"Card {index}: Duplicate content")

        seen.add(content)

        if request.game_type != "mixed":
            if card.card_type != request.game_type:
                errors.append(
                    f"Card {index}: Incorrect card type"
                )

        if card.card_type in ("trivia", "riddle"):
            if not card.answer or not card.answer.strip():
                errors.append(f"Card {index}: Missing answer")

        if card.card_type == "trivia":
            if len(card.options) < 2:
                errors.append(
                    f"Card {index}: Not enough options"
                )

            if card.answer not in card.options:
                errors.append(
                    f"Card {index}: Answer not in options"
                )
            normalized_options = [
                option.strip().casefold()
                for option in card.options
            ]

            if len(normalized_options) != len(set(normalized_options)):
                errors.append(
                    f"Card {index}: Duplicate answer options"
                )

    return {"validation_errors": errors}

def route_after_validation(state: GameState) -> str:
    if not state["validation_errors"]:
        return "human_review"

    if state["retry_count"] >= MAX_RETRIES:
        return "failed"

    return "retry"


def prepare_retry(state: GameState) -> dict:
    return {
        "retry_count": state["retry_count"] + 1
    }


def human_review(state: GameState) -> dict:
    decision = interrupt({
        "game": state["game"].model_dump(),
        "message": "Approve the game or provide feedback"
    })

    return {
        "approved": decision["approved"],
        "human_feedback": decision.get("feedback", ""),
        "retry_count": 0
    }


def route_after_review(state: GameState) -> str:
    if state["approved"]:
        return "approved"

    return "revise"