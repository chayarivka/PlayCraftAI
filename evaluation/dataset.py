from config import llm
from langsmith import Client
from models.schemas import GameRequest

DATASET_NAME = "PlayCraftAI Evaluation Dataset"

TEST_CASES = [
    ("Family Quiz", "family", 6, 8, 60, 20, 9, "trivia", "easy", "he", "elegant"),
    ("Class Riddles", "class", 25, 10, 12, 20, 9, "riddle", "medium", "he", "fun"),
    ("Camp Tasks", "camp", 30, 14, 17, 40, 18, "task", "easy", "he", "fun"),
    ("Group Challenge", "group", 15, 18, 25, 40, 18, "mixed", "mixed", "he", "classic"),
    ("Kids Riddles", "family", 5, 6, 10, 15, 9, "riddle", "easy", "he", "fun"),
    ("English Quiz", "class", 25, 15, 17, 25, 9, "trivia", "hard", "en", "classic"),
    ("Camp Fun", "camp", 20, 10, 14, 40, 18, "mixed", "mixed", "he", "fun"),
    ("Team Tasks", "group", 12, 20, 40, 25, 9, "task", "medium", "en", "elegant"),
    ("Family Fun", "family", 10, 5, 70, 40, 18, "mixed", "mixed", "he", "elegant"),
    ("Class Tasks", "class", 20, 8, 9, 20, 9, "task", "easy", "he", "fun"),
    ("Camp Riddles", "camp", 25, 15, 18, 25, 9, "riddle", "hard", "en", "classic"),
    ("Knowledge Challenge", "group", 15, 25, 60, 40, 18, "trivia", "hard", "en", "elegant"),
    ("Single Card", "family", 4, 10, 50, 5, 1, "trivia", "medium", "he", "classic"),
    ("Big Class Game", "class", 30, 12, 14, 60, 27, "mixed", "mixed", "he", "fun"),
    ("Group Riddles", "group", 10, 18, 30, 20, 9, "riddle", "medium", "en", "classic"),
]

FIELDS = [
    "title",
    "audience",
    "participants",
    "min_age",
    "max_age",
    "duration_minutes",
    "card_count",
    "game_type",
    "difficulty",
    "language",
    "theme"
]


def create_dataset():
    client = Client()

    if client.has_dataset(dataset_name=DATASET_NAME):
        print("Dataset already exists")
        return

    requests = [
        GameRequest(**dict(zip(FIELDS, case)))
        for case in TEST_CASES
    ]

    dataset = client.create_dataset(
        dataset_name=DATASET_NAME,
        description="15 test cases for evaluating PlayCraftAI"
    )

    client.create_examples(
        dataset_id=dataset.id,
        inputs=[
            {"request": request.model_dump()}
            for request in requests
        ]
    )

    print(f"Dataset created with {len(requests)} examples")


if __name__ == "__main__":
    create_dataset()