from math import ceil
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfgen.canvas import Canvas

from models.schemas import GameRequest, Game, GameCard
from services import pdf_service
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

class RecordingCanvas(Canvas):
    """Record text bounds and card frames while producing a real PDF."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.pages = []
        self.text = []
        self.cards = []

    def record_text(self, x, y, value, alignment):
        width = self.stringWidth(value)
        left = x - width * alignment
        text = SimpleNamespace(value=value, left=left, right=left + width,
                               y=y, size=self._fontsize)
        self.text.append(text)

    def drawString(self, x, y, text, **kwargs):
        self.record_text(x, y, text, 0)
        super().drawString(x, y, text, **kwargs)

    def drawRightString(self, x, y, text, **kwargs):
        self.record_text(x, y, text, 1)
        super().drawRightString(x, y, text, **kwargs)

    def drawCentredString(self, x, y, text, **kwargs):
        self.record_text(x, y, text, 0.5)
        super().drawCentredString(x, y, text, **kwargs)

    def roundRect(self, x, y, width, height, radius, **kwargs):
        if kwargs.get("fill"):
            self.cards.append((x, y, width, height, self._fillColorObj))
        super().roundRect(x, y, width, height, radius, **kwargs)

    def showPage(self):
        self.pages.append(SimpleNamespace(text=self.text, cards=self.cards))
        self.text = []
        self.cards = []
        super().showPage()


class PdfTests(unittest.TestCase):
    def render_pages(self, test_game, test_request):
        canvases = []

        def create_canvas(*args, **kwargs):
            canvases.append(RecordingCanvas(*args, **kwargs))
            return canvases[-1]

        with patch.object(pdf_service.canvas, "Canvas", side_effect=create_canvas) as factory:
            data = generate_pdf(test_game, test_request, approved=True)
        self.assertTrue(data.startswith(b"%PDF-"))
        self.assertEqual(factory.call_args.kwargs["pagesize"], A4)
        pages = canvases[0].pages
        for page in pages:
            for line in page.text:
                self.assertGreaterEqual(line.left, 0)
                self.assertLessEqual(line.right, A4[0])
                self.assertGreaterEqual(line.y - line.size, 0)
                self.assertLessEqual(line.y + line.size, A4[1])
        return pages

    def test_languages_themes_and_grid(self):
        english_card = GameCard(
            card_type="trivia", content="What is the capital of France?",
            options=["Paris", "London"], answer="Paris", points=5,
        )
        for language in ("he", "en"):
            cards = game.cards if language == "he" else [english_card]
            localized_game = game if language == "he" else Game(
                title="Trivia", instructions="Pick a card and answer the question.",
                cards=cards,
            )
            for theme, backgrounds in (
                ("elegant", ("#F8E8E3",)), ("fun", ("#E3F2FD",)), ("classic", ("#FFFFFF",)),
                ("royal", ("#142B29",)), ("bloom", ("#FBF7EE", "#F5E8E2", "#B9C5AB")),
            ):
                for count in (1, 9, 10, 27):
                    with self.subTest(language=language, theme=theme, count=count):
                        pages = self.render_pages(
                            localized_game.model_copy(update={
                                "cards": [cards[i % len(cards)] for i in range(count)]
                            }),
                            GameRequest.model_validate({
                                **request.model_dump(), "language": language, "theme": theme,
                                "card_count": count,
                            }),
                        )
                        grid_pages = ceil(count / 9)
                        answer_pages = 2 if count == 27 else 1
                        self.assertEqual(len(pages), grid_pages + answer_pages + 2)
                        self.assertEqual(
                            [len(page.cards) for page in pages],
                            [0] + [min(9, count - i * 9) for i in range(grid_pages)]
                            + [0] * (answer_pages + 1),
                        )
                        for page_index, page in enumerate(pages[1:1 + grid_pages]):
                            self.assertEqual(len({x for x, *_ in page.cards}), min(3, len(page.cards)))
                            self.assertEqual(len({y for _, y, *_ in page.cards}), ceil(len(page.cards) / 3))
                            for position, (x, y, width, height, fill) in enumerate(page.cards):
                                index = page_index * 9 + position
                                self.assertEqual(fill, HexColor(backgrounds[index % len(backgrounds)]))
                                lines = [line for line in page.text
                                         if x < line.left < x + width and y < line.y < y + height]
                                self.assertGreaterEqual(len(lines), 3)
                                for line in lines:
                                    self.assertLess(line.right, x + width)
                                    self.assertGreater(line.y - line.size, y)
                                    self.assertLess(line.y + line.size, y + height)

    def test_long_card_preserves_question_and_options(self):
        question = " ".join(["Detailed question"] * 9)
        option = "UnbrokenAnswer" * 9
        card = GameCard(
            card_type="trivia", content=question, options=[option, "Alternative"],
            answer=option, points=5,
        )
        for theme in ("elegant", "royal", "bloom"):
            with self.subTest(theme=theme):
                pages = self.render_pages(
                    game.model_copy(update={"cards": [card]}),
                    request.model_copy(update={"language": "en", "card_count": 1, "theme": theme}),
                )
                page = pages[1]
                x, y, width, height, _ = page.cards[0]
                for line in page.text:
                    self.assertGreater(line.left, x)
                    self.assertLess(line.right, x + width)
                    self.assertGreater(line.y - line.size, y)
                    self.assertLess(line.y + line.size, y + height)
                body = page.text[1:-1]
                self.assertLess(body[0].size, 13)
                self.assertEqual(
                    "".join(line.value.replace(" ", "") for line in body),
                    (question + option + "Alternative").replace(" ", ""),
                )
                self.assertTrue(all(upper.y - lower.y >= lower.size
                                    for upper, lower in zip(page.text, page.text[1:])))

    def test_new_themes_fit_long_hebrew_card_with_four_choices(self):
        card = GameCard(
            card_type="trivia",
            content=(
                "צמח בגינה הקהילתית גדל לאט למרות שהוא מקבל מספיק אור ויש לו "
                "מרחב לגדול. איזה שינוי יעזור לשורשים להתפתח בלי להשאיר את "
                "האדמה רטובה מדי לאורך זמן? (10)"
            ),
            options=[
                "להשקות היטב כשהשכבה העליונה של האדמה יבשה.",
                "להשקות שוב בכל שעה, גם כשהאדמה עדיין רטובה.",
                "לכסות את העציץ כדי שלא יגיע אוויר לשורשים.",
                "להעביר את הצמח לארון חשוך למשך כל השבוע.",
            ],
            points=5,
        )
        for theme in ("royal", "bloom"):
            with self.subTest(theme=theme):
                pages = self.render_pages(
                    game.model_copy(update={"cards": [card]}),
                    request.model_copy(update={"theme": theme, "card_count": 1}),
                )
                page = pages[1]
                x, y, width, height, _ = page.cards[0]
                heading, *body, points = page.text
                self.assertGreaterEqual(len(body), 13)
                for line in body:
                    self.assertGreaterEqual(line.left, x + 12)
                    self.assertLessEqual(line.right, x + width - 12)
                    self.assertGreater(line.y, points.y)
                if theme == "royal":
                    separator = y + height - 45
                    self.assertGreater(heading.y, separator)
                    self.assertLess(body[0].y + body[0].size, separator)
                else:
                    self.assertLess(heading.y + heading.size, y + height - 21)
                    self.assertGreater(points.y, y + 21)

    def test_answer_numbering_and_multiline_direction(self):
        for language, answer, expected in (
            ("he", "שלום Python\nעולם", ["Python םולש", "םלוע"]),
            ("en", "Hello Python\nWorld", ["Hello Python", "World"]),
        ):
            with self.subTest(language=language):
                cards = [
                    game.cards[0].model_copy(update={"answer": None})
                ] * 9 + [game.cards[0].model_copy(update={"answer": answer})]
                pages = self.render_pages(
                    game.model_copy(update={"cards": cards}),
                    request.model_copy(update={"language": language, "card_count": 10}),
                )
                number, first, second = pages[-2].text[1:]
                self.assertEqual(number.value, "10.")
                self.assertEqual([first.value, second.value], expected)
                self.assertEqual(number.y, first.y)
                self.assertGreater(first.y, second.y)
                if language == "he":
                    self.assertGreater(number.left, first.right)
                    self.assertEqual(first.right, second.right)
                else:
                    self.assertLess(number.right, first.left)
                    self.assertEqual(first.left, second.left)

    def test_long_sections_continue_across_pages(self):
        instructions = [f"Instruction line {i}" for i in range(100)]
        answers = [f"Answer line {i}" for i in range(100)]
        pages = self.render_pages(
            game.model_copy(update={
                "instructions": "\n".join(instructions),
                "cards": [game.cards[0].model_copy(update={"answer": "\n".join(answers)})],
            }),
            request.model_copy(update={"language": "en", "participants": 80, "card_count": 1}),
        )
        card_page = next(i for i, page in enumerate(pages) if page.cards)
        score_page = next(i for i, page in enumerate(pages) if page.text[0].value == "Score Sheet")
        answer_pages = pages[card_page + 1:score_page]
        score_pages = pages[score_page:]
        for section, heading, expected, prefix in (
            (pages[:card_page], "Game Instructions", instructions, "Instruction line "),
            (answer_pages, "Answer Sheet", answers, "Answer line "),
            (score_pages, "Score Sheet", [str(i) for i in range(1, 81)], ""),
        ):
            self.assertGreater(len(section), 1)
            for page in section:
                self.assertIn(heading, [line.value for line in page.text])
            self.assertEqual(
                [line.value for page in section for line in page.text
                 if (line.value.startswith(prefix) if prefix else line.value.isdecimal())],
                expected,
            )
        self.assertEqual(sum(line.value == "1." for page in answer_pages for line in page.text), 1)
        self.assertTrue(all(page.text[1].value == "Number" for page in score_pages))

    def test_oversize_card_reports_which_card_failed(self):
        card = game.cards[0].model_copy(update={"options": ["Too long " * 600]})
        with self.assertRaisesRegex(ValueError, "Card 2 is too long"):
            generate_pdf(game.model_copy(update={"cards": [game.cards[0], card]}),
                         request, approved=True)

    def test_reject_export_before_approval(self):
        with patch.object(pdf_service, "register_font") as register_font:
            with self.assertRaisesRegex(ValueError, "must be approved"):
                generate_pdf(game, request, approved=False)
            register_font.assert_not_called()

    def test_installed_font_and_missing_font_error(self):
        original_paths = pdf_service.font_paths
        with patch.object(pdfmetrics, "getRegisteredFontNames", return_value=[]):
            with patch.object(pdf_service, "font_paths", side_effect=lambda: iter(())):
                with self.assertRaisesRegex(FileNotFoundError, "Hebrew and English"):
                    pdf_service.register_font()

            def installed_paths():
                candidates = original_paths()
                next(candidates)  # Skip the optional repository-local font.
                return candidates

            with patch.object(pdf_service, "font_paths", side_effect=installed_paths):
                pdf_service.register_font()
        self.assertIn(pdf_service.FONT_NAME, pdfmetrics.getRegisteredFontNames())


if __name__ == "__main__":
    suite = unittest.main(exit=False)
    if not suite.result.wasSuccessful():
        raise SystemExit(1)
    Path("test_game.pdf").write_bytes(generate_pdf(game, request, approved=True))
