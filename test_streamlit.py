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
        self.app.text_input(key="title").input("  Garden quiz  ")
        self.app.number_input(key="card_count").set_value(1)
        self.app.selectbox(key="theme").select("fun")
        self.submit("Generate game")

    def approve(self):
        self.agent.review_game.return_value = {"game": DRAFT, "approved": True}
        self.click("approve")
        self.agent.review_game.assert_called_with("test-thread", approved=True, feedback="")

    def markup(self) -> str:
        return "\n".join(node.proto.body for node in self.app.get("html"))

    def assert_no_export(self):
        self.assertFalse(any(button.key == "export" for button in self.app.button))
        self.assertFalse(self.app.get("download_button"))
        self.pdf.assert_not_called()

    def test_startup_and_hebrew_form(self):
        self.assertEqual(self.app.title[0].value, "PlayCraftAI")
        all_inputs = [*self.app.text_input, *self.app.text_area, *self.app.number_input, *self.app.selectbox]
        self.assertTrue(set(GameRequest.model_fields).issubset({widget.key for widget in all_inputs}))
        for theme in ("Elegant", "Fun", "Classic"):
            self.assertIn(theme, self.markup())
        self.app.selectbox(key="ui_language").select("he").run()
        self.assertFalse(self.app.exception)
        self.assertEqual(self.app.text_input(key="title").label, "שם המשחק")
        self.assertIn("direction: rtl", self.markup())
        self.agent.start_game.assert_not_called()
        self.assert_no_export()

    def test_invalid_form_never_calls_agent(self):
        self.app.text_input(key="title").input("   ")
        self.submit("Generate game")
        self.assertIn("Enter a game title", self.app.error[0].value)
        self.app.text_input(key="title").input("Garden quiz")
        self.app.number_input(key="min_age").set_value(14)
        self.submit("Generate game")
        self.assertIn("Minimum age", self.app.error[0].value)
        self.agent.start_game.assert_not_called()

    def test_preview_and_unrelated_reruns(self):
        self.generate()
        request = self.agent.start_game.call_args.args[0]
        self.assertIsInstance(request, GameRequest)
        self.assertEqual((request.title, request.theme, request.card_count), ("Garden quiz", "fun", 1))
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
