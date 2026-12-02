#!/usr/bin/env python3
"""Build both PDF editions of each synthetic case from its public report JSON."""

import argparse
from dataclasses import dataclass
from functools import partial
from hashlib import sha256
from io import BytesIO
import json
from os import environ
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit
from xml.sax.saxutils import escape, quoteattr

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate, Flowable, Frame, KeepTogether, PageBreak, PageTemplate, Paragraph, Spacer, Table, TableStyle,
)


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "apps/web/public/reports"
DEFAULT_FONT_DIR = Path("/usr/share/fonts/truetype/noto")
REPORT_IDS = ("wallachia", "transylvania", "olt")
LEGACY_ALIASES = {"wallachia", "transylvania"}
PAGE_WIDTH, PAGE_HEIGHT = letter
MARGIN = 54
BODY_BOTTOM = 61
BODY_TOP = PAGE_HEIGHT - 88
BODY_WIDTH = PAGE_WIDTH - 2 * MARGIN

INK = colors.HexColor("#172D28")
TEAL = colors.HexColor("#21594D")
COPPER = colors.HexColor("#DEA582")
MUTED = colors.HexColor("#4C6059")
RULE = colors.HexColor("#CFD8D1")
PAPER = colors.HexColor("#FBFAF7")
ROW = colors.HexColor("#EEF2ED")
WHITE = colors.HexColor("#FFFFFF")
COVER_MUTED = colors.HexColor("#C4D7CD")
COVER_TEXT = colors.HexColor("#F5F1E6")
BLUE = colors.HexColor("#28465D")
BLUE_LIGHT = colors.HexColor("#AAC5D2")
PALE_BLUE = colors.HexColor("#EEF2F5")
LEAF = colors.HexColor("#ECD2A5")
COPY_STATES = (
    ("both", "Both letters known", TEAL),
    ("one", "One letter known", LEAF),
    ("neither", "Neither letter known", RULE),
)

SANS = "DaciaSans"
BOLD = "DaciaSansBold"
SERIF = "DaciaSerif"


@dataclass(frozen=True)
class Edition:
    key: str
    label: str
    cover: colors.Color
    accent: colors.Color
    line: colors.Color
    paper: colors.Color


GUIDE = Edition("guide", "Family guide", colors.HexColor("#112B25"), COPPER, colors.HexColor("#52736A"), PAPER)
TECHNICAL = Edition("technical", "Technical report", colors.HexColor("#172737"), BLUE_LIGHT,
                    colors.HexColor("#527184"), colors.HexColor("#FCFDFE"))
EDITIONS = (GUIDE, TECHNICAL)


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
    "technical-section": text_style("Technical section", SERIF, 22, 27, keepWithNext=True, spaceAfter=8),
    "subheading": text_style("Subheading", BOLD, 13, 19, TEAL, keepWithNext=True, spaceAfter=7),
    "lead": text_style("Edition lead", SANS, 12, 18, TEAL, spaceAfter=13),
    "body": text_style("Body", SANS, 10.5, 16, spaceAfter=10, allowWidows=False, allowOrphans=False),
    "technical-body": text_style("Technical body", SANS, 10.5, 15, spaceAfter=8,
                                 allowWidows=False, allowOrphans=False),
    "note": text_style("Note", SANS, 9, 13, MUTED, spaceAfter=8),
    "cell": text_style("Table text", SANS, 9.5, 14),
    "number": text_style("Numeric table text", BOLD, 9.5, 14, alignment=TA_RIGHT),
    "column": text_style("Table heading", BOLD, 8.5, 13, WHITE),
    "column-number": text_style("Numeric table heading", BOLD, 8.5, 13, WHITE, alignment=TA_RIGHT),
    "source": text_style("Source title", BOLD, 10, 15, TEAL, keepWithNext=True),
    "source-url": text_style("Source URL", SANS, 9, 13, MUTED, spaceAfter=8),
    "guide-source": text_style("Guide source", SANS, 10, 15, TEAL, spaceAfter=7),
    "plot-label": text_style("Figure row label", SANS, 9, 12),
    "tree-focus": text_style("Tree focus label", SERIF, 13, 16, INK),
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


