"""Create every SVG in docs/gcp/diagrams/.

python scripts/draw_diagrams.py   every diagram is defined below (standard library only; no Mermaid)
"""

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
        if points:  # no points: only the label and badge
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

    def link(self, points, label="", at=None):
        """A line without an arrow head, for relationships between tables."""
        path = " ".join(f"{x},{y}" for x, y in points)
        self.lines.append(f'<polyline points="{path}" fill="none" stroke="#5f6368" stroke-width="1.4"/>')
        if at is not None:
            self.text(*at, label, 12, 400, "#202124", halo=True)

    def table(self, x, y, name, columns, widths=(95, 165, 50, 175)):
        """A database table: one row per column as (type, name, key, note). Returns (x, y, width, height)."""
        row, head = 22, 30
        w, h = sum(widths), head + row * len(columns)
        fill, border = KINDS["data"]
        self.front.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="#ffffff"'
            f' stroke="{border}" stroke-width="1.4"/>'
        )
        self.front.append(f'<path d="M{x},{y + head} h{w}" stroke="{border}"/>')
        self.front.append(
            f'<rect x="{x + 0.7}" y="{y + 0.7}" width="{w - 1.4}" height="{head - 1.4}" rx="6" fill="{fill}"/>'
        )
        self.text(x + w / 2, y + 20, name, 14, 700)
        for n, values in enumerate(columns):
            top = y + head + n * row
            if n % 2:
                self.back.append(f'<rect x="{x}" y="{top}" width="{w}" height="{row}" fill="#fafafa"/>')
            left = x
            for width, value, weight, color in zip(
                widths, values, (400, 600, 700, 400), ("#5f6368", "#202124", "#b06000", "#5f6368"), strict=True
            ):
                self.text(left + 8, top + 15, value, 12, weight, color, "start")
                left += width
        return x, y, w, h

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


def sequence(name, title, actors, steps, gap=200, box_w=170, right=40):
    """A sequence diagram drawn like the others.

    actors: (key, label, kind). steps, in order:
      ("msg", from, to, text)        numbered message      ("reply", from, to, text)  numbered answer, dashed
      ("self", who, text)            a step inside one participant
      ("frame", label, kind)         opens a frame: kind "stage" (shaded), "alt" or "loop" (outlined); nests
      ("else", label)                divides an "alt" frame             ("end",)  closes the last frame
    """
    x_of = {key: 30 + box_w / 2 + n * gap for n, (key, _, _) in enumerate(actors)}
    width = int(30 * 2 + box_w + gap * (len(actors) - 1) + right)
    drawn, frames, number, y = [], [], 0, 100
    for step in steps:
        kind = step[0]
        if kind in ("msg", "reply"):
            number += 1
            y += 40
            drawn.append((kind, step, y, number))
        elif kind == "self":
            number += 1
            y += 48
            drawn.append((kind, step, y, number))
        elif kind == "frame":
            y += 16
            depth = sum(1 for f in frames if f[3] is None)  # frames still open around this one
            frames.append([step[1], step[2], y, None, depth, []])
            y += 18
        elif kind == "else":
            y += 16
            open_frames = [f for f in frames if f[3] is None]
            open_frames[-1][5].append((step[1], y))
            y += 10
        elif kind == "end":
            y += 16
            [f for f in frames if f[3] is None][-1][3] = y
    height = int(y + 40)
    d = Diagram(width, height, title)
    for label, kind, top, bottom, depth, splits in frames:
        inset = 12 + 14 * depth
        x, w = inset, width - 2 * inset
        if kind == "stage":
            d.back.append(f'<rect x="{x}" y="{top}" width="{w}" height="{bottom - top}" rx="10" fill="#f3f7fe"/>')
            d.text(x + 12, top + 16, label, 12, 700, "#1a73e8", "start", d.back)
        else:
            d.back.append(
                f'<rect x="{x}" y="{top}" width="{w}" height="{bottom - top}" rx="6" fill="none" stroke="#9aa0a6"/>'
            )
            d.text(x + 10, top + 16, label, 12, 700, "#5f6368", "start", d.back)
            for split, at in splits:
                d.back.append(f'<path d="M{x},{at} h{w}" stroke="#9aa0a6" stroke-dasharray="5 4"/>')
                d.text(x + 10, at + 15, split, 12, 700, "#5f6368", "start", d.back)
    for key, label, kind in actors:
        x = x_of[key]
        d.lines.append(f'<path d="M{x},66 V{height - 20}" stroke="#bdc1c6" stroke-dasharray="4 4"/>')
        d.box(x - box_w / 2, 20, box_w, 46, kind, label)
    for kind, step, y, number in drawn:
        if kind == "self":
            x = x_of[step[1]]
            d.arrow([(x + 2, y - 16), (x + 34, y - 16), (x + 34, y + 6), (x + 6, y + 6)])
            d.arrow([], step[2], (x + 44, y - 1), number, "start")
        else:
            start, end = x_of[step[1]], x_of[step[2]]
            shift = 6 if end > start else -6
            d.arrow([(start, y), (end - shift, y)], dash=kind == "reply")
            d.arrow([], step[3], (min(start, end) + (14 if end > start else 26), y - 8), number, "start")
    d.save(name)


def journey():
    sequence(
        "03-claim-journey",
        "One claim from submit to outcome",
        [
            ("U", "Browser", "person"),
            ("A", "claims-api", "service"),
            ("G", "Cloud Storage", "data"),
            ("W", "claims-worker", "worker"),
            ("K", "Kafka", "event"),
            ("J", "adjudicator", "worker"),
            ("D", "data-uploader", "worker"),
            ("I", "ai-pre-adjudication", "service"),
        ],
        [
            ("frame", "STAGE 1 · Submit (the person waits)", "stage"),
            ("msg", "U", "A", "Create claim"),
            ("reply", "A", "U", "Draft + upload URLs"),
            ("msg", "U", "G", "Upload 1 to 3 files"),
            ("msg", "U", "A", "Submit claim"),
            ("msg", "A", "G", "Check files arrived"),
            ("self", "A", "Save SUBMITTED + event"),
            ("reply", "A", "U", "202 Accepted"),
            ("end",),
            ("frame", "STAGE 2 · Read the documents and decide (in the background)", "stage"),
            ("msg", "W", "K", "claim.submitted.v1"),
            ("msg", "K", "J", "Deliver event"),
            ("self", "J", "Keep the claim, wait"),
            ("msg", "K", "D", "Deliver the same event"),
            ("msg", "D", "G", "Copy the files to the bucket of data-uploader"),
            ("msg", "D", "I", "Claim + copies"),
            ("reply", "I", "D", "Facts"),
            ("self", "D", "Save facts + event"),
            ("msg", "D", "K", "claim.pre-adjudicated.v1"),
            ("msg", "K", "J", "Deliver event"),
            ("self", "J", "Apply rules, save outcome"),
            ("msg", "J", "K", "claim.adjudicated.v1"),
            ("end",),
            ("frame", "STAGE 3 · Show the outcome", "stage"),
            ("msg", "K", "W", "Deliver event"),
            ("self", "W", "Update claim status"),
            ("msg", "U", "A", "Read claim (every 5 s)"),
            ("reply", "A", "U", "APPROVED, REJECTED or NEEDS_REVIEW"),
            ("end",),
        ],
        gap=190,
        right=150,
    )


def submit():
    sequence(
        "10-submit",
        "Create, upload and submit, with error cases",
        [
            ("U", "Browser", "person"),
            ("A", "claims-api", "service"),
            ("D", "claims database", "data"),
            ("G", "Cloud Storage", "data"),
        ],
        [
            ("msg", "U", "A", "POST /v1/claims + Idempotency-Key"),
            ("self", "A", "Verify token, validate fields"),
            ("msg", "A", "D", "Insert claim (DRAFT) and documents"),
            ("self", "A", "Sign one PUT URL per file, 10 min"),
            ("reply", "A", "U", "201 claim + uploads[]"),
            ("frame", "loop: each file, 1 to 3", "loop"),
            ("msg", "U", "G", "PUT file with the signed headers"),
            ("reply", "G", "U", "200, or 4xx if too large or already there"),
            ("end",),
            ("msg", "U", "A", "POST /v1/claims/{id}/submit"),
            ("msg", "A", "G", "Read metadata and first bytes"),
            ("frame", "if a file is missing", "alt"),
            ("reply", "A", "U", "409 DOCUMENTS_MISSING"),
            ("else", "else if the content is wrong"),
            ("reply", "A", "U", "422 DOCUMENT_CONTENT_MISMATCH"),
            ("else", "else, all files valid"),
            ("frame", "One transaction", "stage"),
            ("msg", "A", "D", "DRAFT → SUBMITTED, save generations"),
            ("msg", "A", "D", "Insert history row"),
            ("msg", "A", "D", "Insert outbox row (claim.submitted.v1)"),
            ("end",),
            ("reply", "A", "U", "202 claim SUBMITTED"),
            ("end",),
        ],
        gap=270,
        right=200,
    )


def outbox():
    sequence(
        "11-outbox",
        "Outbox relay loop",
        [("D", "Database", "data"), ("R", "Outbox relay", "worker"), ("K", "Kafka", "event")],
        [
            ("frame", "loop: until shutdown", "loop"),
            ("msg", "R", "D", "Select 50 unsent rows, lock, skip locked"),
            ("msg", "R", "K", "Produce each row, key = claim ID"),
            ("frame", "if acknowledged", "alt"),
            ("reply", "K", "R", "Stored on the brokers"),
            ("msg", "R", "D", "Set sent_at, commit"),
            ("else", "else, Kafka unavailable"),
            ("msg", "R", "D", "Roll back, rows stay unsent"),
            ("self", "R", "Wait, then try again"),
            ("end",),
            ("end",),
        ],
        gap=300,
        right=60,
    )


