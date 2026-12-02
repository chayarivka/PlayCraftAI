from unittest.mock import patch

from models.schemas import GameRequest, Game, GameCard
from services.game_service import start_game, review_game


request = GameRequest(
    title="Test Game",
    audience="class",
    participants=20,
    min_age=10,
    max_age=12,
    duration_minutes=15,
    card_count=2,
    game_type="trivia",
    difficulty="easy",
    language="he",
    theme="classic"
)

card1 = GameCard(
    card_type="trivia",
    content="כמה ימים יש בשבוע?",
    options=["5", "7", "9"],
    answer="7",
    points=1
)

card2 = GameCard(
    card_type="trivia",
    content="כמה חודשים יש בשנה?",
    options=["10", "12", "14"],
    answer="12",
    points=1
)

invalid_game = Game(
    title="משחק ידע כללי",
    instructions="ענו על השאלות",
    cards=[card1]
)

valid_game = invalid_game.model_copy(
    update={"cards": [card1, card2]}
)

with patch("agent.nodes.game_llm") as mock_llm:

    mock_llm.invoke.side_effect = [
        invalid_game,
        valid_game
    ]

    thread_id, result = start_game(request)

    print("Retry count:", result["retry_count"])
    print("Validation errors:", result["validation_errors"])
    print("Card count:", len(result["game"].cards))
    print("Model calls:",mock_llm.invoke.call_count)

    assert result["retry_count"] == 1
    assert result["validation_errors"] == []
    assert len(result["game"].cards) == 2
    assert mock_llm.invoke.call_count == 2
    assert result.get("__interrupt__")

    final_result = review_game(thread_id, approved=True)

    assert final_result["approved"]

    print("Retry test passed successfully")