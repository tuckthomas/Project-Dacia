#!/usr/bin/env python3
"""Build the two static Project Dacia PDFs from their public report JSON."""

import argparse
from functools import partial
from hashlib import sha256
from io import BytesIO
import json
from os import environ
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit
from xml.sax.saxutils import escape, quoteattr

from reportlab.graphics.shapes import Drawing, Rect
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate, Frame, KeepTogether, PageBreak, PageTemplate, Paragraph, Spacer, Table, TableStyle,
)


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "apps/web/public/reports"
DEFAULT_FONT_DIR = Path("/usr/share/fonts/truetype/noto")
REPORT_IDS = ("wallachia", "transylvania")
PAGE_WIDTH, PAGE_HEIGHT = letter
MARGIN = 54
BODY_BOTTOM = 61
BODY_TOP = PAGE_HEIGHT - 88
BODY_WIDTH = PAGE_WIDTH - 2 * MARGIN

INK = colors.HexColor("#172D28")
TEAL = colors.HexColor("#21594D")
RUST = colors.HexColor("#9E5538")
COPPER = colors.HexColor("#DEA582")
MUTED = colors.HexColor("#4C6059")
RULE = colors.HexColor("#CFD8D1")
PAPER = colors.HexColor("#FBFAF7")
ROW = colors.HexColor("#EEF2ED")
WHITE = colors.HexColor("#FFFFFF")
COVER = colors.HexColor("#112B25")
COVER_BORDER = colors.HexColor("#45675B")
COVER_MUTED = colors.HexColor("#C4D7CD")
COVER_TEXT = colors.HexColor("#F5F1E6")

SANS = "DaciaSans"
BOLD = "DaciaSansBold"
SERIF = "DaciaSerif"


def register_fonts(directory):
    for name, file in [
        (SANS, "NotoSans-Regular.ttf"),
        (BOLD, "NotoSans-Bold.ttf"),
        (SERIF, "NotoSerifDisplay-Regular.ttf"),
    ]:
        path = directory / file
        if not path.is_file():
            raise ValueError(f"Missing {path}. Install fonts-noto-core or provide --font-dir.")
        pdfmetrics.registerFont(TTFont(name, str(path)))


def text_style(name, font, size, leading, color=INK, **options):
    return ParagraphStyle(
        name, fontName=font, fontSize=size, leading=leading, textColor=color, **options,
    )


STYLES = {
    "cover-title": text_style("Cover title", SERIF, 48, 54, COVER_TEXT),
    "cover-subtitle": text_style("Cover subtitle", SANS, 15, 22, COVER_MUTED),
    "cover-field": text_style("Cover metadata", SANS, 11, 15, COVER_TEXT),
    "heading": text_style("Page heading", SERIF, 31, 38, keepWithNext=True, spaceAfter=12),
    "section": text_style("Section heading", SERIF, 23, 29, keepWithNext=True, spaceAfter=10),
    "subheading": text_style("Subheading", BOLD, 13, 19, TEAL, keepWithNext=True, spaceAfter=7),
    "body": text_style("Body", SANS, 10.5, 16, spaceAfter=10, allowWidows=False, allowOrphans=False),
    "note": text_style("Note", SANS, 9, 13, MUTED, spaceAfter=8),
    "cell": text_style("Table text", SANS, 9.5, 14),
    "number": text_style("Numeric table text", BOLD, 9.5, 14, alignment=TA_RIGHT),
    "column": text_style("Table heading", BOLD, 8.5, 13, WHITE),
    "column-number": text_style("Numeric table heading", BOLD, 8.5, 13, WHITE, alignment=TA_RIGHT),
    "source": text_style("Source title", BOLD, 10, 15, TEAL, keepWithNext=True),
    "source-url": text_style("Source URL", SANS, 9, 13, MUTED, spaceAfter=12),
}


def paragraph(text, role="body"):
    return Paragraph(escape(text).replace("\n", "<br/>"), STYLES[role])


class Heading(Paragraph):
    def __init__(self, text, destination, role="section"):
        super().__init__(escape(text), STYLES[role])
        self.title = text
        self.destination = destination