def assessment():
    sequence(
        "17-ai-pre-adjudication",
        "One assessment request",
        [
            ("D", "data-uploader", "worker"),
            ("R", "Cloud Run IAM", "step"),
            ("I", "ai-pre-adjudication", "service"),
            ("G", "Copies (Storage)", "data"),
            ("M", "Gemini", "external"),
        ],
        [
            ("msg", "D", "R", "POST /v1/assessments + ID token"),
            ("self", "R", "Is the caller data-uploader?"),
            ("msg", "R", "I", "Forward request"),
            ("self", "I", "Is every URI in the bucket with the copies?"),
            ("frame", "load: each document", "loop"),
            ("msg", "I", "G", "Download the exact generation"),
            ("reply", "G", "I", "File bytes"),
            ("end",),
            ("frame", "extract and check: at most twice, again only if the answer has the wrong form", "loop"),
            ("msg", "I", "M", "Prompt + files + output schema"),
            ("reply", "M", "I", "Structured answer"),
            ("end",),
            ("frame", "if the answer fits the schema", "alt"),
            ("self", "I", "compare: claimed beside found values, in code"),
            ("reply", "I", "D", "report: 200 facts, comparison, trace"),
            ("else", "else"),
            ("reply", "I", "D", "503, the caller tries again later"),
            ("end",),
        ],
        gap=230,
        right=110,
    )


def pre_adjudication():
    sequence(
        "25-data-uploader",
        "data-uploader: from the submitted claim to the report",
        [
            ("K", "Kafka", "event"),
            ("U", "data-uploader", "worker"),
            ("P", "its PostgreSQL", "data"),
            ("G", "Cloud Storage", "data"),
            ("I", "ai-pre-adjudication", "service"),
            ("B", "BigQuery", "data"),
        ],
        [
            ("msg", "K", "U", "claim.submitted.v1"),
            ("msg", "U", "P", "Open a run, one per claim"),
            ("frame", "if the run is finished: a repeated event", "alt"),
            ("self", "U", "Nothing more to do"),
            ("else", "else"),
            ("msg", "U", "G", "Copy each file, exact version, to its own bucket"),
            ("msg", "U", "I", "Claim without claimant ID + copies, at most 3 attempts"),
            ("reply", "I", "U", "Facts, comparison, trace"),
            ("frame", "One transaction", "stage"),
            ("msg", "U", "P", "Save result, or UNAVAILABLE"),
            ("msg", "U", "P", "Insert outbox row"),
            ("end",),
            ("msg", "U", "K", "claim.pre-adjudicated.v1"),
            ("end",),
            ("frame", "loop: every 2 seconds, apart from the claims", "loop"),
            ("msg", "U", "P", "Finished runs that BigQuery does not have"),
            ("msg", "U", "B", "Add rows: runs, agent_steps"),
            ("msg", "U", "P", "Set exported_at. If BigQuery is away: later"),
            ("end",),
        ],
        gap=230,
        right=40,
    )


def review():
    sequence(
        "19-human-review",
        "Human review and AI feedback",
        [
            ("S", "adjudicator service", "worker"),
            ("SD", "adjudication database", "data"),
            ("K", "Kafka", "event"),
            ("A", "claims-api and worker", "service"),
            ("AD", "claims database", "data"),
            ("P", "Adjudicator (person)", "person"),
        ],
        [
            ("frame", "The AI result arrives; staff get a copy with the outcome", "stage"),
            ("msg", "K", "S", "claim.pre-adjudicated.v1"),
            ("msg", "S", "SD", "Save AI result + outcome (never changed)"),
            ("msg", "S", "K", "claim.adjudicated.v1 with the AI result"),
            ("msg", "K", "A", "Deliver"),
            ("msg", "A", "AD", "Save outcome + copy of the AI result"),
            ("end",),
            ("frame", "A person checks it", "stage"),
            ("msg", "P", "A", "Open claim"),
            ("reply", "A", "P", "Claim, documents, AI result, reason"),
            ("msg", "P", "A", "Decision + note + AI feedback"),
            ("self", "A", "In their group? Not their own claim? Not reviewed yet?"),
            ("msg", "A", "AD", "Save review, new status, history, outbox row"),
            ("reply", "A", "P", "Final decision"),
            ("end",),
            ("frame", "The feedback returns to the AI side", "stage"),
            ("msg", "A", "K", "claim.reviewed.v1"),
            ("msg", "K", "S", "Deliver"),
            ("msg", "S", "SD", "Save feedback beside the original AI result"),
            ("end",),
        ],
        gap=230,
        right=40,
    )


def context():
    d = Diagram(1060, 420, "Who uses the platform, and what it uses")
    d.box(20, 40, 170, 70, "person", "Claimant")
    d.box(20, 175, 170, 70, "person", "Adjudicator")
    d.box(20, 310, 170, 70, "person", "Admin")
    d.box(420, 150, 240, 120, "service", "Claims Reimbursement", "Platform", "four systems")
    d.box(450, 20, 180, 60, "external", "GitHub Actions", "build and deploy")
    d.box(830, 90, 210, 70, "external", "Firebase Authentication", "who is the user?")
    d.box(830, 260, 210, 70, "external", "Gemini", "what do the documents say?")
    d.arrow([(190, 75), (300, 75), (300, 180), (420, 180)], "submits claims, sees outcome", (305, 128), anchor="start")
    d.arrow([(190, 210), (420, 210)], "checks AI results, decides", (305, 202))
    admin = "manages users, sees all claims"
    d.arrow([(190, 345), (300, 345), (300, 240), (420, 240)], admin, (305, 300), anchor="start")
    d.arrow([(540, 80), (540, 150)])
    d.arrow([(660, 185), (745, 185), (745, 125), (830, 125)])
    d.arrow([(660, 235), (745, 235), (745, 295), (830, 295)])
    d.save("02-context")


def states():
    d = Diagram(1040, 380, "Claim states")
    d.front.append('<circle cx="40" cy="190" r="10" fill="#202124"/>')
    d.box(90, 160, 140, 60, "step", "DRAFT")
    d.box(320, 160, 160, 60, "step", "SUBMITTED")
    d.box(600, 30, 180, 60, "good", "APPROVED")
    d.box(600, 160, 180, 60, "review", "NEEDS_REVIEW")
    d.box(600, 290, 180, 60, "bad", "REJECTED")
    d.arrow([(50, 190), (90, 190)], "create", (70, 180))
    d.arrow([(230, 190), (320, 190)], "submit", (275, 180))
    d.arrow([(400, 160), (400, 60), (600, 60)], "rules", (500, 52))
    d.arrow([(480, 190), (600, 190)], "rules", (540, 182))
    d.arrow([(400, 220), (400, 320), (600, 320)], "rules", (500, 312))
    d.arrow([(660, 160), (660, 90)], "adjudicator", (668, 130), anchor="start")
    d.arrow([(660, 220), (660, 290)], "adjudicator", (668, 258), anchor="start")
    d.arrow([(780, 70), (830, 70), (830, 310), (780, 310)])
    d.arrow([(780, 330), (870, 330), (870, 50), (780, 50)])
    d.text(880, 186, "adjudicator", 12, 400, "#202124", "start", halo=True)
    d.text(880, 202, "corrects", 12, 400, "#202124", "start", halo=True)
    d.save("12-claim-states")


EVENTKIT_NOTE = (
    "outbox, processed_events and failed_events come from eventkit. failed_events is shortened: see failure handling."
)
EVENTKIT_OUTBOX = [
    ("bigint", "id", "PK", ""),
    ("uuid", "event_id", "UK", ""),
    ("text", "topic", "", ""),
    ("text", "key", "", ""),
    ("jsonb", "payload", "", ""),
    ("text", "trace_context", "", ""),
    ("timestamptz", "created_at", "", ""),
    ("timestamptz", "sent_at", "", "null until sent"),
]
EVENTKIT_PROCESSED = [
    ("text", "consumer_group", "PK", ""),
    ("uuid", "event_id", "PK", ""),
    ("timestamptz", "processed_at", "", ""),
]
EVENTKIT_FAILED = [
    ("uuid", "id", "PK", ""),
    ("text", "source", "", "group, topic, partition, offset"),
    ("bytea", "payload", "", "original event"),
    ("text", "error_type", "", ""),
    ("text", "error_message", "", ""),
    ("int", "attempts", "", ""),
    ("text", "status", "", ""),
    ("timestamptz", "next_attempt_at", "", ""),
    ("text", "handled_by", "", ""),
    ("text", "note", "", ""),
]


