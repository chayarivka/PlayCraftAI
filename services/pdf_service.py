from collections.abc import Callable, Iterator
from io import BytesIO
from os import environ
from pathlib import Path

from bidi.algorithm import get_display
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont, TTFError
from reportlab.pdfgen import canvas

from models.schemas import Game, GameRequest


FONT_NAME = "GameFont"
PAGE_WIDTH, PAGE_HEIGHT = A4
SHEET_MARGIN = 40
SHEET_WIDTH = PAGE_WIDTH - 2 * SHEET_MARGIN
LINE_SPACING = 1.4

THEMES = {
    "elegant": {
        "background": "#F8E8E3",
        "border": "#B88B7B",
        "text": "#594039"
    },
    "fun": {
        "background": "#E3F2FD",
        "border": "#42A5F5",
        "text": "#174A75"
    },
    "classic": {
        "background": "#FFFFFF",
        "border": "#555555",
        "text": "#222222"
    }
}


def font_paths() -> Iterator[Path]:
    yield Path(__file__).resolve().parent.parent / "assets/fonts/GameFont.ttf"

    windows_fonts = Path(environ.get("WINDIR", "C:/Windows")) / "Fonts"
    linux_fonts = Path("/usr/share/fonts")
    yield linux_fonts / "truetype/dejavu/DejaVuSans.ttf"
    yield linux_fonts / "truetype/liberation/LiberationSans-Regular.ttf"
    yield windows_fonts / "arial.ttf"

    directories = [
        linux_fonts, Path("/usr/local/share/fonts"),
        Path.home() / ".local/share/fonts", Path.home() / ".fonts",
        windows_fonts,
    ]
    if "LOCALAPPDATA" in environ:
        directories.append(Path(environ["LOCALAPPDATA"]) / "Microsoft/Windows/Fonts")
    for directory in directories:
        yield from sorted(path for path in directory.rglob("*")
                          if path.suffix.lower() in {".ttf", ".otf"})


def register_font() -> None:
    if FONT_NAME in pdfmetrics.getRegisteredFontNames():
        return

    required_chars = set(range(32, 127)) | set(range(0x05D0, 0x05EB))
    for path in font_paths():
        if not path.is_file():
            continue
        try:
            font = TTFont(FONT_NAME, str(path))
        except (OSError, TTFError):
            continue
        if all(font.face.charToGlyph.get(code) for code in required_chars):
            pdfmetrics.registerFont(font)
            return

    raise FileNotFoundError(
        "No usable PDF font with Hebrew and English coverage was found. "
        "Install DejaVu Sans or provide a suitable assets/fonts/GameFont.ttf."
    )


def format_text(text: str, language: str) -> str:
    return get_display(text, base_dir="R") if language == "he" else text


def wrap_text(text: str, width: float, language: str, size: int) -> list[str]:
    def fits(value: str) -> bool:
        return pdfmetrics.stringWidth(format_text(value, language), FONT_NAME, size) <= width

    lines = []
    for paragraph in text.split("\n"):
        line = ""
        for word in paragraph.split():
            candidate = f"{line} {word}" if line else word
            if fits(candidate):
                line = candidate
                continue
            if line:
                lines.append(line)
            line = ""
            if fits(word):
                line = word
                continue
            for char in word:
                if line and not fits(line + char):
                    lines.append(line)
                    line = ""
                line += char
        lines.append(line)
    return lines


def draw_lines(pdf: canvas.Canvas, lines: list[str], x: float, y: float,
               width: float, language: str, size: int, color: str,
               centered: bool = False,
               next_page: Callable[[], float] | None = None) -> float:
    leading = size * LINE_SPACING
    for line in lines:
        if next_page is not None and y - leading < SHEET_MARGIN:
            y = next_page()
        pdf.setFont(FONT_NAME, size)
        pdf.setFillColor(colors.HexColor(color))
        y -= leading
        displayed_line = format_text(line, language)
        if centered:
            pdf.drawCentredString(x + width / 2, y, displayed_line)
        elif language == "he":
            pdf.drawRightString(x + width, y, displayed_line)
        else:
            pdf.drawString(x, y, displayed_line)
    return y