class ReportDocument(BaseDocTemplate):
    def afterFlowable(self, flowable):
        if isinstance(flowable, Heading):
            self.canv.bookmarkPage(flowable.destination)
            self.canv.addOutlineEntry(flowable.title, flowable.destination)


def paragraph_on_canvas(canvas, text, role, x, top, width):
    block = paragraph(text, role)
    _, height = block.wrap(width, PAGE_HEIGHT)
    block.drawOn(canvas, x, top - height)
    return top - height


def rule(canvas, y, color=RULE, thickness=0.6):
    canvas.setStrokeColor(color)
    canvas.setLineWidth(thickness)
    canvas.line(MARGIN, y, PAGE_WIDTH - MARGIN, y)


def cover_metadata(canvas, label, value, x, top, width):
    canvas.setFont(BOLD, 8)
    canvas.setFillColor(COPPER)
    canvas.drawString(x, top, label.upper())
    lower = paragraph_on_canvas(canvas, value, "cover-field", x, top - 6, width)
    return lower - 18


def draw_cover(canvas, report):
    canvas.setFillColor(COVER)
    canvas.rect(0, 0, PAGE_WIDTH, PAGE_HEIGHT, stroke=0, fill=1)
    canvas.setFillColor(COPPER)
    canvas.rect(MARGIN, PAGE_HEIGHT - 57, 44, 2.5, stroke=0, fill=1)
    canvas.setFont(SERIF, 23)
    canvas.setFillColor(COVER_TEXT)
    canvas.drawString(MARGIN, PAGE_HEIGHT - 98, "Project Dacia")
    rule(canvas, PAGE_HEIGHT - 126, COVER_BORDER)

    canvas.setFillColor(COPPER)
    canvas.setFont(BOLD, 10)
    canvas.drawString(MARGIN, PAGE_HEIGHT - 181, "SYNTHETIC RESEARCH REPORT")
    bottom = paragraph_on_canvas(
        canvas, report["title"], "cover-title", MARGIN, PAGE_HEIGHT - 201, BODY_WIDTH,
    )
    bottom = paragraph_on_canvas(
        canvas, report["subtitle"], "cover-subtitle", MARGIN, bottom - 19, BODY_WIDTH - 25,
    )

    metadata_top = min(309, bottom - 61)
    rule(canvas, metadata_top + 22, COVER_BORDER)
    column_width = (BODY_WIDTH - 26) / 2
    right = MARGIN + column_width + 26
    left_bottom = cover_metadata(canvas, "Study region", report["region"], MARGIN, metadata_top, column_width)
    right_bottom = cover_metadata(canvas, "Study period", report["period"], right, metadata_top, column_width)
    metadata_top = min(left_bottom, right_bottom)
    left_bottom = cover_metadata(canvas, "Report ID", report["report_id"], MARGIN, metadata_top, column_width)
    right_bottom = cover_metadata(canvas, "Revision", report["revision"], right, metadata_top, column_width)
    bottom = cover_metadata(canvas, "Scope", report["scope"], MARGIN, min(left_bottom, right_bottom), BODY_WIDTH)
    if bottom < 47:
        raise ValueError(f"Cover content for {report['id']} exceeds the available space")


def draw_page(canvas, doc, report, total_pages):
    if doc.page == 1:
        draw_cover(canvas, report)
        text_color = COVER_MUTED
        line_color = COVER_BORDER
    else:
        canvas.setFillColor(PAPER)
        canvas.rect(0, 0, PAGE_WIDTH, PAGE_HEIGHT, stroke=0, fill=1)
        canvas.setFont(SERIF, 15)
        canvas.setFillColor(INK)
        canvas.drawString(MARGIN, PAGE_HEIGHT - 43, "Project Dacia")
        canvas.setFont(BOLD, 8)
        canvas.setFillColor(MUTED)
        canvas.drawRightString(PAGE_WIDTH - MARGIN, PAGE_HEIGHT - 41, report["region"])
        rule(canvas, PAGE_HEIGHT - 56)
        text_color = MUTED
        line_color = RULE

    rule(canvas, 47, line_color)
    canvas.setFont(SANS, 8)
    canvas.setFillColor(text_color)
    canvas.drawString(MARGIN, 31, f"{report['report_id']}   ·   Revision {report['revision']}")
    canvas.setFont(BOLD, 8)
    canvas.drawRightString(PAGE_WIDTH - MARGIN, 31, f"Page {doc.page} of {total_pages}")


