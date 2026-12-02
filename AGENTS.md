# PlayCraftAI development instructions

## Project purpose

PlayCraftAI is an AI-powered personalized game generator for families, classes, camps, and groups. The application is designed to support trivia, riddles, tasks, and mixed games in Hebrew and English. It accepts a target age range, difficulty, custom card count, and game duration. It offers three design themes (elegant, fun, and classic), a Streamlit user interface, and printable PDF export.

The models, agent, and PDF service already exist. The Streamlit interface and final README are pending.

## Mandatory academic requirements

- Use LangGraph with conditional routing and a bounded validation retry loop.
- Use LangGraph's `interrupt` for human review. Accept user feedback, revise rejected games, and require final user approval.
- Use LangSmith for automated evaluation. Preserve all 15 cases in `evaluation/dataset.py` and the corresponding LangSmith dataset.
- Preserve baseline and improved prompts, experiment runs, and evidence. The current runner uses the `PlayCraftAI-Improved-V2` prefix. Baseline and earlier improved runs are part of the project history.
- Document evaluation results and insights in the final README. Include trace screenshots from `docs/traces/` for generation, feedback and revision, and final approval. Use the existing experiment evidence when reporting comparisons and avoid guessing at metrics.

## Technology stack

Use Python 3.12, LangGraph, LangChain, OpenAI GPT-4o-mini, Pydantic, LangSmith, Streamlit, ReportLab, and python-bidi. Streamlit is a planned dependency and has no entry in the current `requirements.txt`. No database is required. Preserve existing dependency versions unless a change is necessary and explicitly justified.

## Existing architecture

Keep the existing paths and layer responsibilities.

| Path | Responsibility |
| --- | --- |
| `models/schemas.py` | Pydantic request, card, and game models |
| `agent/state.py` | Agent state |
| `agent/prompts.py` | Baseline and improved prompts |
| `agent/nodes.py` | Generation, validation, retry preparation, review, and routing decisions |
| `agent/graph.py` | Graph assembly, edges, and checkpointing |
| `services/game_service.py` | Game workflow entry points and review on the same graph thread |
| `services/pdf_service.py` | PDF rendering and export approval guard |
| `evaluation/` | Dataset, evaluators, and LangSmith experiment runner |
| `docs/` | Trace and experiment evidence |
| `config.py` | Model and environment configuration and retry limit |
| `requirements.txt` | Pinned Python dependencies |

Keep UI concerns separate from models, state, prompts, graph nodes and routing, application services, PDF generation, and evaluation. The future Streamlit UI should call the existing service functions.

## Existing agent behavior

1. Generate a structured Pydantic `Game` with `llm.with_structured_output(Game)`. Generation currently trims excess cards to the requested count.
2. Validate the game. Preserve the rules for missing games, exact card count, duplicate card content after trimming and case folding, matching card type for non-mixed games, nonblank trivia and riddle answers, and trivia with at least two distinct options and an answer present in those options.
3. On validation failure, retry with the previous game and validation errors. Preserve `MAX_RETRIES = 3` and the failed terminal route when the retries are exhausted. A failed result remains unapproved.
4. Pause a valid draft at the human review `interrupt`. Resume the same thread with the approval decision and any feedback. Preserve `InMemorySaver` checkpointing and its Pydantic serializer configuration.
5. If rejected, regenerate using the previous game, original request, and feedback, then validate and pause for review again. Preserve the retry counter reset after each review decision.
6. Finish successfully only after explicit approval. Use the approved graph result to authorize export.

Preserve the current agent. Replacing or redesigning it requires explicit approval.

## PDF requirements

- Use A4 pages with up to nine cards per page in a 3×3 grid. Continue onto additional card pages as needed.
- Include separate game instructions, answer, and score sections, each starting on its own page.
- Render Hebrew right-to-left with correct answer numbering and English left-to-right. Support elegant, fun, and classic themes.
- Prevent text overflow and overlap in cards and other sections. The current renderer wraps at word boundaries but does not guarantee that long words or tall content fit.
- Export only after final user approval. Keep the service guard and apply the approval requirement to the future download control.
- Support fonts on Windows and Linux. The service checks `assets/fonts/GameFont.ttf` first and has a Windows system Arial fallback. On Linux, the current implementation needs a suitable local font at that path. Use a font with Hebrew and English coverage and never distribute proprietary fonts.

## Development rules

- Inspect the relevant implementation before editing. Work incrementally and keep changes focused and minimal.
- Reuse existing functions and services. Strictly avoid duplicate logic. Use meaningful names and type hints, and keep responsibilities separate.
- Preserve working components. Avoid unnecessary abstractions, rewrites, unrelated features, and additional tasks that the user has not requested.
- Preserve evaluation history. Obtain approval before changing the architecture.
- Report blockers and conflicts between requirements and implementation. Keep the implementation intact until the relevant work is explicitly requested.

## Security

- Read credentials from environment variables. Never hardcode keys or expose secrets in source, documentation, logs, or output.
- Never commit `.env`. Keep `.env.example` free of real credentials.
- Prefer offline and mocked tests. Avoid unnecessary paid API calls.

## Testing

Preserve and use these existing scripts. Run the relevant checks after each change and report actual outcomes. Distinguish offline, mocked, and live API checks. Mark tests that were skipped or unrun accordingly.

| Script | Coverage and execution |
| --- | --- |
| `test_retry.py` | Mocks model generation and asserts validation retry, the review interrupt, and final approval. It imports the OpenAI client configuration, so for this mocked test only, use `OPENAI_API_KEY=offline-test-placeholder LANGSMITH_TRACING=false python test_retry.py`. |
| `test_pdf.py` | Offline sample generation for one nine-card Hebrew game with the elegant theme. Also verifies refusal to export an unapproved game. Run from a temporary working directory with the script's absolute path to keep the generated `test_game.pdf` out of the checkout. |
| `test_agent.py` | Live OpenAI generation, rejection with feedback, revision, and final approval. Run only when live calls are authorized and credentials are configured. Inspect the reported outcomes because the script can print a workflow failure and still exit successfully. |

Use the project's Python 3.12 virtual environment. For PDF changes, cover Hebrew and English, all three themes, games spanning multiple card pages, content near layout limits, and the approval gate as relevant. LangSmith experiments can invoke OpenAI and should be run only when live evaluation is authorized.

## Remaining development tasks

- Fix Hebrew answer numbering in the PDF and improve layout robustness.
- Verify Hebrew and English PDF generation, all three themes, and games with multiple card pages.
- Build the Streamlit interface and integrate the existing agent. Support feedback, revision, and final approval, and enable PDF download only after approval.
- Complete the README, document the existing LangSmith experiments and insights, and include the trace screenshots.
- Perform final integration tests.

## Task workflow

Before each implementation task, inspect the relevant existing code. After the task, report the files changed, changes implemented, tests executed, actual test results, and remaining issues. Wait for explicit instructions before starting the next development task. Commit or push only when explicitly requested.
