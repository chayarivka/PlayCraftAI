import os
from pathlib import Path
import sys
from types import ModuleType
import unittest
from unittest.mock import Mock, call, patch

from streamlit.testing.v1 import AppTest

from models.schemas import Game, GameCard, GameRequest
from services import pdf_service

APP = Path(__file__).with_name("app.py")
DRAFT = Game(
    title="Garden quiz",
    instructions="Take turns drawing cards.",
    cards=[GameCard(card_type="trivia", content="Which plant has thorns?",
                    options=["Rose", "Basil"], answer="Rose", points=2)],
)
REVISION = DRAFT.model_copy(update={"title": "Revised garden quiz"})


def draft_result(game: Game = DRAFT) -> dict:
    return {"game": game, "approved": False, "validation_errors": [],
            "__interrupt__": (object(),)}


class StreamlitWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {"LANGSMITH_TRACING": "false"}))
        self.agent = ModuleType("services.game_service")
        self.agent.start_game = Mock(return_value=("test-thread", draft_result()))
        self.agent.review_game = Mock(return_value=draft_result(REVISION))
        self.enterContext(patch.dict(sys.modules, {self.agent.__name__: self.agent}))
        self.pdf = self.enterContext(patch.object(
            pdf_service, "generate_pdf", return_value=b"%PDF-test"
        ))
        self.app = AppTest.from_file(str(APP)).run()
        self.assertFalse(self.app.exception)

    def click(self, key: str):
        self.app.button(key=key).click().run()
        self.assertFalse(self.app.exception)

    def submit(self, label: str):
        next(button for button in self.app.button if button.label == label).click().run()
        self.assertFalse(self.app.exception)

    def generate(self):
        if self.app.session_state.status == "landing":
            self.click("create_game")
        if self.app.session_state.wizard_step == 0:
            self.click("next")
            self.app.text_input(key="title").input("  Garden quiz  ")
            self.app.number_input(key="card_count").set_value(1)
            self.click("next")
            self.app.radio(key="theme").set_value("bloom")
            self.click("next")
        self.click("generate")

    def approve(self):
        self.agent.review_game.return_value = {"game": DRAFT, "approved": True}
        self.click("approve")
        self.agent.review_game.assert_called_with("test-thread", approved=True, feedback="")

    def markup(self) -> str:
        return "\n".join(node.proto.body for node in self.app.get("html"))

    def assert_language_round_trip(self, english, hebrew):
        for locale, direction, expected in (("he", "rtl", hebrew), ("en", "ltr", english)):
            with self.subTest(locale=locale, screen=english):
                self.app.selectbox(key="ui_language").select(locale).run()
                self.assertFalse(self.app.exception)
                self.assertEqual(self.app.session_state.ui_language, locale)
                self.assertIn(f"direction: {direction}", self.markup())
                self.assertIn(expected, self.markup())

    def test_transparent_header_allows_pointer_events_through(self):
        self.assertRegex(
            self.markup(),
            r'\[data-testid="stHeader"\]\s*\{[^}]*pointer-events:\s*none\s*;',
        )

    def test_language_round_trip_preserves_workflow(self):
        self.assert_language_round_trip("Small moments.", "רגעים קטנים.")
        self.click("create_game")
        for step, (english, hebrew) in enumerate((
            ("Audience", "קהל יעד"), ("Game content", "תוכן המשחק"),
            ("Design", "עיצוב"), ("Summary", "סיכום"),
        )):
            if step == 0:
                self.app.number_input(key="participants").set_value(12).run()
            elif step == 1:
                self.app.text_input(key="title").input(DRAFT.title)
                self.app.number_input(key="card_count").set_value(1).run()
            elif step == 2:
                self.app.radio(key="theme").set_value("bloom").run()
            draft = self.app.session_state.draft.copy()
            self.assert_language_round_trip(
                f'<h1 class="wizard-title">{english}</h1>',
                f'<h1 class="wizard-title">{hebrew}</h1>',
            )
            self.assertEqual(self.app.session_state.wizard_step, step)
            self.assertEqual(self.app.session_state.draft, draft)
            if step < 3:
                self.click("next")
        self.agent.start_game.assert_not_called()

        self.click("generate")
        request = self.app.session_state.request
        self.assert_language_round_trip("Review your game", "סקירת המשחק")
        self.assertEqual(self.app.session_state.game, DRAFT)
        self.assertEqual(self.app.session_state.status, "review")
        self.agent.review_game.assert_not_called()
        self.assert_no_export()

        self.approve()
        self.click("export")
        self.assert_language_round_trip("Ready to play", "מוכנים לשחק")
        self.assertEqual(self.app.session_state.game, DRAFT)
        self.assertEqual(self.app.session_state.request, request)
        self.assertEqual(self.app.session_state.thread_id, "test-thread")
        self.assertTrue(self.app.session_state.approved)
        self.assertEqual(self.app.session_state.pdf_bytes, b"%PDF-test")
        self.assertTrue(self.app.get("download_button"))
        self.agent.start_game.assert_called_once()
        self.agent.review_game.assert_called_once()
        self.pdf.assert_called_once()

    def assert_no_export(self):
        self.assertFalse(any(button.key == "export" for button in self.app.button))
        self.assertFalse(self.app.get("download_button"))
        self.pdf.assert_not_called()

    def test_landing_and_hebrew_navigation(self):
        for text in ("PlayCraft AI", "THE ART OF PLAY.", "Small moments.", "Trivia", "Riddle", "Task", "Mixed"):
            self.assertIn(text, self.markup())
        self.app.selectbox(key="ui_language").select("he").run()
        self.assertFalse(self.app.exception)
        self.assertIn("רגעים קטנים. חוויות בלתי נשכחות.", self.markup())
        self.assertIn("direction: rtl", self.markup())
        self.click("create_game")
        self.assertEqual(self.app.selectbox(key="audience").label, "קהל יעד")
        self.click("next")
        self.assertEqual(self.app.text_input(key="title").label, "שם המשחק")
        self.assertEqual(self.app.selectbox(key="language").value, "he")
        self.agent.start_game.assert_not_called()
        self.assert_no_export()

    def test_all_four_steps_preserve_values_across_edits_and_reruns(self):
        self.click("create_game")
        visited = set()
        for step, name in enumerate(("Audience", "Game content", "Design", "Summary")):
            self.assertEqual(self.app.session_state.wizard_step, step)
            self.assertIn(f'<h1 class="wizard-title">{name}</h1>', self.markup())
            visited.update(widget.key for widget in [
                *self.app.text_input, *self.app.text_area, *self.app.number_input,
                *self.app.selectbox, *self.app.radio,
            ])
            if step == 0:
                self.app.selectbox(key="audience").select("camp")
                self.app.number_input(key="participants").set_value(18)
            elif step == 1:
                self.app.text_input(key="title").input("Garden quiz")
                self.app.text_area(key="additional_info").input("Include local plants.")
                self.app.selectbox(key="language").select("he")
            elif step == 2:
                for theme in ("Elegant", "Royal", "Bloom"):
                    self.assertIn(theme, self.markup())
                self.assertEqual(self.app.radio(key="theme").options, ["Elegant", "Royal", "Bloom"])
                self.app.radio(key="theme").set_value("royal")
            else:
                break
            self.click("next")
        self.assertTrue(set(GameRequest.model_fields).issubset(visited))
        for value in ("Garden quiz", "Camp", "18", "Hebrew", "Royal", "Include local plants."):
            self.assertIn(value, self.markup())
        self.click("edit_content")
        self.assertEqual(self.app.text_input(key="title").value, "Garden quiz")
        self.click("previous")
        self.assertEqual(self.app.selectbox(key="audience").value, "camp")
        self.assertEqual(self.app.number_input(key="participants").value, 18)
        self.click("next")
        self.app.selectbox(key="ui_language").select("he").run()
        self.assertEqual(self.app.text_input(key="title").value, "Garden quiz")
        self.assertEqual(self.app.selectbox(key="language").value, "he")
        self.click("next")
        self.assertEqual(self.app.radio(key="theme").value, "royal")
        self.click("next")
        self.assertIn("Include local plants.", self.markup())
        self.agent.start_game.assert_not_called()

    def test_invalid_steps_never_call_agent(self):
        self.click("create_game")
        self.app.number_input(key="min_age").set_value(14)
        self.click("next")
        self.assertIn("Minimum age", self.app.error[0].value)
        self.assertEqual(self.app.session_state.wizard_step, 0)
        self.app.number_input(key="min_age").set_value(8)
        self.click("next")
        self.app.text_input(key="title").input("   ")
        self.click("next")
        self.assertIn("Enter a game title", self.app.error[0].value)
        self.assertEqual(self.app.session_state.wizard_step, 1)
        self.agent.start_game.assert_not_called()

    def test_preview_and_unrelated_reruns(self):
        self.generate()
        request = self.agent.start_game.call_args.args[0]
        self.assertIsInstance(request, GameRequest)
        self.assertEqual((request.title, request.theme, request.card_count), ("Garden quiz", "bloom", 1))
        self.assertEqual(self.app.session_state.thread_id, "test-thread")
        for text in ("Garden quiz", DRAFT.instructions, "Card 1", "Trivia", "Points 2", "Basil"):
            self.assertIn(text, self.markup())
        self.assertNotIn('class="answer"', self.markup())
        self.app.toggle(key="show_answers").set_value(True).run()
        self.assertIn('class="answer"', self.markup())
        self.app.selectbox(key="ui_language").select("he").run()
        self.assertEqual(self.app.session_state.game, DRAFT)
        self.assertEqual(self.app.session_state.request, request)
        self.assertEqual(self.app.session_state.status, "review")
        self.agent.start_game.assert_called_once()
        self.agent.review_game.assert_not_called()
        self.assert_no_export()

    def test_feedback_revisions_approval_export_and_new_game(self):
        self.generate()
        self.click("changes")
        self.app.text_area(key="feedback_input").input("   ")
        self.submit("Submit feedback")
        self.assertIn("Enter feedback", self.app.error[0].value)
        self.agent.review_game.assert_not_called()
        self.app.text_area(key="feedback_input").input(" Shorten the clues. ")
        self.submit("Submit feedback")
        self.agent.review_game.assert_called_once_with(
            "test-thread", approved=False, feedback="Shorten the clues."
        )
        self.assertEqual(self.app.session_state.human_feedback, "Shorten the clues.")
        self.assertIn(REVISION.title, self.markup())
        self.assert_no_export()
        self.click("changes")
        self.app.text_area(key="feedback_input").input("Use simpler words.")
        self.submit("Submit feedback")
        self.assertEqual(self.agent.review_game.call_args_list[-1],
                         call("test-thread", approved=False, feedback="Use simpler words."))
        self.agent.review_game.return_value = {"game": REVISION, "approved": True}
        self.click("approve")
        self.agent.review_game.assert_called_with("test-thread", approved=True, feedback="")
        self.assertTrue(self.app.session_state.approved)
        self.assertIn("Ready to play", self.markup())
        self.assertIn(REVISION.title, self.markup())
        self.assertFalse(self.app.get("download_button"))
        self.click("export")
        self.pdf.assert_called_once_with(REVISION, self.app.session_state.request, True)
        self.assertTrue(self.app.get("download_button"))
        self.app.run()
        self.assertTrue(self.app.get("download_button"))
        self.pdf.assert_called_once()
        self.agent.start_game.assert_called_once()
        self.assertEqual(self.agent.review_game.call_count, 3)
        self.click("new_game")
        self.assertFalse(self.app.session_state.approved)
        self.assertEqual(self.app.session_state.wizard_step, 0)
        self.assertEqual(self.app.selectbox(key="audience").value, "family")
        for name in ("thread_id", "game", "request", "pdf_bytes"):
            self.assertIsNone(self.app.session_state[name])
        self.assertFalse(self.app.get("download_button"))
        self.agent.start_game.return_value = ("next-thread", draft_result())
        self.generate()
        self.assertEqual(self.app.session_state.thread_id, "next-thread")
        self.assertEqual(self.agent.start_game.call_count, 2)
        self.assertFalse(self.app.get("download_button"))

    def test_approval_requires_confirmation(self):
        self.generate()
        self.click("approve")
        self.assertEqual(self.app.session_state.status, "review")
        self.assertFalse(self.app.session_state.approved)
        self.assert_no_export()

    def test_exhausted_retries_hide_invalid_revision(self):
        self.generate()
        self.agent.review_game.return_value = {
            "game": REVISION, "approved": False, "validation_errors": ["Incorrect card type"],
        }
        self.click("changes")
        self.app.text_area(key="feedback_input").input("Make it easier.")
        self.submit("Submit feedback")
        self.assertEqual(self.app.session_state.validation_errors, ["Incorrect card type"])
        self.assertIn("failed validation", self.app.error[0].value)
        self.assertNotIn(REVISION.title, self.markup())
        self.assert_no_export()

    def test_safe_agent_errors_and_recovery(self):
        for exception, text in (
            (ValueError("OPENAI_API_KEY is missing"), "Set OPENAI_API_KEY"),
            (RuntimeError("sensitive upstream detail"), "game service could not finish"),
        ):
            with self.subTest(exception=type(exception)):
                self.agent.start_game.side_effect = exception
                self.generate()
                self.assertIn(text, self.app.error[0].value)
                self.assertNotIn("sensitive upstream detail", self.app.error[0].value)
                self.assert_no_export()
        self.agent.start_game.side_effect = None
        self.generate()
        self.assertIn(DRAFT.title, self.markup())

    def test_pdf_failure_messages_allow_retry(self):
        self.generate()
        self.approve()
        for exception, text in (
            (FileNotFoundError("/private/font/path"), "suitable Hebrew and English font"),
            (ValueError("Card 1 is too long for the PDF layout. sensitive"), "Card 1 is too long"),
            (RuntimeError("sensitive"), "PDF creation failed"),
        ):
            with self.subTest(exception=type(exception)):
                self.pdf.side_effect = exception
                self.click("export")
                self.assertIn(text, self.app.error[0].value)
                self.assertNotIn("sensitive", self.app.error[0].value)
                self.assertNotIn("/private", self.app.error[0].value)
                self.assertFalse(self.app.get("download_button"))
                self.assertIsNone(self.app.session_state.pdf_bytes)
        self.pdf.side_effect = None
        self.click("export")
        self.assertTrue(self.app.get("download_button"))


if __name__ == "__main__":
    unittest.main()