def draw_text(pdf: canvas.Canvas, text: str, x: float, y: float,
              width: float, language: str, size: int = 12,
              color: str = "#222222", centered: bool = False,
              next_page: Callable[[], float] | None = None) -> float:
    lines = wrap_text(text, width, language, size)
    return draw_lines(pdf, lines, x, y, width, language, size,
                      color, centered, next_page)


def draw_heading(pdf: canvas.Canvas, text: str, language: str,
                 theme: dict[str, str]) -> float:
    return draw_text(
        pdf, text, SHEET_MARGIN, PAGE_HEIGHT - SHEET_MARGIN,
        SHEET_WIDTH, language,
        size=24, color=theme["text"], centered=True
    )


def draw_instructions(pdf: canvas.Canvas, game: Game, request: GameRequest,
                      theme: dict[str, str]) -> None:
    language = request.language
    heading = "הוראות המשחק" if language == "he" else "Game Instructions"

    def next_page() -> float:
        pdf.showPage()
        return draw_heading(pdf, heading, language, theme) - 25

    y = draw_text(
        pdf, game.title, SHEET_MARGIN, PAGE_HEIGHT - SHEET_MARGIN,
        SHEET_WIDTH, language, size=24, color=theme["text"],
        centered=True, next_page=next_page
    )
    if y - 30 - 18 * LINE_SPACING - 25 - 14 * LINE_SPACING < SHEET_MARGIN:
        y = next_page()
    else:
        y = draw_text(
            pdf, heading, SHEET_MARGIN, y - 30,
            SHEET_WIDTH, language, size=18, centered=True
        ) - 25

    draw_text(
        pdf, game.instructions, SHEET_MARGIN, y, SHEET_WIDTH,
        language, size=14, next_page=next_page
    )
    pdf.showPage()


def draw_cards(pdf: canvas.Canvas, game: Game, request: GameRequest,
               theme: dict[str, str]) -> None:
    margin = 25
    gap = 8

    card_width = (PAGE_WIDTH - 2 * margin - 2 * gap) / 3
    card_height = (PAGE_HEIGHT - 2 * margin - 2 * gap) / 3

    for index, card in enumerate(game.cards):
        position = index % 9
        row, col = divmod(position, 3)

        x = margin + col * (card_width + gap)
        y = PAGE_HEIGHT - margin - (row + 1) * card_height - row * gap

        pdf.setFillColor(colors.HexColor(theme["background"]))
        pdf.setStrokeColor(colors.HexColor(theme["border"]))

        pdf.roundRect(
            x, y, card_width, card_height,
            10, stroke=1, fill=1
        )

        label = (
            f"קלף {index + 1}"
            if request.language == "he"
            else f"Card {index + 1}"
        )

        top = draw_text(
            pdf, label, x + 10,
            y + card_height - 12,
            card_width - 20,
            request.language,
            size=12,
            color=theme["text"],
            centered=True
        )

        points = (
            f"{card.points} נקודות"
            if request.language == "he"
            else f"{card.points} points"
        )
        text_width = card_width - 20
        bottom = y + 12
        for reduction in range(4):
            blocks = [
                (card.content, 13 - reduction, 15 - 3 * reduction),
                *((option, 11 - reduction, 8 - reduction) for option in card.options),
                (points, 10, 6),
            ]
            layout = [
                (wrap_text(value, text_width, request.language, size), size, gap)
                for value, size, gap in blocks
            ]
            heights = [len(lines) * size * LINE_SPACING + gap for lines, size, gap in layout]
            if sum(heights) <= top - bottom:
                break
        else:
            raise ValueError(
                f"Card {index + 1} is too long for the PDF layout. "
                "Shorten the question or its options before exporting."
            )

        for lines, size, gap in layout[:-1]:
            top = draw_lines(
                pdf, lines, x + 10, top - gap, text_width,
                request.language, size, theme["text"], centered=True
            )

        lines, size, _ = layout[-1]
        draw_lines(
            pdf, lines, x + 10, bottom + len(lines) * size * LINE_SPACING, text_width,
            request.language, size, theme["text"], centered=True
        )

        if position == 8 or index == len(game.cards) - 1:
            pdf.showPage()