def claims_database():
    d = Diagram(1090, 1040, "Tables of the claims database")
    claims = d.table(
        20,
        20,
        "claims",
        [
            ("uuid", "id", "PK", ""),
            ("text", "claimant_id", "", ""),
            ("text", "claim_type", "", ""),
            ("text", "provider_name", "", ""),
            ("date", "service_date", "", ""),
            ("bigint", "amount_cents", "", ""),
            ("char", "currency", "", ""),
            ("text", "description", "", ""),
            ("text", "status", "", ""),
            ("uuid", "idempotency_key", "UK", "unique per claimant"),
            ("text", "request_hash", "", ""),
            ("jsonb", "decision", "", "null until decided"),
            ("jsonb", "assessment", "", "copy of the AI result"),
            ("timestamptz", "created_at", "", ""),
            ("timestamptz", "submitted_at", "", ""),
        ],
    )
    d.table(
        585,
        20,
        "documents",
        [
            ("uuid", "id", "PK", ""),
            ("uuid", "claim_id", "FK", ""),
            ("smallint", "position", "", ""),
            ("text", "filename", "", ""),
            ("text", "content_type", "", ""),
            ("bigint", "size_bytes", "", ""),
            ("text", "object_name", "UK", ""),
            ("bigint", "generation", "", "null until submit"),
        ],
    )
    d.table(
        585,
        260,
        "claim_history",
        [
            ("bigint", "id", "PK", ""),
            ("uuid", "claim_id", "FK", ""),
            ("text", "status", "", ""),
            ("text", "actor", "", ""),
            ("text", "note", "", ""),
            ("timestamptz", "at", "", ""),
        ],
    )
    d.table(
        585,
        455,
        "claim_reviews",
        [
            ("uuid", "id", "PK", ""),
            ("uuid", "claim_id", "UK", "one per claim"),
            ("text", "adjudicator_id", "", ""),
            ("text", "previous_outcome", "", ""),
            ("jsonb", "previous_decision", "", "every reason code"),
            ("text", "outcome", "", ""),
            ("bigint", "approved_amount_cents", "", ""),
            ("text", "note", "", ""),
            ("jsonb", "ai_feedback", "", "verdict, corrections"),
            ("timestamptz", "reviewed_at", "", ""),
        ],
    )
    d.table(20, 420, "outbox", EVENTKIT_OUTBOX)
    d.table(20, 650, "processed_events", EVENTKIT_PROCESSED)
    d.table(585, 740, "failed_events", EVENTKIT_FAILED)
    right = claims[0] + claims[2]
    d.link([(right, 50), (585, 50)], "has 1 to 3", (545, 42))
    d.link([(right, 290), (585, 290)], "records", (545, 282))
    d.link([(right - 40, claims[1] + claims[3]), (right - 40, 485), (585, 485)], "checked by", (545, 477))
    d.text(20, 1020, EVENTKIT_NOTE, 12, 400, "#5f6368", "start")
    d.save("13-claims-database")


def admin_tables():
    d = Diagram(1090, 560, "Tables for the admin pages, in the claims database")
    d.table(
        20,
        20,
        "access_changes",
        [
            ("bigint", "id", "PK", ""),
            ("text", "changed_by", "", ""),
            ("text", "user_id", "", ""),
            ("text", "old_role", "", "null for a new user"),
            ("jsonb", "old_claim_types", "", "null for a new user"),
            ("text", "new_role", "", ""),
            ("jsonb", "new_claim_types", "", ""),
            ("text", "status", "", "STARTED, DONE, FAILED"),
            ("timestamptz", "created_at", "", ""),
            ("timestamptz", "completed_at", "", ""),
        ],
    )
    d.table(
        20,
        300,
        "access_ended",
        [("text", "user_id", "PK", ""), ("timestamptz", "ended_at", "", "older sessions are refused")],
    )
    reports = d.table(
        585,
        20,
        "failure_reports",
        [
            ("uuid", "id", "PK", "ID of the failed event"),
            ("text", "consumer_group", "", ""),
            ("text", "source_topic", "", ""),
            ("uuid", "claim_id", "", ""),
            ("text", "status", "", "as in failed_events"),
            ("text", "error_type", "", ""),
            ("text", "error_message", "", ""),
            ("integer", "attempts", "", ""),
            ("timestamptz", "failed_at", "", ""),
            ("timestamptz", "changed_at", "", "newest report wins"),
            ("timestamptz", "next_attempt_at", "", ""),
            ("text", "requested_action", "", "until answered"),
        ],
    )
    d.table(
        585,
        355,
        "failure_history",
        [
            ("bigint", "id", "PK", ""),
            ("uuid", "failure_id", "FK", ""),
            ("text", "event", "", ""),
            ("timestamptz", "at", "", ""),
            ("text", "by", "", ""),
            ("text", "note", "", ""),
            ("text", "error_type", "", ""),
        ],
    )
    bottom = reports[1] + reports[3]
    d.link([(820, bottom), (820, 355)], "records", (855, bottom + 25))
    d.save("26-admin-tables")


def adjudication_database():
    d = Diagram(1090, 760, "Tables of the adjudication database")
    adjudications = d.table(
        20,
        20,
        "adjudications",
        [
            ("uuid", "id", "PK", ""),
            ("uuid", "claim_id", "UK", "one per claim"),
            ("uuid", "source_event_id", "", "of the first event"),
            ("jsonb", "claim", "", "null until submitted arrives"),
            ("timestamptz", "assessment_received_at", "", "null until the AI reports"),
            ("jsonb", "assessment", "", "AI result, never changed"),
            ("text", "assessment_failure", "", "why the AI found nothing"),
            ("text", "model", "", ""),
            ("text", "prompt_version", "", ""),
            ("text", "outcome", "", "null while in progress"),
            ("text[]", "reason_codes", "", ""),
            ("bigint", "approved_amount_cents", "", ""),
            ("timestamptz", "created_at", "", ""),
            ("timestamptz", "decided_at", "", ""),
        ],
    )
    d.table(
        20,
        430,
        "assessment_feedback",
        [
            ("uuid", "review_id", "PK", ""),
            ("uuid", "claim_id", "FK, UK", "one per claim"),
            ("text", "adjudicator_id", "", ""),
            ("text", "previous_outcome", "", ""),
            ("text", "outcome", "", ""),
            ("text", "verdict", "", "null if there was no AI result"),
            ("jsonb", "corrections", "", ""),
            ("text", "comment", "", ""),
            ("timestamptz", "reviewed_at", "", ""),
            ("timestamptz", "received_at", "", ""),
        ],
    )
    d.table(585, 20, "outbox", EVENTKIT_OUTBOX)
    d.table(585, 250, "processed_events", EVENTKIT_PROCESSED)
    d.table(585, 380, "failed_events", EVENTKIT_FAILED)
    x = adjudications[0] + 60
    d.link([(x, adjudications[1] + adjudications[3]), (x, 430)], "judged by", (x + 50, 408))
    d.text(20, 740, EVENTKIT_NOTE, 12, 400, "#5f6368", "start")
    d.save("14-adjudication-database")


def ci_cd():
    """22: how a change reaches Cloud Run (docs/gcp/04-deployment-guide.md 5.5)."""
    d = Diagram(1050, 290, "CI/CD with GitHub Actions")
    xs = [20 + i * 210 for i in range(5)]
    top = [
        ("step", "Pull request"),
        ("step", "Which folder", "changed?"),
        ("step", "That service only", "lint, types, fast", "tests, image build"),
        ("step", "Merge to main"),
        ("service", "Build image", "tag = commit"),
    ]
    bottom = [
        ("data", "Artifact Registry"),
        ("worker", "Cloud Run job", "migrations"),
        ("service", "Deploy with", "no traffic"),
        ("step", "Start check", "by Cloud Run"),
        ("good", "Send traffic"),
    ]
    for x, (kind, *lines) in zip(xs, top, strict=True):
        d.box(x, 30, 170, 80, kind, *lines)
    for x, (kind, *lines) in zip(reversed(xs), bottom, strict=True):
        d.box(x, 160, 170, 80, kind, *lines)
    for x in xs[:-1]:
        d.arrow([(x + 170, 70), (x + 210, 70)])
        d.arrow([(x + 210, 200), (x + 170, 200)])
    d.arrow([(xs[-1] + 85, 110), (xs[-1] + 85, 160)])
    note = "data-uploader stops at Artifact Registry: its virtual machine gets the stored image with the next up."
    d.text(20, 270, note, 12, 400, "#5f6368", "start")
    d.save("22-ci-cd")


def cloud_services():
    """23: every Google Cloud service and its reason (docs/gcp/02-high-level-design.md 3.10)."""
    d = Diagram(1120, 660, "Google Cloud services and why we use them")
    rows = [
        (
            "RUN: our own code",
            [
                (
                    "service",
                    "Cloud Run services",
                    "web, claims-api, AI pre-adjudication",
                    "Grow with requests, drop to zero",
                ),
                ("worker", "Cloud Run worker pools", "claims-worker, adjudicator", "Kafka readers get no requests"),
                ("worker", "Compute Engine", "data-uploader and its database", "One machine with its own disk"),
                ("person", "Artifact Registry", "Our container images", "Each version kept, for rollback"),
            ],
        ),
        (
            "MOVE AND KEEP: events, claims, documents",
            [
                ("event", "Managed Kafka", "Events between the systems", "Replay; independent readers"),
                (
                    "data",
                    "Cloud SQL (PostgreSQL)",
                    "Claims and decisions, two databases",
                    "Data and event saved together",
                ),
                ("data", "Cloud Storage", "Documents, and copies for the AI", "Large files bypass the API"),
                ("data", "BigQuery", "Results of the AI", "Stays after a demo; made for analysis"),
            ],
        ),
        (
            "UNDERSTAND: reading documents",
            [("service", "Gemini on Vertex AI", "Reads invoices, returns facts", "No API key; trial credit covers it")],
        ),
        (
            "PROTECT: who may do what",
            [
                ("person", "Firebase Authentication", "Sign-in of people", "We never handle passwords"),
                ("person", "IAM service accounts", "One identity per service", "Few rights each; no key files"),
                ("person", "Secret Manager", "Database addresses and passwords", "Not in code, not in settings"),
            ],
        ),
        (
            "WATCH: what happens",
            [("person", "Logging, Monitoring, Trace", "Logs, numbers and timing", "One claim ID finds everything")],
        ),
    ]
    places = [(20, 20, 1080), (20, 185, 1080), (20, 515, 530), (20, 350, 1080), (570, 515, 530)]
    for (label, cards), (x, y, w) in zip(rows, places, strict=True):
        d.zone(x, y, w, 145 if y < 500 else 125, label)
        step = (w - 20) / len(cards)
        for n, (kind, title, job, why) in enumerate(cards):
            d.box(x + 20 + n * step, y + 38, step - 20, 88 if y < 500 else 74, kind, title, job, why)
    d.save("23-cloud-services")


