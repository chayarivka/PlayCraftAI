from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from models.schemas import GameRequest, Game
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver

from agent.state import GameState
from agent.nodes import (
    generate_game,
    validate_game,
    prepare_retry,
    human_review,
    route_after_validation,
    route_after_review
)


builder = StateGraph(GameState)

builder.add_node("generate_game", generate_game)
builder.add_node("validate_game", validate_game)
builder.add_node("prepare_retry", prepare_retry)
builder.add_node("human_review", human_review)

builder.add_edge(START, "generate_game")
builder.add_edge("generate_game", "validate_game")

builder.add_conditional_edges(
    "validate_game",
    route_after_validation,
    {
        "human_review": "human_review",
        "retry": "prepare_retry",
        "failed": END
    }
)

builder.add_edge("prepare_retry", "generate_game")

builder.add_conditional_edges(
    "human_review",
    route_after_review,
    {
        "approved": END,
        "revise": "generate_game"
    }
)

serializer = JsonPlusSerializer(
    allowed_msgpack_modules=[
        GameRequest,
        Game
    ]
)

checkpointer = InMemorySaver(serde=serializer)

graph = builder.compile(checkpointer=checkpointer)