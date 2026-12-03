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

from models.card_themes import THEMES, card_backgrounds
from models.schemas import Game, GameRequest


FONT_NAME = "GameFont"
PAGE_WIDTH, PAGE_HEIGHT = A4
SHEET_MARGIN = 40
SHEET_WIDTH = PAGE_WIDTH - 2 * SHEET_MARGIN
LINE_SPACING = 1.4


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


def draw_royal_frame(pdf: canvas.Canvas, x: float, y: float,
                     width: float, height: float, theme: dict[str, str]) -> None:
    pdf.saveState()
    pdf.setStrokeColor(colors.HexColor(theme["border"]))
    pdf.setFillColor(colors.HexColor(theme["border"]))
    pdf.setLineWidth(.55)
    pdf.roundRect(x + 4, y + 4, width - 8, height - 8, 7)
    for cx in (x + 10, x + width - 10):
        for cy in (y + 10, y + height - 10):
            diamond = pdf.beginPath()
            diamond.moveTo(cx, cy + 2)
            diamond.lineTo(cx + 2, cy)
            diamond.lineTo(cx, cy - 2)
            diamond.lineTo(cx - 2, cy)
            diamond.close()
            pdf.drawPath(diamond, fill=1, stroke=0)
    cx, cy = x + width / 2, y + height - 14
    sparkle = pdf.beginPath()
    sparkle.moveTo(cx, cy + 4)
    sparkle.curveTo(cx + 1, cy + 1, cx + 1, cy + 1, cx + 4, cy)
    sparkle.curveTo(cx + 1, cy - 1, cx + 1, cy - 1, cx, cy - 4)
    sparkle.curveTo(cx - 1, cy - 1, cx - 1, cy - 1, cx - 4, cy)
    sparkle.curveTo(cx - 1, cy + 1, cx - 1, cy + 1, cx, cy + 4)
    pdf.drawPath(sparkle, fill=1, stroke=0)
    pdf.line(x + 20, y + height - 45, x + width - 20, y + height - 45)
    pdf.restoreState()


def draw_bloom_sprig(pdf: canvas.Canvas, x: float, y: float,
                     angle: int, theme: dict[str, str]) -> None:
    pdf.saveState()
    pdf.translate(x, y)
    pdf.rotate(angle)
    pdf.setStrokeColor(colors.HexColor(theme["text"]))
    pdf.setFillColor(colors.HexColor(theme["accent"]))
    pdf.setLineWidth(.55)
    sprig = pdf.beginPath()
    sprig.moveTo(0, 0)
    sprig.curveTo(5, 7, 13, 10, 25, 11)
    sprig.moveTo(5, 5)
    sprig.curveTo(2, 12, 8, 15, 10, 15)
    sprig.curveTo(11, 11, 9, 8, 5, 5)
    sprig.moveTo(10, 8)
    sprig.curveTo(16, 16, 22, 15, 25, 11)
    sprig.curveTo(20, 10, 16, 9, 10, 8)
    sprig.moveTo(9, 7)
    sprig.curveTo(17, 9, 20, 7, 21, 4)
    sprig.curveTo(16, 2, 12, 4, 9, 7)
    pdf.drawPath(sprig)
    pdf.circle(25, 5, 1.4, stroke=0, fill=1)
    pdf.circle(29, 8, .8, stroke=0, fill=1)
    pdf.restoreState()


def draw_cards(pdf: canvas.Canvas, game: Game, request: GameRequest,
               theme: dict[str, str]) -> None:
    backgrounds = card_backgrounds(request.theme)
    royal = request.theme == "royal"
    bloom = request.theme == "bloom"
    side_padding = 12 if royal or bloom else 10
    margin = 25
    gap = 8

    card_width = (PAGE_WIDTH - 2 * margin - 2 * gap) / 3
    card_height = (PAGE_HEIGHT - 2 * margin - 2 * gap) / 3

    for index, card in enumerate(game.cards):
        position = index % 9
        row, col = divmod(position, 3)

        x = margin + col * (card_width + gap)
        y = PAGE_HEIGHT - margin - (row + 1) * card_height - row * gap

        pdf.setFillColor(colors.HexColor(backgrounds[index % len(backgrounds)]))
        pdf.setStrokeColor(colors.HexColor(theme["border"]))

        pdf.roundRect(
            x, y, card_width, card_height,
            13 if bloom else 10, stroke=1, fill=1
        )
        if royal:
            draw_royal_frame(pdf, x, y, card_width, card_height, theme)
        elif bloom:
            draw_bloom_sprig(pdf, x + 8, y + card_height - 21, 0, theme)
            draw_bloom_sprig(pdf, x + card_width - 8, y + 21, 180, theme)

        label = (
            f"קלף {index + 1}"
            if request.language == "he"
            else f"Card {index + 1}"
        )

        text_width = card_width - 2 * side_padding
        top = draw_text(
            pdf, label, x + side_padding,
            y + card_height - (23 if royal else 17 if bloom else 12),
            text_width,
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
        bottom = y + (24 if bloom else 12)
        for reduction in range(4):
            content_gap = 15 - (4 if royal or bloom else 3) * reduction
            option_gap = 8 - (2 if royal or bloom else 1) * reduction
            blocks = [
                (card.content, 13 - reduction, content_gap),
                *((option, 11 - reduction, option_gap) for option in card.options),
                (points, 10, 2 if bloom else 6),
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
                pdf, lines, x + side_padding, top - gap, text_width,
                request.language, size, theme["text"], centered=True
            )

        lines, size, _ = layout[-1]
        draw_lines(
            pdf, lines, x + side_padding, bottom + len(lines) * size * LINE_SPACING, text_width,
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
                    centered=True, color=theme.get("header_text", "#222222")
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

    sheet_theme = theme
    if request.theme == "royal":
        sheet_theme = {**theme, "text": theme["accent"], "header_text": theme["text"]}
    draw_instructions(pdf, game, request, sheet_theme)
    draw_cards(pdf, game, request, theme)
    draw_answers(pdf, game, request, sheet_theme)
    draw_score_sheet(pdf, request, sheet_theme)

    pdf.save()

    return buffer.getvalue()
