from models.schemas import GameRequest
from services.game_service import start_game, review_game


request = GameRequest(
    title="Fun General Knowledge",
    audience="family",
    participants=6,
    min_age=10,
    max_age=50,
    duration_minutes=20,
    card_count=5,
    game_type="trivia",
    difficulty="medium",
    language="he",
    theme="elegant"
)

thread_id, result = start_game(request)

print("\n--- Generated Game ---")

if result["game"]:
    print(result["game"].model_dump_json(indent=2))

print("\n--- Validation Errors ---")
print(result["validation_errors"])

print("\n--- Retry Count ---")
print(result["retry_count"])

if result.get("__interrupt__"):
    print("\nGraph paused successfully")

    revised_result = review_game(
        thread_id,
        approved=False,
        feedback="שנה את כל השאלות לשאלות בנושא בעלי חיים בלבד."
    )

    print("\n--- Revised Game ---")
    print(revised_result["game"].model_dump_json(indent=2))

    print("\n--- Validation Errors ---")
    print(revised_result["validation_errors"])

    if revised_result.get("__interrupt__"):
        print("\nGraph paused again successfully")

        final_result = review_game(
            thread_id,
            approved=True
        )

        print("\n--- Final Approval ---")
        print(final_result["approved"])
    else:
        print("\nRevision failed")
else:
    print("\nGraph did not reach human review")