def data_table(columns, rows, widths=None, number_columns=()):
    heading = [paragraph(name, "column-number" if index in number_columns else "column")
               for index, name in enumerate(columns)]
    cells = [[paragraph(text, "number" if index in number_columns else "cell")
              for index, text in enumerate(row)] for row in rows]
    if widths is None:
        widths = [BODY_WIDTH / len(columns)] * len(columns)

    table = Table([heading, *cells], colWidths=widths, repeatRows=1, hAlign="LEFT", spaceAfter=12)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), TEAL),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, ROW]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LINEBELOW", (0, -1), (-1, -1), 0.6, RULE),
    ]))
    return table


def evidence_band(evidence):
    drawing = Drawing(BODY_WIDTH, 12)
    if evidence["scorable"]:
        left = 0
        for key, color in (("both", TEAL), ("one", COPPER), ("neither", RULE)):
            width = BODY_WIDTH * evidence[key] / evidence["scorable"]
            if width:
                drawing.add(Rect(left, 0, width, 9, fillColor=color, strokeColor=None))
            left += width
    return drawing


def summary_story(report):
    evidence, model = report["evidence"], report["model"]
    scorable = evidence["scorable"]
    accepted, correct = model["accepted"], model["correct"]
    correct_of_accepted = f"{correct:,} / {accepted:,}"
    if accepted:
        correct_of_accepted += f" ({correct / accepted:.1%})"
    correct_per_hundred = f"{100 * correct / scorable:.2f}" if scorable else "Undefined"
    return [
        Heading("Summary and evidence", "summary", role="heading"),
        paragraph(report["summary"]),
        paragraph("Cohort", "subheading"),
        paragraph(report["cohort"]),
        paragraph("Inherited evidence at scorable loci", "subheading"),
        evidence_band(evidence),
        data_table(["Copy state", "Loci"], [
            ["Both letters known", f"{evidence['both']:,}"],
            ["One letter known", f"{evidence['one']:,}"],
            ["Neither letter known", f"{evidence['neither']:,}"],
            ["Scorable loci", f"{scorable:,}"],
        ], widths=[BODY_WIDTH - 95, 95], number_columns=(1,)),
        paragraph("Model output", "subheading"),
        data_table(["Measure", "Value"], [
            ["Inference engine", model["engine"]],
            ["Per-genotype model threshold", f"{model['threshold']:.0%}"],
            ["Accepted calls / scorable sites", f"{accepted:,} / {scorable:,}"],
            ["Correct calls / accepted calls", correct_of_accepted],
            ["Correct calls per 100 scorable sites", correct_per_hundred],
        ], widths=[BODY_WIDTH - 155, 155], number_columns=(1,)),
        paragraph("Correct calls agree with the withheld simulated truth.", "note"),
    ]


def sections_story(report):
    story = []
    for section in report["sections"]:
        content = [Heading(section["title"], f"section-{section['id']}")]
        content.extend(paragraph(text) for text in section["paragraphs"])
        if "table" in section:
            table = section["table"]
            content.append(data_table(table["columns"], table["rows"]))
        story.append(KeepTogether([*content, Spacer(1, 8)]))
    return story


