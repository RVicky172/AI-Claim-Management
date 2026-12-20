"""Create every SVG in docs/diagrams/.

python scripts/draw_diagrams.py             box diagrams, defined below (standard library only)
python scripts/draw_diagrams.py --mermaid   also the .mmd files (needs Node.js and Chrome, see docs/diagrams/README.md)
"""

import json
import re
import shutil
import subprocess
import sys
import tempfile
from html import escape
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "docs" / "diagrams"
KINDS = {  # fill, border
    "person": ("#f1f3f4", "#5f6368"),
    "service": ("#d2e3fc", "#1a73e8"),
    "worker": ("#ceead6", "#188038"),
    "data": ("#feefc3", "#f29900"),
    "event": ("#e9d2fd", "#8430ce"),
    "external": ("#ffffff", "#5f6368"),
    "good": ("#ceead6", "#188038"),
    "bad": ("#fad2cf", "#d93025"),
    "review": ("#feefc3", "#f29900"),
    "step": ("#ffffff", "#5f6368"),
}


class Diagram:
    def __init__(self, width, height, title):
        self.size, self.title = (width, height), title
        self.back, self.lines, self.front = [], [], []

    def text(self, x, y, value, size=13, weight=400, color="#202124", anchor="middle", layer=None, halo=False):
        outline = ' stroke="#ffffff" stroke-width="4" paint-order="stroke"' if halo else ""
        (self.front if layer is None else layer).append(
            f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{color}" '
            f'text-anchor="{anchor}"{outline}>{escape(value)}</text>'
        )

    def zone(self, x, y, w, h, label, color="#5f6368", fill="#f8f9fa", dash=False):
        style = ' stroke-dasharray="6 4"' if dash else ""
        self.back.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{fill}" stroke="{color}"{style}/>'
        )
        self.text(x + 14, y + 22, label, 12, 700, color, "start", self.back)

    def box(self, x, y, w, h, kind, title, *subtitles):
        fill, border = KINDS[kind]
        dash = ' stroke-dasharray="5 4"' if kind == "external" else ""
        self.front.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{fill}" stroke="{border}" '
            f'stroke-width="1.6"{dash}/>'
        )
        top = y + h / 2 + 5 - 8 * len(subtitles)
        self.text(x + w / 2, top, title, 14, 700)
        for n, line in enumerate(subtitles, 1):
            self.text(x + w / 2, top + 16 * n, line, 12, 400, "#3c4043")

    def arrow(self, points, label="", at=None, step=None, anchor="middle", dash=False):
        """Draw a line through points. `at` places the label; `step` adds a numbered badge before it."""
        path = " ".join(f"{x},{y}" for x, y in points)
        style = ' stroke-dasharray="5 4"' if dash else ""
        self.lines.append(
            f'<polyline points="{path}" fill="none" stroke="#3c4043" stroke-width="1.6" '
            f'marker-end="url(#head)"{style}/>'
        )
        if at is None:
            return
        x, y = at
        if step is not None:
            width = len(label) * 6.1
            left = {"middle": x - width / 2 - 13, "start": x + 10}[anchor]
            self.front.append(f'<circle cx="{left}" cy="{y - 4}" r="10" fill="#202124"/>')
            self.text(left, y, str(step), 11, 700, "#ffffff")
            x, anchor = left + 15, "start"
        self.text(x, y, label, 12, 400, "#202124", anchor, halo=True)

    def save(self, name):
        w, h = self.size
        body = "\n".join(self.back + self.lines + self.front)
        (OUT / f"{name}.svg").write_text(
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
            f'font-family="Segoe UI, Roboto, Arial, sans-serif" role="img">\n<title>{escape(self.title)}</title>\n'
            '<defs><marker id="head" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" '
            'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="#3c4043"/></marker></defs>\n'
            f'<rect width="{w}" height="{h}" fill="#ffffff"/>\n{body}\n</svg>\n',
            encoding="utf-8",
            newline="\n",
        )