def up_and_down():
    """24: what exists before, during and after a demo (docs/gcp/02-high-level-design.md 3.11)."""
    d = Diagram(1120, 584, "What exists before, during and after a demo")
    d.zone(20, 70, 1080, 120, "BASE, made once: costs nothing or a few cents, nothing runs")
    kept = ["Identities and rights", "Image store", "Sign-in settings", "Results of the AI", "Terraform state"]
    for n, title in enumerate(kept):
        d.box(35 + n * 212, 112, 200, 54, "person", title)
    d.zone(290, 220, 540, 294, "DEMO, only between up and down: billed, or holds data", "#d93025", "#fef7f6")
    parts = [
        ("event", "Managed Kafka", "$0.23 per hour"),
        ("data", "2 x Cloud SQL", "$0.02 per hour"),
        ("data", "Documents", "two buckets"),
        ("person", "Secrets", "new passwords"),
        ("worker", "Worker pools", "$0.05 per hour"),
        ("service", "Cloud Run services", "paid by use"),
        ("worker", "Virtual machine", "$0.02 per hour"),
    ]
    for n, (kind, title, note) in enumerate(parts):
        d.box(305 + n % 3 * 173, 262 + n // 3 * 84, 163, 62, kind, title, note)
    d.box(30, 330, 150, 70, "step", "Before", "nothing runs")
    d.box(940, 330, 160, 70, "step", "After", "nothing runs; only the", "AI's results stay")
    d.arrow([(180, 365), (290, 365)], "apply", (232, 352))
    d.text(232, 385, "30 min", 12)
    d.arrow([(830, 365), (940, 365)], "destroy", (882, 352))
    d.text(882, 385, "12 min", 12)
    again = "next demo: apply again, without the old claims"
    d.arrow([(1015, 400), (1015, 549), (105, 549), (105, 400)], again, (560, 541))
    d.text(560, 40, "Two Terraform folders: base (once) and demo (up and down every time)", 14, 700)
    d.save("24-up-and-down")


def systems():
    """00: the four systems and every connection between them (docs/systems/README.md, Connections)."""
    d = Diagram(1240, 760, "The four systems and how they connect")
    d.zone(20, 20, 380, 720, "CLAIMS SYSTEM", "#1a73e8", "#f3f7fe", dash=True)
    d.zone(450, 20, 330, 720, "INTEGRATION", "#8430ce", "#fbf5ff", dash=True)
    d.zone(830, 20, 390, 270, "ADJUDICATION SYSTEM", "#188038", "#f2faf4", dash=True)
    d.zone(830, 330, 390, 410, "AI PRE-ADJUDICATION", "#1a73e8", "#f3f7fe", dash=True)

    d.box(60, 70, 300, 60, "service", "web", "React app for people")
    d.box(60, 180, 300, 60, "service", "claims-api", "public REST API")
    d.box(60, 300, 300, 70, "worker", "claims-worker", "sends the outbox, saves outcomes")
    d.box(60, 440, 140, 60, "data", "claims", "database")
    d.box(220, 440, 140, 60, "data", "documents", "bucket")

    d.box(485, 75, 265, 50, "event", "claim.reviewed.v1")
    d.box(485, 165, 265, 50, "event", "claim.adjudicated.v1")
    d.box(485, 275, 265, 50, "event", "claim.submitted.v1")
    d.box(485, 385, 265, 50, "event", "claim.pre-adjudicated.v1")
    d.box(485, 500, 265, 50, "bad", "claims.dead-letter.v1", "from any consumer")
    d.box(485, 640, 265, 50, "event", "failed-event.*.v1", "8, 9: workers and claims, for the admin page")
    d.text(615, 600, "contracts · eventkit", 13, 700, "#8430ce")
    d.text(615, 620, "no business logic", 12, color="#5f6368")

    d.box(870, 65, 310, 85, "worker", "adjudicator", "rules decide once claim and report are here")
    d.box(1030, 205, 160, 60, "data", "adjudication", "database")
    d.box(870, 380, 310, 60, "worker", "data-uploader", "own database, copies the documents")
    d.box(870, 510, 180, 60, "service", "ai-pre-adjudication", "agent, reports facts")
    d.box(1080, 510, 120, 60, "data", "BigQuery", "every result")
    d.box(870, 640, 140, 60, "external", "Gemini", "or the fake reader")
    d.box(1035, 640, 165, 60, "data", "copies", "own bucket")

    d.arrow([(210, 130), (210, 180)], "REST", (220, 160), 1, "start")
    d.arrow([(360, 350), (430, 350), (430, 300), (485, 300)], "publish", (460, 291), 2)
    d.arrow([(750, 290), (1000, 290), (1000, 150)], "consume", (1010, 185), anchor="start")
    d.arrow([(1000, 290), (1000, 380)], "consume", (1010, 360), anchor="start")
    d.arrow([(870, 405), (750, 405)], "publish", (836, 397), 3)
    d.arrow([(750, 393), (785, 393), (785, 225), (900, 225), (900, 150)], "consume", (850, 217))
    d.arrow([(870, 425), (812, 425), (812, 720), (290, 720), (290, 500)], "copy the exact files", (615, 712), 4)
    d.arrow([(870, 135), (795, 135), (795, 190), (750, 190)], "publish", (812, 168), 5, "start")
    d.arrow([(485, 190), (413, 190), (413, 330), (360, 330)], "consume", (448, 181))
    d.arrow([(360, 312), (396, 312), (396, 100), (485, 100)], "publish", (447, 91), 6)
    d.arrow([(750, 90), (870, 90)], "consume", (810, 82))
    d.arrow([(945, 440), (945, 510)], "claim and copies", (955, 480), anchor="start")
    d.arrow([(1140, 440), (1140, 510)], "rows", (1150, 480), anchor="start")
    d.arrow([(925, 570), (925, 640)])
    d.arrow([(1042, 570), (1042, 605), (1100, 605), (1100, 640)], "read", (1110, 625), anchor="start")
    d.save("00-systems")


def architecture():
    d = Diagram(1240, 890, "Architecture: the numbered path of one claim through Google Cloud")
    d.zone(195, 12, 1030, 866, "GOOGLE CLOUD", "#80868b", "#ffffff", dash=True)
    d.zone(215, 45, 990, 310, "CLAIMS SYSTEM · submit a claim, show the outcome", "#1a73e8", "#f3f7fe")
    d.zone(470, 385, 735, 120, "INTEGRATION · Managed Kafka", "#8430ce", "#fbf5ff")
    d.zone(215, 570, 610, 290, "AI PRE-ADJUDICATION", "#1a73e8", "#f3f7fe")
    d.zone(845, 570, 360, 290, "", "#188038", "#f2faf4")
    d.text(859, 847, "ADJUDICATION SYSTEM · decide", 12, 700, "#188038", "start")

    d.box(15, 85, 115, 245, "person", "Browser", "claimant", "adjudicator", "admin")
    d.box(330, 85, 170, 60, "service", "web", "Cloud Run service")
    d.box(330, 168, 170, 78, "service", "claims-api", "Cloud Run service")
    d.box(330, 270, 170, 60, "data", "Documents", "Cloud Storage")
    d.box(620, 177, 170, 60, "data", "claims database", "Cloud SQL")
    d.box(940, 167, 230, 80, "worker", "claims-worker", "Cloud Run worker pool")
    d.box(500, 440, 210, 50, "event", "claim.submitted.v1")
    d.box(745, 440, 200, 50, "event", "claim.pre-adjudicated.v1")
    d.box(1005, 440, 180, 50, "event", "claim.adjudicated.v1")
    d.box(340, 608, 230, 64, "worker", "data-uploader", "virtual machine, own database")
    d.box(660, 608, 145, 64, "data", "BigQuery", "every AI result")
    d.box(235, 760, 165, 60, "data", "Copies", "own bucket")
    d.box(440, 760, 190, 60, "service", "ai-pre-adjudication", "private Cloud Run service")
    d.box(675, 760, 130, 60, "external", "Gemini", "Google AI model")
    d.box(865, 608, 260, 64, "worker", "adjudicator", "Cloud Run worker pool")
    d.box(900, 760, 190, 60, "data", "adjudication database", "Cloud SQL")

    d.arrow([(130, 115), (330, 115)], "open the app", (232, 107), 1)
    d.arrow([(130, 190), (330, 190)], "create claim", (232, 182), 2)
    d.arrow([(130, 300), (330, 300)], "upload files", (232, 292), 3)
    d.arrow([(130, 226), (330, 226)], "submit", (232, 218), 4)
    d.arrow([(415, 246), (415, 270)], "check files", (425, 263), 5, "start")
    d.arrow([(500, 207), (620, 207)], "save", (560, 195), 6)
    d.arrow([(790, 195), (940, 195)], "read event", (868, 186), 7)
    d.arrow([(975, 247), (975, 370), (692, 370), (692, 440)], "publish", (893, 318), 8, "start")
    d.arrow([(525, 490), (525, 608)], "consume", (440, 535), 9, "start")
    d.arrow([(710, 465), (727, 465), (727, 423), (975, 423), (975, 608)], "keep claim", (985, 548), 9, "start")
    d.arrow([(400, 608), (400, 330)], "copy the exact files", (300, 450), 10)
    d.arrow([(360, 672), (360, 760)], "to its own bucket", (350, 720), anchor="end")
    d.arrow([(535, 672), (535, 760)], "ask for facts", (545, 720), 11, "start")
    d.arrow([(440, 790), (400, 790)])
    d.arrow([(630, 790), (675, 790)])
    d.arrow([], "read the copies, get the facts from Gemini", (535, 845), 12)
    d.arrow([(555, 608), (555, 540), (790, 540), (790, 490)], "publish", (672, 532), 13)
    d.arrow([(570, 640), (660, 640)], "store", (618, 630), 14)
    d.arrow([(880, 490), (880, 608)], "consume", (888, 520), 15, "start")
    d.arrow([(995, 672), (995, 760)], "apply rules, save", (1005, 720), 16, "start")
    d.arrow([(1095, 608), (1095, 490)], "publish", (1105, 548), 17, "start")
    d.arrow([(1095, 440), (1095, 247)], "consume", (1105, 318), 18, "start")
    d.arrow([(940, 225), (790, 225)], "save outcome", (868, 244), 19)
    d.save("01-architecture")


def events():
    d = Diagram(1160, 760, "Kafka topics, producers and consumer groups")
    for x, label, anchor in (
        (105, "PRODUCER", "middle"),
        (355, "TOPIC", "middle"),
        (645, "CONSUMER GROUP", "middle"),
        (785, "WHAT IT DOES", "start"),
    ):
        d.text(x, 24, label, 12, 700, "#5f6368", anchor)
    two = "Keeps the claim, decides when the report is here too"
    rows = [
        ("claims-worker", "claim.submitted.v1", "data-uploader", "1 instance", "Copies the documents, asks the AI"),
        ("", "", "adjudicator", "1 to 3 instances", two),
        ("data-uploader", "claim.pre-adjudicated.v1", "ai-results", "in adjudicator", "Keeps the AI's report, decides"),
        ("adjudicator", "claim.adjudicated.v1", "claims-results", "in claims-worker", "Saves outcome and AI result"),
        ("claims-worker", "claim.reviewed.v1", "ai-feedback", "in adjudicator", "Saves a person's feedback on the AI"),
        (
            "every worker",
            "failed-event.changed.v1",
            "failed-event-list",
            "in claims-worker",
            "Keeps the list for the admin page",
        ),
        (
            "claims-worker",
            "failed-event.action-requested.v1",
            "...-actions",
            "one group in each worker",
            "Replays or discards its own events",
        ),
    ]
    for n, (producer, topic, group, where, purpose) in enumerate(rows):
        y = 45 + n * 90
        d.box(540, y, 210, 60, "worker", group, where)
        d.text(785, y + 35, purpose, 13, anchor="start")
        if not topic:  # a second group for the topic above
            d.arrow([(515, y - 60), (515, y + 30), (540, y + 30)])
            continue
        d.box(20, y, 170, 60, "worker", producer)
        d.box(220, y, 270, 60, "event", topic, "3 partitions")
        d.arrow([(190, y + 30), (220, y + 30)])
        d.arrow([(490, y + 30), (540, y + 30)])
    d.box(20, 685, 170, 50, "worker", "any consumer")
    d.box(220, 685, 270, 50, "bad", "claims.dead-letter.v1")
    d.arrow([(190, 710), (220, 710)])
    d.text(520, 715, "Copies of events that could not be processed, for alerts and people.", 13, anchor="start")
    d.save("04-events")


def security():
    d = Diagram(1200, 610, "Security zones: what is public, what is private")
    d.zone(190, 12, 995, 586, "GOOGLE CLOUD PROJECT", "#80868b", "#ffffff", dash=True)
    d.zone(320, 50, 220, 530, "REACHABLE FROM INTERNET", "#d93025", "#fef7f6")
    d.zone(650, 50, 220, 530, "NO PUBLIC ACCESS", "#188038", "#f2faf4")
    d.zone(985, 50, 185, 160, "PRIVATE NETWORK (VPC)", "#8430ce", "#fbf5ff")
    d.zone(985, 235, 185, 345, "DATA · IAM ONLY", "#f29900", "#fffbf0")
    d.box(15, 90, 115, 330, "person", "Internet")
    d.box(340, 90, 180, 80, "service", "web", "static files only")
    d.box(340, 215, 180, 80, "service", "claims-api", "checks token and owner")
    d.box(340, 340, 180, 80, "data", "Cloud Storage", "documents of claims", "signed URLs only")
    d.box(670, 90, 180, 80, "worker", "claims-worker", "has no URL")
    d.box(670, 215, 180, 80, "worker", "adjudicator", "has no URL")
    d.box(670, 340, 180, 80, "worker", "data-uploader", "virtual machine", "no public address")
    d.box(670, 475, 180, 80, "service", "ai-pre-adjudication", "data-uploader only")
    d.box(1002, 85, 150, 110, "event", "Managed Kafka", "private address")
    d.box(1002, 270, 150, 66, "data", "Cloud SQL", "two databases", "two users")
    d.box(1002, 348, 150, 58, "data", "Secret Manager", "passwords")
    d.box(1002, 418, 150, 58, "data", "BigQuery", "AI results")
    d.box(1002, 500, 150, 62, "data", "Cloud Storage", "copies of documents")
    d.arrow([(130, 130), (340, 130)], "HTTPS", (235, 121))
    d.arrow([(130, 255), (340, 255)], "HTTPS", (235, 230))
    d.text(235, 246, "+ user token", 12)
    d.arrow([(130, 380), (340, 380)], "signed URL", (235, 355))
    d.text(235, 371, "one file, 10 min", 12)
    d.arrow([(850, 120), (1002, 120)], "TLS + identity", (927, 111))
    d.arrow([(850, 245), (915, 245), (915, 150), (1002, 150)], "TLS + identity", (927, 141))
    d.arrow([(850, 365), (950, 365), (950, 180), (1002, 180)])
    d.arrow([(850, 395), (925, 395), (925, 447), (1002, 447)], "add rows only", (927, 465))
    d.arrow([(760, 420), (760, 475)], "ID token", (770, 452), anchor="start")
    d.arrow([(670, 380), (520, 380)], "read only", (595, 371))
    d.arrow([(850, 531), (1002, 531)], "read only", (927, 522))
    d.save("05-security-zones")


def components():
    d = Diagram(1240, 480, "Inside claims-api: modules and who calls whom")
    d.zone(20, 15, 1180, 120, "STARTS THE WORK")
    d.zone(20, 180, 1180, 105, "DOES THE WORK", "#1a73e8", "#f3f7fe")
    d.zone(20, 330, 1180, 130, "TALKS TO THE OUTSIDE", "#f29900", "#fffbf0")
    d.box(40, 48, 525, 70, "service", "routes.py", "REST · process claims-api")
    d.box(605, 48, 335, 70, "worker", "worker.py", "Kafka · process claims-worker")
    d.box(40, 212, 145, 56, "service", "claims.py", "create · submit · list")
    d.box(200, 212, 140, 56, "service", "reviews.py", "staff list · decision")
    d.box(355, 212, 125, 56, "service", "users.py", "users, access")
    d.box(495, 212, 170, 56, "service", "failures.py", "list · replay · discard")
    d.box(680, 212, 125, 56, "service", "results.py", "save outcome")
    d.box(820, 212, 120, 56, "service", "stuck.py", "late claims")
    d.box(1005, 212, 175, 56, "good", "rules.py", "states, limits · no I/O")
    d.box(40, 370, 200, 60, "person", "auth.py", "tokens, permissions")
    d.box(265, 370, 200, 60, "data", "storage.py", "Cloud Storage")
    d.box(490, 370, 200, 60, "person", "firebase.py", "accounts in Firebase")
    d.box(715, 370, 200, 60, "data", "database.py", "Cloud SQL")
    d.box(965, 370, 215, 60, "event", "eventkit", "Kafka, outbox, retries")
    d.arrow([(112, 118), (112, 212)], "call", (122, 162), anchor="start")
    d.arrow([(270, 118), (270, 212)])
    d.arrow([(417, 118), (417, 212)])
    d.arrow([(530, 118), (530, 212)])
    d.arrow([(635, 118), (635, 212)])
    d.arrow([(742, 118), (742, 212)], "call", (752, 162), anchor="start")
    d.arrow([(880, 118), (880, 212)])
    d.arrow([(940, 240), (1005, 240)], "ask", (971, 232))
    d.arrow([(70, 118), (70, 157), (10, 157), (10, 400), (40, 400)], "who?", (28, 308), anchor="start")
    d.arrow([(170, 268), (170, 300), (330, 300), (330, 370)], "sign, check files", (250, 314))
    d.arrow([(417, 268), (417, 308), (590, 308), (590, 370)], "read, change", (505, 322))
    d.arrow([(742, 268), (742, 370)], "load, save", (752, 322), anchor="start")
    d.arrow([(940, 83), (1222, 83), (1222, 400), (1180, 400)], "send, receive", (1080, 75))
    d.save("18-claims-components")


def processing():
    d = Diagram(1040, 815, "Adjudicator: joining the claim and the AI's report")
    x, w = 330, 320
    mid = x + w / 2
    d.box(150, 15, 280, 54, "event", "claim.submitted.v1", "group adjudicator")
    d.box(550, 15, 280, 54, "event", "claim.pre-adjudicated.v1", "group ai-results")
    d.box(x, 115, w, 54, "step", "Does it match the schema?")
    d.box(x, 215, w, 54, "data", "Lock the row of the claim", "made by whichever event comes first")
    d.box(x, 315, w, 54, "step", "Is the claim already decided?")
    d.box(x, 415, w, 54, "data", "Keep what arrived: claim or report")
    d.box(x, 515, w, 66, "step", "Are claim and report both here?", "or: claim here, service date too old")
    d.box(x, 627, w, 50, "worker", "Apply the rules (4.6)")
    d.box(x, 717, w, 50, "data", "Save outcome + event together")
    d.box(780, 717, 230, 50, "good", "Commit Kafka offset", "event is finished")
    d.box(780, 115, 230, 54, "bad", "Copy to dead-letter topic")
    d.arrow([(290, 69), (290, 92), (450, 92), (450, 115)])
    d.arrow([(690, 69), (690, 92), (530, 92), (530, 115)])
    for a, b, label in (
        (169, 215, "yes"),
        (269, 315, ""),
        (369, 415, "no"),
        (469, 515, ""),
        (581, 627, "yes"),
        (677, 717, ""),
    ):
        d.arrow([(mid, a), (mid, b)], label, (mid + 10, (a + b) / 2 + 4), anchor="start")
    d.arrow([(650, 142), (780, 142)], "no", (715, 134))
    d.arrow([(970, 169), (970, 717)])
    d.arrow([(650, 342), (910, 342), (910, 717)], "yes: a late or repeated event", (775, 334))
    d.arrow([(650, 548), (850, 548), (850, 717)], "no: wait for the other event", (750, 540))
    d.arrow([(650, 742), (780, 742)])
    d.zone(20, 203, 650, 580, "ONE SHORT TRANSACTION", "#f29900", "#fffbf0")
    for n, line in enumerate(
        (
            "Two events of one claim can arrive",
            "at the same time. The lock lets one",
            "wait for the other, so the order does",
            "not matter and only one decides.",
            "",
            "The adjudicator never calls the AI.",
            "A report UNAVAILABLE also counts:",
            "the rules then say NEEDS_REVIEW.",
        )
    ):
        d.text(36, 256 + 22 * n, line, 13, color="#3c4043", anchor="start")
    note = "An unexpected error does not block this flow: see failure handling (document 8)."
    d.text(20, 804, note, 12, 400, "#3c4043", "start")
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
    d.box(800, 570, 290, 50, "person", "Person fixes and replays", "admin page or command")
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
        (230, "1. Who is it?", "valid Firebase token", "401", "sign in again"),
        (480, "2. May this role do it?", "role to permission table", "403", "not permitted"),
        (730, "3. May they, to this claim?", "owner; staff: group, not own", "404", "nothing to see"),
    ]
    for n, (x, title, subtitle, code, meaning) in enumerate(checks):
        extra = ["staff: access not ended"] if n == 0 else []
        d.box(x, 60, 200, 70, "step", title, subtitle, *extra)
        d.arrow([(170 if n == 0 else x - 50, 95), (x, 95)], "yes" if n else "", (x - 25, 87))
        d.box(x + 30, 200, 140, 60, "bad", code, meaning)
        d.arrow([(x + 100, 130), (x + 100, 200)], "no", (x + 110, 170), anchor="start")
    d.box(980, 60, 70, 70, "good", "Do it")
    d.arrow([(930, 95), (980, 95)], "yes", (955, 87))
    d.save("21-access-check")


