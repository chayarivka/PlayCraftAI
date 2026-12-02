from io import BytesIO
from pathlib import Path
from bidi.algorithm import get_display
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph
from models.schemas import Game, GameRequest


FONT_NAME = "GameFont"
PAGE_WIDTH, PAGE_HEIGHT = A4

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


def register_font():
    local_font = (
        Path(__file__).resolve().parent.parent
        / "assets" / "fonts" / "GameFont.ttf"
    )

    font_path = (
        local_font if local_font.exists()
        else Path("C:/Windows/Fonts/arial.ttf")
    )

    if not font_path.exists():
        raise FileNotFoundError("Game font not found")

    if FONT_NAME not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(
            TTFont(FONT_NAME, str(font_path))
        )


def format_text(text, language):
    return get_display(text) if language == "he" else text

def draw_text(pdf, text, x, y, width,
              language, size=12, color="#222222",
              centered=False):

    pdf.setFont(FONT_NAME, size)
    pdf.setFillColor(colors.HexColor(color))

    leading = size * 1.4
    lines = []

    for paragraph in text.split("\n"):
        current_line = ""

        for word in paragraph.split():
            candidate = (
                f"{current_line} {word}"
                if current_line else word
            )

            if (
                current_line
                and pdfmetrics.stringWidth(
                    candidate, FONT_NAME, size
                ) > width
            ):
                lines.append(current_line)
                current_line = word
            else:
                current_line = candidate

        lines.append(current_line)

    for line in lines:
        displayed_line = format_text(line, language)
        y -= leading

        if centered:
            pdf.drawCentredString(
                x + width / 2, y, displayed_line
            )
        elif language == "he":
            pdf.drawRightString(
                x + width, y, displayed_line
            )
        else:
            pdf.drawString(x, y, displayed_line)

    return y

def draw_heading(pdf, text, language, theme):
    return draw_text(
        pdf, text, 40, PAGE_HEIGHT - 40,
        PAGE_WIDTH - 80, language,
        size=24, color=theme["text"],
        centered=True
    )


def draw_instructions(pdf, game, request, theme):
    y = draw_heading(
        pdf, game.title, request.language, theme
    )

    heading = (
        "הוראות המשחק"
        if request.language == "he"
        else "Game Instructions"
    )

    y = draw_text(
        pdf, heading, 40, y - 30,
        PAGE_WIDTH - 80, request.language,
        size=18, centered=True
    )

    draw_text(
        pdf, game.instructions, 40, y - 25,
        PAGE_WIDTH - 80, request.language,
        size=14
    )

    pdf.showPage()


def draw_cards(pdf, game, request, theme):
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

        top = draw_text(
            pdf, card.content, x + 10,
            top - 15, card_width - 20,
            request.language,
            size=13,
            centered=True
        )

        for option in card.options:
            top = draw_text(
                pdf, option, x + 10,
                top - 8, card_width - 20,
                request.language,
                size=11,
                centered=True
            )

        points = (
            f"{card.points} נקודות"
            if request.language == "he"
            else f"{card.points} points"
        )

        draw_text(
            pdf, points, x + 10, y + 30,
            card_width - 20,
            request.language,
            size=10,
            centered=True
        )

        if position == 8 or index == len(game.cards) - 1:
            pdf.showPage()


def draw_answers(pdf, game, request, theme):
    heading = (
        "דף תשובות"
        if request.language == "he"
        else "Answer Sheet"
    )

    y = draw_heading(
        pdf, heading, request.language, theme
    ) - 25

    for index, card in enumerate(game.cards, start=1):
        if not card.answer:
            continue

        if y < 60:
            pdf.showPage()
            y = draw_heading(
                pdf, heading, request.language, theme
            ) - 25

        y = draw_text(
            pdf, f"{index}. {card.answer}",
            40, y, PAGE_WIDTH - 80,
            request.language
        ) - 12

    pdf.showPage()


def draw_score_sheet(pdf, request, theme):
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
        if index == 0 or y < 65:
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

    if not approved:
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