def cover_metadata(canvas, label, value, x, top, width, edition):
    canvas.setFont(BOLD, 8)
    canvas.setFillColor(edition.accent)
    canvas.drawString(x, top, label.upper())
    lower = paragraph_on_canvas(canvas, value, "cover-field", x, top - 6, width)
    return lower - 18


def draw_cover(canvas, report, edition):
    canvas.setFillColor(edition.cover)
    canvas.rect(0, 0, PAGE_WIDTH, PAGE_HEIGHT, stroke=0, fill=1)
    canvas.setFillColor(edition.accent)
    canvas.rect(MARGIN, PAGE_HEIGHT - 57, 44, 2.5, stroke=0, fill=1)
    canvas.setFont(SERIF, 23)
    canvas.setFillColor(COVER_TEXT)
    canvas.drawString(MARGIN, PAGE_HEIGHT - 98, "Project Dacia")
    rule(canvas, PAGE_HEIGHT - 126, edition.line)

    canvas.setFillColor(edition.accent)
    canvas.setFont(BOLD, 13)
    canvas.drawString(MARGIN, PAGE_HEIGHT - 181, edition.label)
    canvas.setFont(BOLD, 8)
    canvas.drawRightString(PAGE_WIDTH - MARGIN, PAGE_HEIGHT - 180, "SYNTHETIC CASE STUDY")
    bottom = paragraph_on_canvas(
        canvas, report["title"], "cover-title", MARGIN, PAGE_HEIGHT - 201, BODY_WIDTH,
    )
    bottom = paragraph_on_canvas(
        canvas, report["subtitle"], "cover-subtitle", MARGIN, bottom - 19, BODY_WIDTH - 25,
    )

    metadata_top = min(309, bottom - 61)
    rule(canvas, metadata_top + 22, edition.line)
    column_width = (BODY_WIDTH - 26) / 2
    right = MARGIN + column_width + 26
    left_bottom = cover_metadata(canvas, "Study region", report["region"], MARGIN, metadata_top, column_width, edition)
    right_bottom = cover_metadata(canvas, "Study period", report["period"], right, metadata_top, column_width, edition)
    metadata_top = min(left_bottom, right_bottom)
    left_bottom = cover_metadata(canvas, "Report ID", report["report_id"], MARGIN, metadata_top, column_width, edition)
    right_bottom = cover_metadata(canvas, "Revision", report["revision"], right, metadata_top, column_width, edition)
    bottom = cover_metadata(canvas, "Scope", report["scope"], MARGIN, min(left_bottom, right_bottom), BODY_WIDTH, edition)
    if bottom < 47:
        raise ValueError(f"Cover content for {report['id']} exceeds the available space")


def draw_page(canvas, doc, report, edition, total_pages):
    if doc.page == 1:
        draw_cover(canvas, report, edition)
        text_color = COVER_MUTED
        line_color = edition.line
    else:
        canvas.setFillColor(edition.paper)
        canvas.rect(0, 0, PAGE_WIDTH, PAGE_HEIGHT, stroke=0, fill=1)
        canvas.setFont(SERIF, 15)
        canvas.setFillColor(INK)
        canvas.drawString(MARGIN, PAGE_HEIGHT - 43, "Project Dacia")
        canvas.setFont(BOLD, 8)
        canvas.setFillColor(MUTED)
        canvas.drawRightString(PAGE_WIDTH - MARGIN, PAGE_HEIGHT - 41,
                               f"{report['region']}  /  {edition.label}")
        rule(canvas, PAGE_HEIGHT - 56)
        text_color = MUTED
        line_color = RULE

    rule(canvas, 47, line_color)
    canvas.setFont(SANS, 8)
    canvas.setFillColor(text_color)
    canvas.drawString(MARGIN, 31, f"{report['report_id']}   ·   Revision {report['revision']}")
    canvas.setFont(BOLD, 8)
    canvas.drawRightString(PAGE_WIDTH - MARGIN, 31, f"Page {doc.page} of {total_pages}")