def flow(title, nodes, steps):
    """The workflow of one Google Cloud service: boxes in a grid, numbered arrows, and the steps written below.

    nodes: key -> (column, row, kind, title, subtitles...)
    steps, in order: (from, to, text); from = to means inside one box
    Arrows join neighbouring columns, or neighbouring rows of one column.
    """
    w, h, gap_x, gap_y, left, top = 230, 70, 100, 44, 30, 26
    columns = 1 + max(n[0] for n in nodes.values())
    bottom = top + (1 + max(n[1] for n in nodes.values())) * (h + gap_y) - gap_y + 26
    d = Diagram(left * 2 + columns * w + (columns - 1) * gap_x, int(bottom + 14 + 24 * len(steps)), title)
    place = {key: (left + n[0] * (w + gap_x), top + n[1] * (h + gap_y)) for key, n in nodes.items()}
    for key, (_, _, kind, name, *subtitles) in nodes.items():
        d.box(*place[key], w, h, kind, name, *subtitles)
    pairs = [frozenset(step[:2]) for step in steps]
    for n, (start, end, text) in enumerate(steps):
        (x1, y1), (x2, y2) = place[start], place[end]
        same = [i for i, pair in enumerate(pairs) if pair == pairs[n]]
        shift = (same.index(n) - (len(same) - 1) / 2) * 26  # several arrows between the same two boxes
        if start == end:
            badge = (x1 + w - 4 - 24 * same.index(n), y1)
        elif x1 == x2:
            x, down = x1 + w / 2 + shift * 1.6, y2 > y1
            points = [(x, y1 + h if down else y1), (x, y2 if down else y2 + h)]
            badge = (x, (points[0][1] + points[1][1]) / 2 - (3 if down else -3))
            d.arrow(points)
        else:
            right = x2 > x1
            a, b = (x1 + w, x2) if right else (x1, x2 + w)
            # A box in another row is entered or left nearer to that row, so that arrows do not lie on each other.
            lean = 0 if y1 == y2 else (20 if y2 > y1 else -20)
            ya, yb, middle = y1 + h / 2 + shift + lean, y2 + h / 2 + shift - lean, (a + b) / 2 + shift * 0.6
            d.arrow([(a, ya), (b, yb)] if ya == yb else [(a, ya), (middle, ya), (middle, yb), (b, yb)])
            crowd = [sum(1 for s in steps if key in s[:2] and s[0] != s[1]) for key in (start, end)]
            badge = (
                ((a + b) / 2, ya)
                if ya == yb
                else ((a + middle) / 2, ya)
                if crowd[0] <= crowd[1]
                else ((middle + b) / 2, yb)
            )
        for x, y in (badge, (left + 10, bottom + 14 + 24 * n)):
            d.front.append(f'<circle cx="{x}" cy="{y}" r="10" fill="#202124"/>')
            d.text(x, y + 4, str(n + 1), 11, 700, "#ffffff")
        d.text(left + 28, bottom + 18 + 24 * n, text, 13, anchor="start")
    return d


