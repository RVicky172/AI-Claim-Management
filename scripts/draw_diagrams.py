"""Create every SVG in docs/gcp/diagrams/.

python scripts/draw_diagrams.py             box diagrams, defined below (standard library only)
python scripts/draw_diagrams.py --mermaid   also the .mmd files (needs Node.js and Chrome;
                                             see docs/gcp/diagrams/README.md)
"""

import json
import re
import shutil
import subprocess
import sys
import tempfile
from html import escape
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "docs" / "gcp" / "diagrams"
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

    d.box(15, 85, 115, 245, "person", "Browser", "claimant", "adjudicator", "admin")
    d.box(330, 85, 170, 60, "service", "web", "Cloud Run service")
    d.box(330, 168, 170, 78, "service", "claims-api", "Cloud Run service")
    d.box(330, 270, 170, 60, "data", "Documents", "Cloud Storage")
    d.box(620, 177, 170, 60, "data", "claims database", "Cloud SQL")
    d.box(940, 167, 230, 80, "worker", "claims-worker", "Cloud Run worker pool")
    d.box(815, 423, 180, 50, "event", "claim.submitted.v1")
    d.box(1015, 423, 175, 50, "event", "claim.adjudicated.v1")
    d.box(920, 568, 190, 64, "worker", "adjudicator", "Cloud Run worker pool")
    d.box(920, 682, 190, 56, "data", "adjudication database", "Cloud SQL")
    d.box(520, 568, 190, 64, "service", "ai-pre-adjudication", "private Cloud Run service")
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
    d = Diagram(1100, 400, "Kafka topics, producers and consumer groups")
    for x, label, anchor in (
        (105, "PRODUCER", "middle"),
        (350, "TOPIC", "middle"),
        (625, "CONSUMER GROUP", "middle"),
        (765, "WHAT IT DOES", "start"),
    ):
        d.text(x, 24, label, 12, 700, "#5f6368", anchor)
    rows = [
        ("claims-worker", "claim.submitted.v1", "adjudicator", "1 to 3 instances", "Decides the claim"),
        ("adjudicator", "claim.adjudicated.v1", "claims-results", "in claims-worker", "Saves outcome and AI result"),
        ("claims-worker", "claim.reviewed.v1", "ai-feedback", "in adjudicator", "Saves a person's feedback on the AI"),
    ]
    for n, (producer, topic, group, where, purpose) in enumerate(rows):
        y = 45 + n * 90
        d.box(20, y, 170, 60, "worker", producer)
        d.box(250, y, 200, 60, "event", topic, "3 partitions")
        d.box(520, y, 210, 60, "worker", group, where)
        d.arrow([(190, y + 30), (250, y + 30)])
        d.arrow([(450, y + 30), (520, y + 30)])
        d.text(765, y + 35, purpose, 13, anchor="start")
    d.box(20, 325, 170, 50, "worker", "any consumer")
    d.box(250, 325, 200, 50, "bad", "claims.dead-letter.v1")
    d.arrow([(190, 350), (250, 350)])
    d.text(480, 355, "Copies of events that could not be processed, for alerts and people.", 13, anchor="start")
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
    d.box(670, 340, 180, 80, "service", "ai-pre-adjudication", "adjudicator identity only")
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
    d = Diagram(1000, 480, "Inside claims-api: modules and who calls whom")
    d.zone(20, 15, 960, 120, "STARTS THE WORK")
    d.zone(20, 180, 960, 105, "DOES THE WORK", "#1a73e8", "#f3f7fe")
    d.zone(20, 330, 960, 130, "TALKS TO THE OUTSIDE", "#f29900", "#fffbf0")
    d.box(40, 48, 260, 70, "service", "routes.py", "REST · process claims-api")
    d.box(380, 48, 260, 70, "worker", "worker.py", "Kafka · process claims-worker")
    d.box(40, 212, 600, 56, "service", "claims.py", "create · submit · list · apply outcome · review")
    d.box(740, 212, 220, 56, "good", "rules.py", "states, limits · no I/O")
    d.box(40, 370, 200, 60, "person", "auth.py", "Firebase, permissions")
    d.box(270, 370, 200, 60, "data", "database.py", "Cloud SQL")
    d.box(500, 370, 200, 60, "data", "storage.py", "Cloud Storage")
    d.box(740, 370, 220, 60, "event", "eventkit", "Kafka, outbox, retries")
    d.arrow([(230, 118), (230, 212)], "call", (240, 162), anchor="start")
    d.arrow([(510, 118), (510, 212)], "call", (520, 162), anchor="start")
    d.arrow([(640, 240), (740, 240)], "ask", (690, 232))
    d.arrow([(100, 118), (100, 157), (10, 157), (10, 400), (40, 400)], "who?", (28, 308), anchor="start")
    d.arrow([(370, 268), (370, 370)], "load, save", (380, 322), anchor="start")
    d.arrow([(600, 268), (600, 370)], "sign, check files", (610, 322), anchor="start")
    d.arrow([(640, 83), (990, 83), (990, 400), (960, 400)], "send, receive", (895, 75))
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
    d.box(x, 505, w, 66, "service", "Ask ai-pre-adjudication, up to 3 attempts", "save facts, or mark as unavailable")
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
        "An unexpected error does not block this flow: see failure handling (document 8).",
        12,
        400,
        "#3c4043",
        "start",
    )
    d.save("15-adjudicator-processing")