def data_table(columns, rows, widths=None, number_columns=(), header_color=TEAL):
    heading = [paragraph(name, "column-number" if index in number_columns else "column")
               for index, name in enumerate(columns)]
    cells = [[paragraph(text, "number" if index in number_columns else "cell")
              for index, text in enumerate(row)] for row in rows]
    if widths is None:
        widths = [BODY_WIDTH / len(columns)] * len(columns)

    table = Table([heading, *cells], colWidths=widths, repeatRows=1, hAlign="LEFT", spaceAfter=12)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), header_color),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, ROW]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LINEBELOW", (0, -1), (-1, -1), 0.6, RULE),
    ]))
    return table


class CopyGraphic(Flowable):
    """A complete 100% partition, with the exact count behind each segment."""

    def __init__(self, evidence):
        super().__init__()
        self.evidence = evidence
        self.width = BODY_WIDTH
        self.height = 115

    def draw(self):
        canvas = self.canv
        scorable = self.evidence["scorable"]
        card_width = (self.width - 24) / 3
        left = 0
        for index, (key, label, color) in enumerate(COPY_STATES):
            count = self.evidence[key]
            canvas.setFillColor(color)
            if scorable:
                width = self.width * count / scorable
                canvas.rect(left, 90, width, 12, stroke=0, fill=1)
                left += width

            x = index * (card_width + 12)
            canvas.setFillColor(ROW)
            canvas.rect(x, 9, card_width, 67, stroke=0, fill=1)
            canvas.setFillColor(color)
            canvas.rect(x + 11, 56, 7, 7, stroke=0, fill=1)
            canvas.setFillColor(INK)
            canvas.setFont(BOLD, 8.5)
            canvas.drawString(x + 23, 56, label)
            canvas.setFont(SERIF, 24)
            canvas.drawString(x + 11, 23, f"{count:,}")
            if scorable:
                canvas.setFillColor(MUTED)
                canvas.setFont(SANS, 9)
                canvas.drawRightString(x + card_width - 11, 26, f"{count / scorable:.1%}")