def service_workflows():
    """27 to 41: one workflow for every Google Cloud service (docs/gcp/07-services-and-workflows.md)."""
    flow(
        "Cloud Run services: a request from the browser",
        {
            "user": (0, 0, "person", "Browser", "claimant, staff, admin"),
            "web": (1, 0, "service", "web", "public service"),
            "api": (1, 1, "service", "claims-api", "public service"),
            "db": (2, 1, "data", "Cloud SQL", "claims"),
            "up": (0, 2, "worker", "data-uploader", "virtual machine"),
            "ai": (1, 2, "service", "ai-pre-adjudication", "private service"),
            "gemini": (2, 2, "external", "Gemini on Vertex AI"),
        },
        [
            ("user", "web", "The browser loads the website. Cloud Run starts an instance if none runs."),
            ("user", "api", "The website calls the API with the token of the signed-in person."),
            ("api", "db", "claims-api checks the token and reads or saves the claim."),
            ("up", "ai", "data-uploader sends a claim to the agent. Everybody else gets 403."),
            ("ai", "gemini", "The agent lets Gemini read the documents and answers with facts."),
        ],
    ).save("27-gcp-cloud-run-services")
    flow(
        "Cloud Run worker pools: reading and sending events all the time",
        {
            "claims": (0, 0, "data", "Cloud SQL: claims", "claims and outbox"),
            "worker": (1, 0, "worker", "claims-worker", "worker pool, 1 instance"),
            "kafka": (2, 0, "event", "Managed Kafka", "events for and from claims-worker"),
            "topics": (2, 1, "event", "Managed Kafka", "the same cluster"),
            "judge": (1, 1, "worker", "adjudicator", "worker pool, 1 instance"),
            "decisions": (0, 1, "data", "Cloud SQL: adjudication", "decisions and outbox"),
        },
        [
            ("claims", "worker", "claims-worker finds the event of a submitted claim in the outbox table."),
            ("worker", "kafka", "It publishes the event."),
            ("topics", "judge", "adjudicator receives the claim, and later the facts of the AI."),
            ("judge", "decisions", "It applies the rules, and saves decision and event together."),
            ("judge", "topics", "It publishes the outcome."),
            ("kafka", "worker", "claims-worker receives the outcome."),
            ("worker", "claims", "It saves the outcome, which the website then shows."),
        ],
    ).save("28-gcp-worker-pools")
    flow(
        "Cloud Run jobs: bringing the tables up to date",
        {
            "start": (0, 0, "person", "up, or a deployment", "Terraform or GitHub"),
            "job": (1, 0, "worker", "Migration job", "claims-api or adjudicator"),
            "secret": (1, 1, "data", "Secret Manager", "database address"),
            "db": (2, 0, "data", "Cloud SQL", "tables of that service"),
            "service": (0, 1, "service", "Service or worker", "new version"),
        },
        [
            ("start", "job", "The job starts with the new image and runs once."),
            ("secret", "job", "It receives the address and password of the database."),
            ("job", "db", "It adds the missing tables and columns (alembic upgrade head), then ends."),
            ("start", "service", "Only after success the new version starts. If the job fails, the old version stays."),
        ],
    ).save("29-gcp-cloud-run-jobs")
    flow(
        "Compute Engine: the virtual machine of data-uploader",
        {
            "kafka": (0, 1, "event", "Managed Kafka"),
            "vm": (1, 1, "worker", "data-uploader", "container on the machine", "no public address"),
            "files": (1, 0, "data", "Cloud Storage", "two buckets"),
            "pg": (1, 2, "data", "PostgreSQL", "container, on its own disk"),
            "ai": (2, 1, "service", "ai-pre-adjudication", "Cloud Run"),
            "bq": (2, 2, "data", "BigQuery"),
        },
        [
            ("kafka", "vm", "data-uploader listens to Kafka and receives each submitted claim."),
            ("vm", "files", "It copies the documents into its own bucket."),
            ("vm", "ai", "It triggers AI pre-adjudication, which runs on Cloud Run and returns facts."),
            ("vm", "pg", "It saves facts and event together in its own PostgreSQL."),
            ("vm", "kafka", "It publishes the facts for the adjudicator."),
            ("vm", "bq", "It adds the result to BigQuery."),
        ],
    ).save("30-gcp-compute-engine")
    flow(
        "Managed Service for Apache Kafka: who writes and who reads",
        {
            "worker": (0, 0, "worker", "claims-worker", "sends for claims-api"),
            "submitted": (1, 0, "event", "claim.submitted.v1"),
            "uploader": (2, 0, "worker", "data-uploader"),
            "judge": (1, 1, "worker", "adjudicator"),
            "facts": (2, 1, "event", "claim.pre-adjudicated.v1"),
            "outcome": (0, 1, "event", "claim.adjudicated.v1"),
            "result": (0, 2, "worker", "claims-worker", "saves outcomes"),
        },
        [
            ("worker", "submitted", "A claim was submitted."),
            ("submitted", "uploader", "data-uploader reads it and lets the AI work."),
            ("submitted", "judge", "The adjudicator reads the same event on its own, keeps the claim and waits."),
            ("uploader", "facts", "The facts of the AI."),
            ("facts", "judge", "The adjudicator now has both and decides."),
            ("judge", "outcome", "The outcome."),
            ("outcome", "result", "claims-worker reads it and updates the claim."),
        ],
    ).save("31-gcp-managed-kafka")
    flow(
        "Cloud SQL for PostgreSQL: claim and event are saved together",
        {
            "api": (0, 0, "service", "claims-api"),
            "claims": (1, 0, "data", "claims-pg", "database claims"),
            "worker": (2, 0, "worker", "claims-worker"),
            "judge": (0, 1, "worker", "adjudicator"),
            "decisions": (1, 1, "data", "adjudication-pg", "database adjudication"),
            "kafka": (2, 1, "event", "Managed Kafka"),
        },
        [
            ("api", "claims", "One transaction saves the claim and its event. Either both are there, or neither."),
            ("claims", "worker", "claims-worker reads events that were not sent yet."),
            ("worker", "kafka", "It publishes them, and marks them as sent."),
            ("judge", "decisions", "The adjudicator does the same with its own database: decision and event together."),
        ],
    ).save("32-gcp-cloud-sql")
    flow(
        "Cloud Storage: the way of a document",
        {
            "api": (0, 0, "service", "claims-api"),
            "user": (0, 1, "person", "Browser", "claimant"),
            "bucket": (1, 1, "data", "Claims bucket", "deleted after 30 days"),
            "up": (2, 1, "worker", "data-uploader"),
            "copies": (2, 0, "data", "Bucket with copies", "deleted after 30 days"),
            "ai": (1, 0, "service", "ai-pre-adjudication"),
        },
        [
            ("api", "user", "claims-api gives the browser a signed address for each file. It works for a short time."),
            ("user", "bucket", "The browser uploads straight into the bucket. The file never passes through the API."),
            ("bucket", "up", "After submit, data-uploader reads exactly the submitted version."),
            ("up", "copies", "It writes a copy into the second bucket."),
            ("copies", "ai", "The agent reads only the copies."),
        ],
    ).save("33-gcp-cloud-storage")
    flow(
        "BigQuery: the results of the AI stay",
        {
            "ai": (0, 0, "service", "ai-pre-adjudication"),
            "up": (1, 0, "worker", "data-uploader", "facts in its own database"),
            "runs": (2, 0, "data", "Table runs", "one row for each reading"),
            "steps": (2, 1, "data", "Table agent_steps", "one row for each step"),
            "view": (3, 0, "data", "View results", "each reading once"),
            "person": (3, 1, "person", "Analyst", "SQL in the console"),
        },
        [
            ("ai", "up", "The agent returns facts and the steps it took."),
            ("up", "runs", "data-uploader adds a row, without claimant, file name or document text."),
            ("up", "steps", "It adds one row for each step of the agent."),
            ("runs", "view", "The view counts a row that was sent twice only once."),
            ("view", "person", "Somebody asks questions with SQL. The data stays after down."),
        ],
    ).save("34-gcp-bigquery")
    flow(
        "Gemini on Vertex AI: reading the documents",
        {
            "up": (0, 0, "worker", "data-uploader"),
            "ai": (1, 0, "service", "ai-pre-adjudication", "LangGraph agent"),
            "gemini": (2, 0, "external", "Gemini 3.5 Flash-Lite", "Vertex AI"),
            "copies": (1, 1, "data", "Bucket with copies"),
            "judge": (0, 1, "worker", "adjudicator", "rules decide"),
        },
        [
            ("up", "ai", "The claim and the places of the copied documents."),
            ("copies", "ai", "The agent loads the documents."),
            ("ai", "gemini", "It sends them with a fixed question, but not what the claimant wrote."),
            ("gemini", "ai", "Gemini returns facts in a fixed form."),
            ("ai", "ai", "Plain code checks the facts and compares them with the claim."),
            ("ai", "up", "Facts go back. The AI never approves or rejects."),
            ("up", "judge", "Through Kafka, the facts reach the adjudicator, whose rules decide."),
        ],
    ).save("35-gcp-gemini")
    flow(
        "Firebase Authentication (Identity Platform): signing in and creating users",
        {
            "auth": (0, 0, "external", "Firebase Authentication", "users, passwords, roles"),
            "user": (0, 1, "person", "Browser", "claimant, staff, admin"),
            "api": (1, 1, "service", "claims-api"),
            "admin": (2, 1, "person", "Admin", "page Users"),
            "same": (1, 0, "external", "Firebase Authentication", "the same users"),
        },
        [
            ("user", "auth", "The person sends email address and password straight to Google."),
            ("auth", "user", "Google answers with a token that is valid for one hour and contains the role."),
            ("user", "api", "Every request to the API carries the token. claims-api checks signature and role."),
            ("admin", "api", "An admin creates a user or changes a role."),
            ("api", "same", "claims-api makes the change in Firebase. These users stay after down."),
        ],
    ).save("36-gcp-firebase-authentication")
    flow(
        "IAM service accounts: each service has only its own rights",
        {
            "service": (0, 0, "service", "A service", "for example ai-pre-adjudication"),
            "account": (1, 0, "person", "Its service account", "sa-ai-pre-adjudication"),
            "iam": (2, 0, "person", "IAM", "list of rights"),
            "good": (3, 0, "good", "Allowed", "read the copies, call Gemini"),
            "bad": (3, 1, "bad", "Refused with 403", "for example the claims database"),
        },
        [
            ("service", "account", "The service runs as its own identity. There is no key file."),
            ("account", "iam", "With every call Google asks: may this identity do this, to this resource?"),
            ("iam", "good", "The right is listed: the call goes through."),
            ("iam", "bad", "It is not listed: the call is refused."),
        ],
    ).save("37-gcp-iam")
    flow(
        "Secret Manager: the way of a database password",
        {
            "tf": (0, 0, "person", "Terraform", "at up"),
            "secret": (1, 0, "data", "Secret Manager", "2 database addresses"),
            "db": (0, 1, "data", "Cloud SQL", "database user"),
            "run": (2, 0, "service", "Cloud Run", "service, worker or job"),
            "sql": (2, 1, "data", "Cloud SQL", "its own database"),
        },
        [
            ("tf", "secret", "Terraform makes a random password for every up and stores it. Nobody sees it."),
            ("tf", "db", "The database user gets the same password."),
            ("secret", "run", "At the start, Cloud Run gives the address to the service that may read it."),
            ("run", "sql", "The service connects to its database."),
        ],
    ).save("38-gcp-secret-manager")
    flow(
        "Artifact Registry: the way of an image",
        {
            "github": (0, 0, "person", "GitHub Actions", "after the checks"),
            "store": (1, 0, "data", "Artifact Registry", "image store claims"),
            "run": (2, 0, "service", "Cloud Run", "services, workers, jobs"),
            "vm": (2, 1, "worker", "Virtual machine", "data-uploader"),
            "rule": (1, 1, "step", "Clean-up rule", "keeps the newest 5"),
        },
        [
            (
                "github",
                "store",
                "GitHub builds the image and stores it under its commit. The newest is also called main.",
            ),
            ("store", "run", "A deployment, or up, starts this image."),
            ("store", "vm", "Only up gives the machine a new image."),
            ("rule", "store", "Older images of each service are deleted."),
        ],
    ).save("39-gcp-artifact-registry")
    flow(
        "Workload Identity Federation: GitHub deploys without a key",
        {
            "github": (0, 0, "person", "GitHub Actions", "deploy.yml on main"),
            "wif": (1, 0, "person", "Workload Identity", "Federation", "pool github"),
            "sa": (2, 0, "person", "sa-deployer", "service account"),
            "store": (3, 0, "data", "Artifact Registry", "store the image"),
            "run": (3, 1, "service", "Cloud Run", "start the new version"),
        },
        [
            ("github", "wif", "GitHub shows a signed token: which repository, which branch, which event."),
            ("wif", "sa", "Only our repository on main may act as sa-deployer, for a short time."),
            ("sa", "store", "It stores the image."),
            ("sa", "run", "It updates tables and starts the new version. It can create or delete no service."),
        ],
    ).save("40-gcp-workload-identity-federation")
    flow(
        "Cloud Logging, Monitoring and Trace: following one claim",
        {
            "run": (0, 0, "service", "Cloud Run", "services and workers"),
            "vm": (2, 0, "worker", "Virtual machine", "data-uploader"),
            "logs": (1, 0, "data", "Cloud Logging", "lines with claim_id"),
            "metrics": (0, 1, "data", "Monitoring and Trace", "numbers and timing"),
            "person": (1, 1, "person", "Operator", "searches in the console"),
        },
        [
            (
                "run",
                "logs",
                "Every service writes one line for each step, with the claim ID and without personal data.",
            ),
            ("vm", "logs", "The machine sends the lines of its containers too."),
            ("run", "metrics", "Google measures requests, instances and time by itself."),
            ("logs", "person", "One search for a claim ID shows its way through all services."),
            ("metrics", "person", "Charts show load and slow steps."),
        ],
    ).save("41-gcp-observability")