def draw_answers(pdf: canvas.Canvas, game: Game, request: GameRequest,
                 theme: dict[str, str]) -> None:
    language = request.language
    rtl = language == "he"
    heading = "דף תשובות" if rtl else "Answer Sheet"
    size = 12
    number_width = max(
        pdfmetrics.stringWidth(f"{index}.", FONT_NAME, size)
        for index in range(1, len(game.cards) + 1)
    )
    gutter = number_width + 10
    number_x = PAGE_WIDTH - SHEET_MARGIN if rtl else SHEET_MARGIN
    draw_number = pdf.drawRightString if rtl else pdf.drawString
    answer_x = SHEET_MARGIN if rtl else SHEET_MARGIN + gutter

    def page_heading() -> float:
        return draw_heading(pdf, heading, language, theme) - 25

    def next_page() -> float:
        pdf.showPage()
        return page_heading()

    y = page_heading()
    for index, card in enumerate(game.cards, start=1):
        if not card.answer:
            continue
        if y - size * LINE_SPACING < SHEET_MARGIN:
            y = next_page()

        pdf.setFont(FONT_NAME, size)
        pdf.setFillColor(colors.HexColor(theme["text"]))
        draw_number(number_x, y - size * LINE_SPACING, f"{index}.")
        y = draw_text(
            pdf, card.answer, answer_x, y, SHEET_WIDTH - gutter,
            language, size=size, next_page=next_page
        ) - 12

    pdf.showPage()


def draw_score_sheet(pdf: canvas.Canvas, request: GameRequest,
                     theme: dict[str, str]) -> None:
    heading = (
        "טבלת ניקוד"
        if request.language == "he"
        else "Score Sheet"
    )

    y = draw_heading(
        pdf, heading, request.language, theme
    ) - 30

    headers = (
        ["מספר", "שם המשתתף", "ניקוד"]
        if request.language == "he"
        else ["Number", "Participant", "Score"]
    )

    widths = [60, 300, 140]
    row_height = 28
    x_start = (PAGE_WIDTH - sum(widths)) / 2

    for index in range(request.participants):
        if index == 0 or y - row_height < SHEET_MARGIN:
            if index != 0:
                pdf.showPage()
                y = draw_heading(
                    pdf, heading, request.language, theme
                ) - 30

            x = x_start

            for header, width in zip(headers, widths):
                pdf.setFillColor(
                    colors.HexColor(theme["background"])
                )
                pdf.rect(
                    x, y - row_height, width,
                    row_height, stroke=1, fill=1
                )

                draw_text(
                    pdf, header, x + 3, y - 5,
                    width - 6, request.language,
                    centered=True
                )

                x += width

            y -= row_height

        x = x_start

        for column, width in enumerate(widths):
            pdf.rect(
                x, y - row_height,
                width, row_height
            )

            if column == 0:
                draw_text(
                    pdf, str(index + 1),
                    x + 3, y - 5, width - 6,
                    request.language,
                    centered=True
                )

            x += width

        y -= row_height

    pdf.showPage()


def generate_pdf(game: Game, request: GameRequest,
                 approved: bool) -> bytes:

    if approved is not True:
        raise ValueError("Game must be approved first")

    register_font()

    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)

    theme = THEMES[request.theme]

    pdf.setTitle(game.title)

    draw_instructions(pdf, game, request, theme)
    draw_cards(pdf, game, request, theme)
    draw_answers(pdf, game, request, theme)
    draw_score_sheet(pdf, request, theme)

    pdf.save()

    return buffer.getvalue()