class ComparisonGraphic(Flowable):
    """Normalize the source counts by the scorable denominator for each row."""

    def __init__(self, comparisons, edition):
        super().__init__()
        self.comparisons = comparisons
        self.edition = edition
        self.width = BODY_WIDTH
        self.labels = [paragraph(row["label"], "plot-label") for row in comparisons]
        self.rows = [max(label.wrap(140, PAGE_HEIGHT)[1] + 7, 31) for label in self.labels]
        scale_metric = "accepted" if edition == TECHNICAL else "correct"
        highest = max(100 * row[scale_metric] / row["scorable"] for row in comparisons)
        self.maximum = next(limit for limit in (20, 40, 60, 80, 100) if limit >= highest)
        self.legend_height = 23 if edition == TECHNICAL else 0
        self.height = sum(self.rows) + 34 + self.legend_height

    def bar_width(self, plot_width, count, scorable):
        return 100 * plot_width * count / (scorable * self.maximum)

    def draw(self):
        canvas = self.canv
        left, right = 154, 384
        plot_width = right - left
        canvas.setStrokeColor(RULE)
        canvas.setLineWidth(0.55)
        canvas.setFont(SANS, 8)
        canvas.setFillColor(MUTED)
        top = self.height - 5 - self.legend_height
        for tick in range(0, self.maximum + 1, self.maximum // 4):
            x = left + tick * plot_width / self.maximum
            canvas.line(x, 22, x, top)
            canvas.drawCentredString(x, 10, str(tick))

        if self.edition == TECHNICAL:
            for x, color, name in [(left, BLUE_LIGHT, "Accepted"), (left + 74, BLUE, "Correct")]:
                canvas.setFillColor(color)
                canvas.rect(x, self.height - 13, 10, 5, stroke=0, fill=1)
                canvas.setFillColor(MUTED)
                canvas.drawString(x + 15, self.height - 14, name)

        for label, height, row in zip(self.labels, self.rows, self.comparisons):
            y = top - height / 2
            label.drawOn(canvas, 0, y - label.height / 2)
            scorable = row["scorable"]
            correct = row["correct"]
            correct_width = self.bar_width(plot_width, correct, scorable)

            if self.edition == TECHNICAL:
                canvas.setFillColor(BLUE_LIGHT)
                canvas.rect(left, y - 5, self.bar_width(plot_width, row["accepted"], scorable), 10, stroke=0, fill=1)
                canvas.setFillColor(BLUE)
                canvas.rect(left, y - 2, correct_width, 4, stroke=0, fill=1)
            else:
                canvas.setFillColor(TEAL)
                canvas.rect(left, y - 4, correct_width, 8, stroke=0, fill=1)
            canvas.setFillColor(INK)
            canvas.setFont(BOLD, 11)
            canvas.drawRightString(self.width, y + 1, f"{100 * correct / scorable:.1f} per 100")
            canvas.setFillColor(MUTED)
            canvas.setFont(SANS, 8)
            canvas.drawRightString(self.width, y - 11, f"{correct:,} / {scorable:,}")
            top -= height


class FocusGraphic(Flowable):
    """Summarize the focus person's immediate links in the published pedigree."""

    def __init__(self, target, pedigree):
        super().__init__()
        self.target = target
        relationships = pedigree["relationships"]
        self.parents = len({edge["parent_id"] for edge in relationships if edge["child_id"] == target["id"]})
        self.children = len({edge["child_id"] for edge in relationships if edge["parent_id"] == target["id"]})
        self.width = BODY_WIDTH
        self.height = 77

    def draw(self):
        canvas = self.canv
        canvas.setStrokeColor(RULE)
        canvas.setLineWidth(1)
        canvas.line(0, 43, self.width, 43)
        for x, width, label, value in [
            (0, 122, "PARENTS IN TREE", str(self.parents)),
            (146, self.width - 292, "FOCUS PERSON", self.target["label"]),
            (self.width - 122, 122, "CHILDREN IN TREE", str(self.children)),
        ]:
            canvas.setFillColor(ROW)
            canvas.rect(x, 10, width, 66, stroke=0, fill=1)
            canvas.setFillColor(MUTED)
            canvas.setFont(BOLD, 8)
            canvas.drawString(x + 11, 57, label)
            paragraph_on_canvas(canvas, value, "tree-focus", x + 11, 48, width - 22)


def rate(count, denominator):
    return f"{count / denominator:.1%}" if denominator else "Undefined"


def model_table(evidence, model, edition):
    scorable = evidence["scorable"]
    accepted, correct = model["accepted"], model["correct"]
    accepted_of_scorable = f"{accepted:,} / {scorable:,} ({rate(accepted, scorable)})"
    correct_of_accepted = f"{correct:,} / {accepted:,} ({rate(correct, accepted)})"
    correct_per_hundred = f"{100 * correct / scorable:.2f}" if scorable else "Undefined"
    return data_table(["Measure", "Value"], [
        ["Inference engine", model["engine"]],
        ["Per-genotype model threshold", f"{model['threshold']:.0%}"],
        ["Accepted calls / scorable sites", accepted_of_scorable],
        ["Correct calls / accepted calls", correct_of_accepted],
        ["Correct calls per 100 scorable sites", correct_per_hundred],
    ], widths=[BODY_WIDTH - 155, 155], number_columns=(1,),
        header_color=BLUE if edition == TECHNICAL else TEAL)


def summary_story(report, edition):
    evidence, model = report["evidence"], report["model"]
    scorable = evidence["scorable"]
    story = [
        Heading("What the family tells us" if edition == GUIDE else "Evidence and model results", "summary", role="heading"),
        paragraph(report["editions"][edition.key]["intro"], "lead"),
    ]
    if edition == GUIDE:
        accepted, correct = model["accepted"], model["correct"]
        return [*story,
            paragraph("Which relatives took part", "subheading"),
            paragraph(report["cohort"]),
            paragraph(f"Letters the family could establish at {scorable:,} spots", "subheading"),
            CopyGraphic(evidence),
            paragraph("When the software gave both letters", "subheading"),
            paragraph(f"The software gave both letters only when it rated the pair at least "
                      f"{model['threshold']:.0%} likely. It gave a pair at {accepted:,} of the {scorable:,} spots "
                      f"we could check. Of those pairs, {correct:,} matched the simulated answer we had set aside."),
        ]

    rows = [[label, f"{evidence[key]:,}", rate(evidence[key], scorable)] for key, label, _ in COPY_STATES]
    rows.append(["Scorable loci", f"{scorable:,}", rate(scorable, scorable)])
    return [*story,
        paragraph(report["summary"]),
        paragraph("Study cohort", "subheading"),
        paragraph(report["cohort"]),
        paragraph(f"Direct evidence across {scorable:,} scorable sites", "subheading"),
        data_table(["Copy state", "Loci", "Share"], rows, widths=[BODY_WIDTH - 164, 82, 82],
                   number_columns=(1, 2), header_color=BLUE),
        paragraph("Model output", "subheading"),
        model_table(evidence, model, edition),
        paragraph("Correct calls agree with the withheld simulated truth.", "note"),
    ]


def comparison_story(report, edition):
    comparisons = report["comparisons"]
    if not comparisons:
        return []
    title = "Compare the scenarios" if edition == GUIDE else "Scenario comparison"
    metric = "Both letters right per 100 spots" if edition == GUIDE else "Correct complete calls per 100 scored observations"
    caption = (
        "The numbers at right show how many pairs matched the hidden answer, out of the spots we could check."
        if edition == GUIDE else "The fraction at right gives correct calls divided by the sites scored in that scenario."
    )
    story = [
        Heading(title, "comparisons", role="heading"),
        paragraph(report["comparison_note"], "body"),
        paragraph(metric, "subheading"),
        paragraph(caption, "note"),
        ComparisonGraphic(comparisons, edition),
    ]
    if edition == TECHNICAL:
        rows = [[row["label"], f"{row['scorable']:,}", f"{row['accepted']:,}", f"{row['correct']:,}",
                 f"{100 * row['correct'] / row['scorable']:.2f}"] for row in comparisons]
        story.append(data_table(["Scenario", "Scorable", "Accepted", "Correct", "Correct / 100"], rows,
                                widths=[BODY_WIDTH - 280, 65, 65, 65, 85],
                                number_columns=(1, 2, 3, 4), header_color=BLUE))
    else:
        story.append(Spacer(1, 16))
    return story


def section_content(section, edition):
    technical = edition == TECHNICAL
    heading_role = "technical-section" if technical else "section"
    body_role = "technical-body" if technical else "body"
    story = [Heading(section["title"], f"section-{section['id']}", role=heading_role)]
    story.extend(paragraph(text, body_role) for text in section["paragraphs"])
    if "table" in section:
        table = section["table"]
        story.append(data_table(table["columns"], table["rows"], header_color=BLUE if technical else TEAL))
    return [*story, Spacer(1, 8)]


def source_story(report, edition, source_sha256):
    pedigree = report["pedigree"]
    target = next(person for person in pedigree["persons"] if person["id"] == report["target_id"])
    footprint = (f"{len(pedigree['persons']):,} profiles and "
                 f"{len(pedigree['relationships']):,} relationship entries in the example pedigree.")
    story = [
        Heading("Family tree and sources" if edition == GUIDE else "Provenance and sources", "provenance", role="heading"),
    ]
    if edition == GUIDE:
        story.extend([
            paragraph("Published family tree", "subheading"),
            paragraph(footprint),
            FocusGraphic(target, pedigree),
        ])
    else:
        story.extend([
            paragraph(f"Target {target['label']} ({target['id']}). {footprint}", "note"),
            paragraph(f"{report['report_id']} · Revision {report['revision']} · Report schema {report['schema_version']}"
                      f" · Pedigree schema {pedigree['schema']}", "note"),
            paragraph("Source JSON SHA-256", "subheading"),
            paragraph(source_sha256, "note"),
        ])
    if report["sources"]:
        story.append(paragraph("References", "subheading"))
    for source in report["sources"]:
        url = source["url"]
        linkable = urlsplit(url).scheme in {"http", "https"}
        shown = escape(source["label"] if edition == GUIDE else url)
        markup = f"<link href={quoteattr(url)}>{shown}</link>" if linkable else shown
        if edition == GUIDE:
            story.append(Paragraph(markup, STYLES["guide-source"]))
        else:
            story.append(paragraph(source["label"], "source"))
            story.append(Paragraph(markup, STYLES["source-url"]))
    return story


def build(report, edition, source_sha256, total_pages):
    buffer = BytesIO()
    document = ReportDocument(
        buffer, pagesize=letter, title=f"{report['title']} · {edition.label}", author="Project Dacia",
        subject=f"{report['report_id']} · source JSON SHA-256 {source_sha256}",
        creator="Project Dacia example reports", showBoundary=False,
        invariant=1, pageCompression=1, lang="en",
    )
    frame = Frame(
        MARGIN, BODY_BOTTOM, BODY_WIDTH, BODY_TOP - BODY_BOTTOM,
        leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0,
    )
    document.addPageTemplates(PageTemplate(
        frames=[frame], onPage=partial(draw_page, report=report, edition=edition, total_pages=total_pages),
    ))
    story = [Spacer(1, 1), PageBreak(), *summary_story(report, edition)]
    comparisons = comparison_story(report, edition)
    if comparisons:
        story.extend([PageBreak(), *comparisons])

    sections = [section_content(section, edition) for section in report["editions"][edition.key]["sections"]]
    final = [Spacer(1, 12), *source_story(report, edition, source_sha256)]
    if sections:
        if edition == TECHNICAL or not comparisons:
            story.append(PageBreak())
            story.extend(KeepTogether(section) for section in sections)
        else:
            story.append(KeepTogether(sections[0]))
            if len(sections) > 1:
                story.append(PageBreak())
                story.extend(KeepTogether(section) for section in sections[1:-1])
                final = [*sections[-1], *final]
    story.append(KeepTogether(final))
    document.build(story)
    return buffer.getvalue(), document.page


def read_report(report_id):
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
    for row in report["comparisons"]:
        if not row["scorable"] or not 0 <= row["correct"] <= row["accepted"] <= row["scorable"]:
            raise ValueError(f"Invalid comparison counts in {report_id}: {row['label']}")
    return report, sha256(raw).hexdigest()


def render(report, edition, source_sha256):
    _, total = build(report, edition, source_sha256, total_pages=0)
    rendered, pages = build(report, edition, source_sha256, total_pages=total)
    if pages != total:
        raise ValueError(f"Pagination changed while rendering {report['id']} {edition.key}")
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
    parser.add_argument("--case", choices=REPORT_IDS, help="Build only the specified case")
    parser.add_argument("--check", action="store_true", help="Verify that the public PDFs match fresh renders")
    args = parser.parse_args()
    # ReportLab otherwise lets this variable override the invariant metadata timestamp.
    environ.pop("SOURCE_DATE_EPOCH", None)
    register_fonts(args.font_dir)

    documents = []
    for report_id in (args.case,) if args.case else REPORT_IDS:
        report, source_sha256 = read_report(report_id)
        for edition in EDITIONS:
            data, pages = render(report, edition, source_sha256)
            documents.append((REPORTS / f"{report_id}-{edition.key}.pdf", data, pages))
            if edition == TECHNICAL and report_id in LEGACY_ALIASES:
                documents.append((REPORTS / f"{report_id}.pdf", data, pages))
    for path, data, pages in documents:
        if args.check:
            if not path.is_file() or path.read_bytes() != data:
                raise SystemExit(f"Stale or missing PDF: {path.relative_to(ROOT)}")
        else:
            write_pdf(path, data)
        print(f"{path.relative_to(ROOT)} ({pages} pages, {len(data):,} bytes)")


if __name__ == "__main__":
    main()
