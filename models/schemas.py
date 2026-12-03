from typing import Literal
from pydantic import BaseModel, Field


Audience = Literal["family", "class", "camp", "group"]
CardType = Literal["trivia", "riddle", "task"]
GameType = Literal["trivia", "riddle", "task", "mixed"]
Language = Literal["he", "en"]
Difficulty = Literal["easy", "medium", "hard", "mixed"]
DesignTheme = Literal["elegant", "royal", "bloom"]
LegacyDesignTheme = Literal["fun", "classic"]


class GameRequest(BaseModel):
    title: str = Field(min_length=1)
    audience: Audience
    participants: int = Field(ge=1)
    min_age: int = Field(ge=0)
    max_age: int = Field(ge=0)
    duration_minutes: int = Field(gt=0)
    card_count: int = Field(gt=0)
    game_type: GameType
    difficulty: Difficulty
    language: Language
    theme: DesignTheme | LegacyDesignTheme
    additional_info: str = ""


class GameCard(BaseModel):
    card_type: CardType
    content: str = Field(min_length=1)
    options: list[str] = Field(default_factory=list)
    answer: str | None = None
    points: int = Field(ge=0)


class Game(BaseModel):
    title: str = Field(min_length=1)
    instructions: str = Field(min_length=1)
    cards: list[GameCard] = Field(min_length=1)