def local_network():
    """42: every connection on one computer (docs/shared/06-networking.md 9.2)."""
    d = Diagram(1240, 660, "Local network: one Docker network, reached through ports of this computer")
    network = "DOCKER NETWORK claims-platform_default: containers find each other by name"
    d.zone(290, 20, 930, 620, network, "#1a73e8", "#f3f7fe")
    d.box(30, 70, 140, 450, "person", "Browser", "on this computer", "uses 127.0.0.1")
    d.box(330, 70, 200, 70, "service", "web", ":8080")
    d.box(330, 170, 200, 70, "external", "auth-emulator", ":9099")
    d.box(330, 270, 200, 70, "service", "claims-api", ":8080")
    d.box(330, 440, 200, 70, "external", "storage-emulator", ":4443")
    d.box(650, 170, 200, 70, "worker", "claims-worker", "opens no port")
    d.box(650, 270, 200, 80, "worker", "adjudicator", "opens no port")
    d.box(650, 400, 200, 90, "worker", "data-uploader", "opens no port")
    d.box(650, 560, 200, 65, "service", "ai-pre-adjudication", ":8080")
    d.box(980, 70, 210, 80, "data", "postgres", ":5432", "claims, adjudication")
    d.box(980, 200, 210, 100, "event", "kafka", ":19092", "no encryption, no sign-in")
    d.box(980, 435, 210, 62, "data", "data-uploader-postgres", ":5432")
    d.box(980, 540, 210, 62, "external", "bigquery-emulator", ":9050")
    for y, port in ((105, "5173"), (205, "9099"), (305, "8080"), (475, "4443")):
        d.arrow([(170, y), (330, y)], f":{port}", (230, y - 8))
    d.arrow([(430, 270), (430, 240)])
    d.arrow([(430, 340), (430, 440)], "look at files", (440, 395), anchor="start")
    d.arrow([(530, 290), (590, 290), (590, 95), (980, 95)], "SQL", (750, 87))
    d.arrow([(850, 185), (900, 185), (900, 115), (980, 115)])
    d.arrow([(850, 325), (925, 325), (925, 135), (980, 135)], "SQL", (886, 341))
    d.arrow([(850, 220), (980, 220)])
    d.arrow([(850, 285), (980, 285)], "Kafka", (886, 277))
    d.arrow([(850, 412), (1085, 412), (1085, 300)], "Kafka", (1000, 404))
    d.arrow([(850, 460), (980, 460)], "SQL", (915, 452))
    d.arrow([(850, 480), (915, 480), (915, 571), (980, 571)], "rows", (948, 563))
    d.arrow([(650, 460), (530, 460)], "copy files", (590, 452))
    d.arrow([(750, 490), (750, 560)], "HTTP", (760, 530), anchor="start")
    d.arrow([(650, 592), (430, 592), (430, 510)], "read copies", (540, 584))
    d.save("42-local-network")