def architecture():
    d = Diagram(1240, 790, "Architecture: the numbered path of one claim through Google Cloud")
    d.zone(195, 12, 1030, 766, "GOOGLE CLOUD", "#80868b", "#ffffff", dash=True)
    d.zone(215, 45, 990, 310, "CLAIMS · submit a claim, show the outcome", "#1a73e8", "#f3f7fe")
    d.zone(795, 385, 410, 110, "MANAGED KAFKA", "#8430ce", "#fbf5ff")
    d.zone(215, 530, 520, 125, "AI · read the documents", "#1a73e8", "#f3f7fe")
    d.zone(795, 530, 410, 225, "ADJUDICATION", "#188038", "#f2faf4")

    d.box(15, 85, 115, 245, "person", "Browser", "claimant", "or reviewer")
    d.box(330, 85, 170, 60, "service", "web", "Cloud Run service")
    d.box(330, 168, 170, 78, "service", "claims-api", "Cloud Run service")
    d.box(330, 270, 170, 60, "data", "Documents", "Cloud Storage")
    d.box(620, 177, 170, 60, "data", "claims database", "Cloud SQL")
    d.box(940, 167, 230, 80, "worker", "claims-worker", "Cloud Run worker pool")
    d.box(815, 423, 180, 50, "event", "claim.submitted.v1")
    d.box(1015, 423, 175, 50, "event", "claim.adjudicated.v1")
    d.box(920, 568, 190, 64, "worker", "adjudicator", "Cloud Run worker pool")
    d.box(920, 682, 190, 56, "data", "adjudication database", "Cloud SQL")
    d.box(520, 568, 190, 64, "service", "ai-agent", "private Cloud Run service")
    d.box(235, 568, 130, 64, "external", "Gemini", "Google AI model")

    d.arrow([(130, 115), (330, 115)], "open the app", (232, 107), 1)
    d.arrow([(130, 190), (330, 190)], "create claim", (232, 182), 2)
    d.arrow([(130, 300), (330, 300)], "upload files", (232, 292), 3)
    d.arrow([(130, 226), (330, 226)], "submit", (232, 218), 4)
    d.arrow([(415, 246), (415, 270)], "check files", (425, 263), 5, "start")
    d.arrow([(500, 207), (620, 207)], "save", (560, 195), 6)
    d.arrow([(790, 195), (940, 195)], "read event", (868, 186), 7)
    d.arrow([(975, 247), (975, 423)], "publish", (893, 318), 8, "start")
    d.arrow([(975, 473), (975, 568)], "consume", (893, 518), 9, "start")
    d.arrow([(920, 600), (710, 600)], "ask for facts", (815, 590), 10)
    d.arrow([(615, 568), (615, 300), (500, 300)], "read exact files", (625, 440), 11, "start")
    d.arrow([(520, 600), (365, 600)], "extract facts", (442, 590), 12)
    d.arrow([(1015, 632), (1015, 682)], "apply rules, save", (1025, 662), 13, "start")
    d.arrow([(1060, 568), (1060, 473)], "publish", (1070, 518), 14, "start")
    d.arrow([(1060, 423), (1060, 247)], "consume", (1070, 318), 15, "start")
    d.arrow([(940, 225), (790, 225)], "save outcome", (868, 244), 16)
    d.save("01-architecture")


def events():
    d = Diagram(1100, 330, "Kafka topics, producers and consumer groups")
    d.text(105, 24, "PRODUCER", 12, 700, "#5f6368")
    d.text(350, 24, "TOPIC", 12, 700, "#5f6368")
    d.text(625, 24, "CONSUMER GROUP", 12, 700, "#5f6368")
    d.text(765, 24, "WHAT IT DOES", 12, 700, "#5f6368", "start")
    d.box(20, 60, 170, 60, "worker", "claims-worker")
    d.box(250, 60, 200, 60, "event", "claim.submitted.v1", "3 partitions")
    d.box(520, 40, 210, 44, "worker", "adjudicator", "1 to 3 instances")
    d.box(520, 96, 210, 44, "external", "audit", "later: feature 042")
    d.box(20, 180, 170, 60, "worker", "adjudicator")
    d.box(250, 180, 200, 60, "event", "claim.adjudicated.v1", "3 partitions")
    d.box(520, 160, 210, 44, "worker", "claims-results", "1 instance")
    d.box(520, 216, 210, 44, "external", "audit", "later: feature 042")
    d.box(250, 274, 200, 44, "bad", "claims.dead-letter.v1")
    for y in (90, 210):
        d.arrow([(190, y), (250, y)])
        d.arrow([(450, y), (485, y), (485, y - 28), (520, y - 28)])
        d.arrow([(450, y), (485, y), (485, y + 28), (520, y + 28)], dash=True)
    for y, line in (
        (66, "Decides the claim"),
        (122, "Keeps a permanent record"),
        (186, "Updates the claim the user sees"),
        (242, "Keeps a permanent record"),
    ):
        d.text(765, y, line, 13, anchor="start")
    d.text(465, 301, "Events that no consumer can read go here for a person to inspect.", 13, anchor="start")
    d.save("04-events")


