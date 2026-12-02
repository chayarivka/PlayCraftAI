from typing import TypedDict
from models.schemas import GameRequest, Game


class GameState(TypedDict):
    request: GameRequest
    game: Game | None
    validation_errors: list[str]
    retry_count: int
    human_feedback: str
    approved: bool