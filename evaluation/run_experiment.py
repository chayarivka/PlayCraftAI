from services.game_service import start_game
from models.schemas import GameRequest
from langsmith import Client

from evaluation.dataset import DATASET_NAME
from evaluation.evaluators import (
    card_count,
    card_type,
    unique_cards,
    unique_options,
    answer_validity,
    evaluate_quality
)


def target(inputs: dict) -> dict:
    request = GameRequest(**inputs["request"])

    _, result = start_game(request)

    if result["game"] is None:
        raise RuntimeError("Game generation failed")

    return {
        "game": result["game"].model_dump(),
        "validation_errors": result["validation_errors"],
        "retry_count": result["retry_count"]
    }


def run_experiment():
    client = Client()

    client.evaluate(
        target,
         data=DATASET_NAME,

        evaluators=[
            card_count,
            card_type,
            unique_cards,
            unique_options,
            answer_validity,
            evaluate_quality
        ],
        experiment_prefix="PlayCraftAI-Improved-V2",

        max_concurrency=1
    )


if __name__ == "__main__":
    run_experiment()