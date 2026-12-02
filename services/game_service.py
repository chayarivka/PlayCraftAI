from uuid import uuid4
from langgraph.types import Command

from agent.graph import graph
from agent.state import GameState
from models.schemas import GameRequest


def start_game(request: GameRequest):
    thread_id = str(uuid4())

    config = {
        "configurable": {
            "thread_id": thread_id
        }
    }

    initial_state: GameState = {
        "request": request,
        "game": None,
        "validation_errors": [],
        "retry_count": 0,
        "human_feedback": "",
        "approved": False
    }

    result = graph.invoke(initial_state, config)

    return thread_id, result


def review_game(
    thread_id: str,
    approved: bool,
    feedback: str = ""
):
    config = {
        "configurable": {
            "thread_id": thread_id
        }
    }

    return graph.invoke(
        Command(
            resume={
                "approved": approved,
                "feedback": feedback
            }
        ),
        config
    )