def rules():
    rows = [
        ("Service date more than 180 days old?", "yes", "bad", "REJECTED", "SERVICE_DATE_TOO_OLD"),
        ("Did AI pre-adjudication fail?", "yes", "review", "NEEDS_REVIEW", "ASSESSMENT_UNAVAILABLE"),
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


def failures():
    d = Diagram(1120, 640, "What happens to an event that fails")
    d.box(40, 30, 260, 54, "event", "Event from Kafka")
    d.box(40, 140, 260, 54, "worker", "Handle it")
    d.box(40, 560, 260, 54, "good", "Commit offset, next event")
    d.box(400, 140, 300, 54, "step", "What kind of failure?")
    d.box(800, 30, 290, 70, "review", "Pause, then try the same event", "after 1, 2, 4 ... 30 seconds")
    d.box(400, 260, 300, 54, "step", "Three quick attempts failed?")
    d.box(400, 370, 300, 60, "data", "Set aside: WAITING", "failed_events table")
    d.box(800, 370, 290, 60, "worker", "Try again later", "after 1, 5 and 30 minutes")
    d.box(800, 470, 290, 60, "bad", "DEAD", "dead-letter topic + alert")
    d.box(800, 570, 290, 50, "person", "Person fixes and replays")
    d.box(400, 478, 300, 44, "good", "RESOLVED")
    d.arrow([(170, 84), (170, 140)])
    d.arrow([(170, 194), (170, 560)], "success", (180, 470), anchor="start")
    d.arrow([(300, 167), (400, 167)], "error", (350, 159))
    d.arrow([(700, 155), (750, 155), (750, 80), (800, 80)], "dependency is down", (740, 128), anchor="end")
    d.arrow([(800, 50), (350, 50), (350, 120), (230, 120), (230, 140)])
    d.arrow([(550, 194), (550, 260)], "this event", (560, 231), anchor="start")
    d.arrow([(400, 287), (235, 287), (235, 194)], "no: again", (318, 279))
    d.arrow([(550, 314), (550, 370)], "yes", (560, 346), anchor="start")
    d.arrow([(400, 400), (235, 400), (235, 560)], "go on", (318, 392))
    d.arrow([(700, 400), (800, 400)], "", (750, 392))
    d.arrow([(860, 430), (860, 450), (745, 450), (745, 500), (700, 500)], "works", (722, 492))
    d.arrow([(1000, 430), (1000, 470)], "still fails", (1010, 454), anchor="start")
    d.arrow([(945, 530), (945, 570)])
    d.arrow([(800, 595), (360, 595), (360, 416), (400, 416)], "replay", (580, 587))
    d.arrow([(700, 178), (1105, 178), (1105, 500), (1090, 500)], "can never work, e.g. not valid JSON", (900, 170))
    d.save("20-failure-handling")


def access():
    d = Diagram(1060, 300, "Access check for one request")
    d.box(20, 60, 150, 70, "person", "Request", "with token")
    checks = [
        (230, "1. Who is it?", "valid Firebase token", "401", "not signed in"),
        (480, "2. May this role do it?", "role to permission table", "403", "not permitted"),
        (730, "3. May they, to this claim?", "owner, or in their group", "404", "nothing to see"),
    ]
    for n, (x, title, subtitle, code, meaning) in enumerate(checks):
        d.box(x, 60, 200, 70, "step", title, subtitle)
        d.arrow([(170 if n == 0 else x - 50, 95), (x, 95)], "yes" if n else "", (x - 25, 87))
        d.box(x + 30, 200, 140, 60, "bad", code, meaning)
        d.arrow([(x + 100, 130), (x + 100, 200)], "no", (x + 110, 170), anchor="start")
    d.box(980, 60, 70, 70, "good", "Do it")
    d.arrow([(930, 95), (980, 95)], "yes", (955, 87))
    d.save("21-access-check")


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
    for draw in (architecture, events, security, components, processing, rules, failures, access):
        draw()
    if "--mermaid" in sys.argv[1:]:
        mermaid()
