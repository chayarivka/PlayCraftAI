from pathlib import Path

from models.schemas import GameRequest, Game, GameCard
from services.pdf_service import generate_pdf


request = GameRequest(
    title="משחק ידע כללי",
    audience="family",
    participants=6,
    min_age=10,
    max_age=60,
    duration_minutes=20,
    card_count=9,
    game_type="trivia",
    difficulty="easy",
    language="he",
    theme="elegant"
)

questions = [
    ("מהי בירת צרפת?", ["פריז", "לונדון", "רומא"], "פריז"),
    ("כמה ימים יש בשבוע?", ["5", "7", "9"], "7"),
    ("מהו היונק הגדול בעולם?", ["פיל", "לווייתן כחול", "ג'ירפה"], "לווייתן כחול"),
    ("כמה רגליים יש לעכביש?", ["6", "8", "10"], "8"),
    ("איזה צבע מתקבל מערבוב כחול וצהוב?", ["ירוק", "אדום", "סגול"], "ירוק"),
    ("כמה דקות יש בשעה?", ["30", "60", "100"], "60"),
    ("באיזו יבשת נמצאת יפן?", ["אירופה", "אסיה", "אפריקה"], "אסיה"),
    ("מהו הכוכב הקרוב ביותר לכדור הארץ?", ["השמש", "מאדים", "נוגה"], "השמש"),
    ("כמה חודשים יש בשנה?", ["10", "12", "14"], "12")
]

game = Game(
    title=request.title,
    instructions=(
        "כל משתתף שולף קלף בתורו ועונה על השאלה. "
        "כל תשובה נכונה מזכה בחמש נקודות. "
        "המנצח הוא המשתתף שצבר את מספר הנקודות הגבוה ביותר."
    ),
    cards=[
        GameCard(
            card_type="trivia",
            content=question,
            options=options,
            answer=answer,
            points=5
        )
        for question, options, answer in questions
    ]
)

pdf_bytes = generate_pdf(game, request, approved=True)

Path("test_game.pdf").write_bytes(pdf_bytes)

print("PDF created successfully")

try:
    generate_pdf(game, request, approved=False)
except ValueError:
    print("Approval protection passed")
else:
    raise AssertionError("Unapproved game was exported")