def security():
    d = Diagram(1200, 480, "Security zones: what is public, what is private")
    d.zone(190, 12, 995, 456, "GOOGLE CLOUD PROJECT", "#80868b", "#ffffff", dash=True)
    d.zone(320, 50, 220, 400, "REACHABLE FROM INTERNET", "#d93025", "#fef7f6")
    d.zone(650, 50, 220, 400, "NO PUBLIC ACCESS", "#188038", "#f2faf4")
    d.zone(985, 50, 185, 170, "PRIVATE NETWORK (VPC)", "#8430ce", "#fbf5ff")
    d.zone(985, 250, 185, 200, "DATA · IAM ONLY", "#f29900", "#fffbf0")
    d.box(15, 90, 115, 330, "person", "Internet")
    d.box(340, 90, 180, 80, "service", "web", "static files only")
    d.box(340, 215, 180, 80, "service", "claims-api", "checks token and owner")
    d.box(340, 340, 180, 80, "data", "Cloud Storage", "signed URLs only")
    d.box(670, 90, 180, 80, "worker", "claims-worker", "has no URL")
    d.box(670, 215, 180, 80, "worker", "adjudicator", "has no URL")
    d.box(670, 340, 180, 80, "service", "ai-agent", "adjudicator identity only")
    d.box(1002, 90, 150, 105, "event", "Managed Kafka", "private address")
    d.box(1002, 288, 150, 70, "data", "Cloud SQL", "two databases", "two users")
    d.box(1002, 372, 150, 62, "data", "Secret Manager", "passwords")
    d.arrow([(130, 130), (340, 130)], "HTTPS", (235, 121))
    d.arrow([(130, 255), (340, 255)], "HTTPS", (235, 230))
    d.text(235, 246, "+ user token", 12)
    d.arrow([(130, 380), (340, 380)], "signed URL", (235, 355))
    d.text(235, 371, "one file, 10 min", 12)
    d.arrow([(850, 120), (1002, 120)], "TLS + identity", (925, 111))
    d.arrow([(850, 235), (925, 235), (925, 170), (1002, 170)], "TLS + identity", (925, 251))
    d.arrow([(760, 295), (760, 340)], "ID token", (770, 322), anchor="start")
    d.arrow([(670, 380), (520, 380)], "read only", (595, 371))
    d.save("05-security-zones")


def components():
    d = Diagram(1000, 560, "Inside claims-api: layers and the direction of dependencies")
    d.zone(20, 15, 960, 125, "ENTRY POINTS · what starts the work")
    d.zone(20, 175, 600, 110, "APPLICATION · use cases", "#1a73e8", "#f3f7fe")
    d.zone(20, 320, 600, 85, "DOMAIN · pure rules, no I/O", "#188038", "#f2faf4")
    d.zone(20, 440, 960, 105, "ADAPTERS · the outside world", "#f29900", "#fffbf0")
    d.box(40, 50, 260, 70, "service", "REST routes", "process: claims-api")
    d.box(340, 50, 260, 70, "worker", "Results consumer", "process: claims-worker")
    d.box(700, 50, 260, 70, "worker", "Outbox relay", "process: claims-worker")
    d.box(40, 210, 560, 56, "service", "create · submit · list · apply outcome · review")
    d.box(40, 350, 560, 42, "good", "claim states, limits, who may see what")
    d.box(40, 475, 200, 52, "person", "Token verifier", "used by REST routes")
    d.box(280, 475, 200, 52, "data", "Document store", "Cloud Storage")
    d.box(520, 475, 200, 52, "data", "Repository", "Cloud SQL")
    d.box(760, 475, 200, 52, "event", "Event client", "Kafka, from eventkit")
    d.arrow([(250, 120), (250, 210)], "call", (260, 160), anchor="start")
    d.arrow([(470, 120), (470, 210)], "call", (480, 160), anchor="start")
    d.arrow([(320, 266), (320, 350)], "ask", (330, 308), anchor="start")
    d.arrow([(600, 238), (650, 238), (650, 440)], "load, save, sign", (658, 350), anchor="start")
    d.arrow([(830, 120), (830, 440)], "read outbox, publish", (840, 300), anchor="start")
    d.save("18-claims-components")