def source_story(report, source_sha256):
    pedigree = report["pedigree"]
    target = next(person for person in pedigree["persons"] if person["id"] == report["target_id"])
    story = [
        Heading("Provenance and sources", "provenance", role="heading"),
        paragraph("Family footprint", "subheading"),
        paragraph(f"{len(pedigree['persons']):,} profiles and "
                  f"{len(pedigree['relationships']):,} relationship entries in the example pedigree."),
        data_table(["Study record", "Value"], [
            ["Report ID", report["report_id"]],
            ["Revision", report["revision"]],
            ["Target", f"{target['label']} ({target['id']})"],
            ["Report schema", str(report["schema_version"])],
            ["Pedigree schema", pedigree["schema"]],
        ], widths=[119, BODY_WIDTH - 119]),
        paragraph("Source JSON SHA-256", "subheading"),
        paragraph(source_sha256, "note"),
    ]
    if report["sources"]:
        story.append(paragraph("References", "subheading"))
    for source in report["sources"]:
        story.append(paragraph(source["label"], "source"))
        url = source["url"]
        if urlsplit(url).scheme in {"http", "https"}:
            href = quoteattr(url)
            story.append(Paragraph(f"<link href={href}>{escape(url)}</link>", STYLES["source-url"]))
        else:
            story.append(paragraph(url, "source-url"))
    return story


def build(report, source_sha256, total_pages):
    buffer = BytesIO()
    document = ReportDocument(
        buffer, pagesize=letter, title=report["title"], author="Project Dacia",
        subject=f"{report['report_id']} · source JSON SHA-256 {source_sha256}",
        creator="Project Dacia example reports", showBoundary=False,
        invariant=1, pageCompression=1, lang="en",
    )
    frame = Frame(
        MARGIN, BODY_BOTTOM, BODY_WIDTH, BODY_TOP - BODY_BOTTOM,
        leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0,
    )
    document.addPageTemplates(PageTemplate(
        frames=[frame], onPage=partial(draw_page, report=report, total_pages=total_pages),
    ))
    story = [Spacer(1, 1), PageBreak(), *summary_story(report), PageBreak()]
    if report["sections"]:
        story.extend([*sections_story(report), PageBreak()])
    story.extend(source_story(report, source_sha256))
    document.build(story)
    return buffer.getvalue(), document.page


def render(report_id):
    raw = (REPORTS / f"{report_id}.json").read_bytes()
    report = json.loads(raw)
    if report["id"] != report_id or report["schema_version"] != 1 or report["pedigree"]["synthetic"] is not True:
        raise ValueError(f"{report_id} must use the synthetic report schema v1")
    evidence = report["evidence"]
    states = [evidence[key] for key in ("both", "one", "neither")]
    if any(type(count) is not int or count < 0 for count in states) or sum(states) != evidence["scorable"]:
        raise ValueError(f"Evidence counts in {report_id} must partition the scorable loci")
    model = report["model"]
    if not 0 <= model["correct"] <= model["accepted"] <= evidence["scorable"]:
        raise ValueError(f"Invalid model counts in {report_id}")
    source_sha256 = sha256(raw).hexdigest()
    _, total = build(report, source_sha256, total_pages=0)
    rendered, pages = build(report, source_sha256, total_pages=total)
    if pages != total:
        raise ValueError(f"Pagination changed while rendering {report_id}")
    return rendered, pages


def write_pdf(path, data):
    with NamedTemporaryFile(dir=path.parent, prefix=f".{path.name}.", delete=False) as output:
        temporary = Path(output.name)
        try:
            output.write(data)
            output.close()
            temporary.chmod(0o644)
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--font-dir", type=Path, default=DEFAULT_FONT_DIR)
    parser.add_argument("--check", action="store_true", help="Verify that the public PDFs match fresh renders")
    args = parser.parse_args()
    # ReportLab otherwise lets this variable override the invariant metadata timestamp.
    environ.pop("SOURCE_DATE_EPOCH", None)
    register_fonts(args.font_dir)

    documents = [(REPORTS / f"{report_id}.pdf", *render(report_id)) for report_id in REPORT_IDS]
    for path, data, pages in documents:
        if args.check:
            if not path.is_file() or path.read_bytes() != data:
                raise SystemExit(f"Stale or missing PDF: {path.relative_to(ROOT)}")
        else:
            write_pdf(path, data)
        print(f"{path.relative_to(ROOT)} ({pages} pages, {len(data):,} bytes)")


if __name__ == "__main__":
    main()