def cloud_network():
    """43: every connection on Google Cloud (docs/shared/06-networking.md 9.3)."""
    d = Diagram(1260, 830, "Google Cloud network: what is public, what is inside the VPC")
    d.zone(210, 20, 1035, 760, "GOOGLE CLOUD", "#80868b", "#ffffff", dash=True)
    d.zone(300, 55, 250, 490, "PUBLIC ADDRESS", "#d93025", "#fef7f6")
    d.zone(625, 180, 250, 190, "WORKER POOLS: NO ADDRESS", "#188038", "#f2faf4")
    d.zone(625, 395, 600, 145, "VPC NETWORK default: private addresses only", "#8430ce", "#fbf5ff")
    d.box(20, 90, 140, 430, "person", "Browser", "on the internet")
    d.box(325, 90, 200, 70, "service", "web", "Cloud Run")
    d.box(325, 190, 200, 70, "person", "Firebase", "Authentication")
    d.box(325, 290, 200, 80, "service", "claims-api", "Cloud Run", "checks the user token")
    d.box(325, 440, 200, 85, "data", "Cloud Storage", "documents, copies", "no public files")
    d.box(650, 212, 200, 65, "worker", "claims-worker")
    d.box(650, 290, 200, 70, "worker", "adjudicator")
    d.box(650, 430, 200, 95, "worker", "data-uploader-vm", "10.20.0.10, own subnet", "with its own PostgreSQL")
    d.box(
        980,
        200,
        220,
        150,
        "data",
        "Cloud SQL",
        "claims-pg, adjudication-pg",
        "address closed to networks;",
        "only the connector gets in",
    )
    d.box(980, 430, 220, 95, "event", "Managed Kafka", ":9092", "subnet default")
    d.box(
        650, 610, 200, 80, "service", "ai-pre-adjudication", "Cloud Run, public address,", "only data-uploader may call"
    )
    d.box(980, 610, 220, 60, "data", "BigQuery")
    d.box(980, 700, 220, 60, "external", "Gemini on Vertex AI")
    for y, label in ((125, "HTTPS"), (225, "sign-in"), (330, "HTTPS + token"), (480, "signed URL")):
        d.arrow([(160, y), (325, y)], label, (255, y - 9))
    d.arrow([(425, 290), (425, 260)])
    d.arrow([(425, 370), (425, 440)], "check files", (435, 410), anchor="start")
    d.arrow([(525, 310), (590, 310), (590, 125), (1090, 125), (1090, 200)], "Cloud SQL connector", (760, 117))
    d.arrow([(850, 225), (980, 225)], "connector", (930, 217))
    d.arrow([(850, 310), (980, 310)], "connector", (930, 302))
    d.arrow([(850, 260), (935, 260), (935, 450), (980, 450)])
    d.arrow([(850, 345), (905, 345), (905, 475), (980, 475)], "TLS + identity", (945, 386))
    d.arrow([(850, 502), (980, 502)], "TLS + identity", (915, 519))
    d.arrow([(650, 485), (525, 485)], "copy files", (588, 477))
    d.arrow([(750, 525), (750, 610)], "HTTPS + ID token", (740, 575), anchor="end")
    d.arrow([(820, 525), (820, 570), (1090, 570), (1090, 610)], "rows, HTTPS", (960, 562))
    d.arrow([(650, 650), (425, 650), (425, 525)], "read copies", (540, 642))
    d.arrow([(850, 660), (915, 660), (915, 730), (980, 730)], "if chosen", (946, 722))
    note = (
        "The machine reaches only Google's services, through Private Google Access, and nothing else on the internet."
    )
    d.text(730, 806, note, 13)
    d.save("43-cloud-network")


def pipeline_network():
    """44: what the CI/CD pipeline connects to (docs/shared/06-networking.md 9.5)."""
    d = Diagram(1240, 640, "CI/CD network: GitHub reaches the image store and Cloud Run, and nothing else of ours")
    d.zone(215, 20, 340, 420, "GITHUB, on the internet", "#5f6368", "#f8f9fa")
    d.zone(640, 20, 580, 560, "GOOGLE CLOUD", "#80868b", "#ffffff", dash=True)
    d.box(20, 70, 140, 70, "person", "Your computer", "git push")
    d.box(20, 500, 140, 70, "person", "Your computer", "terraform apply")
    d.box(245, 70, 280, 70, "step", "Repository", "main")
    d.box(245, 185, 280, 70, "step", "check.yml", "no sign-in to Google")
    d.box(
        245,
        310,
        280,
        105,
        "service",
        "deploy.yml",
        "builds the image on a GitHub machine,",
        "then signs in for a short time",
    )
    d.box(245, 490, 280, 60, "external", "Public package stores", "Docker Hub, PyPI, npm")
    d.box(670, 70, 220, 80, "person", "Workload Identity", "Federation", "only our repository, only main")
    d.box(980, 70, 210, 80, "person", "sa-deployer", "may store images and", "change versions")
    d.box(670, 290, 220, 80, "data", "Artifact Registry", "images")
    d.box(980, 290, 210, 80, "service", "Cloud Run", "services, workers,", "migration jobs")
    d.box(670, 465, 220, 80, "worker", "data-uploader-vm", "new image only with", "the next up")
    d.box(980, 465, 210, 80, "data", "Cloud SQL", "tables are updated by the", "job, never by GitHub")
    d.arrow([(160, 105), (245, 105)], "HTTPS", (188, 97))
    d.arrow([(385, 140), (385, 185)])
    d.arrow([(385, 255), (385, 310)], "if it passed", (395, 287), anchor="start")
    d.arrow([(385, 415), (385, 490)], "download, before the sign-in", (395, 463), anchor="start")
    d.arrow([(525, 330), (595, 330), (595, 110), (670, 110)], "GitHub's token", (596, 220), 1)
    d.arrow([(890, 110), (980, 110)], "acts as", (935, 102))
    d.arrow([(525, 348), (670, 348)], "push image", (600, 372), 2)
    d.arrow([(525, 398), (1050, 398), (1050, 370)], "change the version", (930, 416), 3)
    d.arrow([(890, 330), (980, 330)], "fetch", (935, 322))
    d.arrow([(780, 370), (780, 465)], "fetch", (790, 445), anchor="start")
    d.arrow([(1130, 370), (1130, 465)], "job", (1140, 430), anchor="start")
    d.arrow([(160, 562), (640, 562)], "HTTPS: creates and deletes everything, with your own sign-in", (400, 580))
    d.text(620, 620, "GitHub cannot reach Kafka, the databases, the documents or the virtual machine.", 13)
    d.save("44-pipeline-network")


if __name__ == "__main__":
    for draw in (
        systems,
        architecture,
        context,
        journey,
        submit,
        outbox,
        states,
        claims_database,
        admin_tables,
        adjudication_database,
        assessment,
        pre_adjudication,
        review,
        ci_cd,
        cloud_services,
        up_and_down,
        events,
        security,
        components,
        processing,
        rules,
        failures,
        access,
        service_workflows,
        local_network,
        cloud_network,
        pipeline_network,
    ):
        draw()