def processing():
    d = Diagram(1000, 800, "Adjudicator: processing one event")
    x, w = 330, 320
    mid = x + w / 2
    d.box(x, 15, w, 50, "event", "Event from claim.submitted.v1")
    d.box(x, 105, w, 54, "step", "Does it match the schema?")
    d.box(x, 205, w, 54, "step", "Is the claim already decided?")
    d.box(x, 305, w, 54, "step", "Service date within 180 days?")
    d.box(x, 405, w, 54, "step", "Are facts already saved?")
    d.box(x, 505, w, 66, "service", "Ask ai-agent, up to 3 attempts", "save facts, or mark as unavailable")
    d.box(x, 611, w, 50, "worker", "Apply the rules (4.6)")
    d.box(x, 697, w, 50, "data", "Save outcome + event together")
    d.box(750, 697, 220, 50, "good", "Commit Kafka offset", "event is finished")
    d.box(750, 105, 220, 54, "bad", "Copy to dead-letter topic")
    for a, b, label in (
        (65, 105, ""),
        (159, 205, "yes"),
        (259, 305, "no"),
        (359, 405, "yes"),
        (459, 505, "no"),
        (571, 611, ""),
        (661, 697, ""),
    ):
        d.arrow([(mid, a), (mid, b)], label, (mid + 10, (a + b) / 2 + 4), anchor="start")
    d.arrow([(650, 132), (750, 132)], "no", (700, 124))
    d.arrow([(900, 159), (900, 697)])
    d.arrow([(650, 232), (830, 232), (830, 697)], "yes: repeated event", (738, 224))
    d.arrow([(650, 722), (750, 722)])
    d.arrow([(330, 332), (130, 332), (130, 645), (330, 645)], "no: skip the AI", (230, 324))
    d.arrow([(330, 432), (190, 432), (190, 627), (330, 627)], "yes: reuse them", (258, 424))
    d.text(
        20,
        780,
        "If the process stops before the offset is committed, Kafka delivers the event again and the saved "
        "steps are skipped.",
        12,
        400,
        "#3c4043",
        "start",
    )
    d.save("15-adjudicator-processing")


def rules():
    rows = [
        ("Service date more than 180 days old?", "yes", "bad", "REJECTED", "SERVICE_DATE_TOO_OLD"),
        ("Did the AI agent fail?", "yes", "review", "NEEDS_REVIEW", "ASSESSMENT_UNAVAILABLE"),
        ("Suspicious content in a document?", "yes", "review", "NEEDS_REVIEW", "SUSPICIOUS_CONTENT"),
        ("Is there a valid invoice?", "no", "review", "NEEDS_REVIEW", "NO_VALID_INVOICE"),
        ("Is confidence at least 0.80?", "no", "review", "NEEDS_REVIEW", "LOW_CONFIDENCE"),
        ("Do details match and sums add up?", "no", "review", "NEEDS_REVIEW", "DETAILS_MISMATCH"),
        ("Claimed more than the invoice total?", "yes", "bad", "REJECTED", "AMOUNT_EXCEEDS_INVOICE"),
        ("Claimed more than $1,000.00?", "yes", "review", "NEEDS_REVIEW", "ABOVE_AUTO_APPROVAL_LIMIT"),
    ]
    step = 68
    d = Diagram(860, 30 + step * 9, "Adjudication rules in order; the first match decides")
    for n, (question, leave, kind, outcome, reason) in enumerate(rows):
        y = 15 + n * step
        stay = "no" if leave == "yes" else "yes"
        d.box(20, y, 350, 42, "step", f"{n + 1}. {question}")
        d.box(510, y, 330, 42, kind, outcome, reason)
        d.arrow([(370, y + 21), (510, y + 21)], leave, (440, y + 14))
        d.arrow([(195, y + 42), (195, y + step)], stay, (205, y + 59), anchor="start")
    y = 15 + 8 * step
    d.box(20, y, 350, 42, "good", "9. APPROVED", "ALL_CHECKS_PASSED")
    d.save("16-rules")


def mermaid():
    """Render each .mmd file and give the SVG a fixed size, so that it displays well inside an <img>."""
    npx = shutil.which("npx") or sys.exit("Node.js is required for --mermaid")
    settings = {
        "theme": "neutral",
        "fontFamily": "Segoe UI, Roboto, Arial, sans-serif",
        "htmlLabels": False,
        "themeVariables": {"noteBkgColor": "#3c4043", "noteTextColor": "#ffffff"},
    }
    with tempfile.TemporaryDirectory() as tmp:
        config = Path(tmp) / "config.json"
        config.write_text(json.dumps(settings), encoding="utf-8")
        for source in sorted(OUT.glob("*.mmd")):
            target = source.with_suffix(".svg")
            subprocess.run(
                [
                    npx,
                    "-y",
                    "-p",
                    "@mermaid-js/mermaid-cli@12.2.0",
                    "mmdc",
                    "-q",
                    "-b",
                    "white",
                    "-c",
                    str(config),
                    "-I",
                    source.stem,
                    "-i",
                    str(source),
                    "-o",
                    str(target),
                ],
                check=True,
            )
            svg = target.read_text(encoding="utf-8")
            width, height = re.search(r'viewBox="[-\d.]+ [-\d.]+ ([\d.]+) ([\d.]+)"', svg).groups()
            svg = svg.replace('width="100%"', f'width="{width}" height="{height}"', 1)
            target.write_text(svg, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    for draw in (architecture, events, security, components, processing, rules):
        draw()
    if "--mermaid" in sys.argv[1:]:
        mermaid()
