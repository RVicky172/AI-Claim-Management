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
            ("frame", "STAGE 2 · Adjudicate (in the background)", "stage"),
            ("msg", "W", "K", "claim.submitted.v1"),
            ("msg", "K", "J", "Deliver event"),
            ("msg", "J", "I", "Assess documents"),
            ("reply", "I", "J", "Facts"),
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
            ("J", "adjudicator", "worker"),
            ("R", "Cloud Run IAM", "step"),
            ("I", "ai-pre-adjudication", "service"),
            ("G", "Cloud Storage", "data"),
            ("M", "Gemini", "external"),
        ],
        [
            ("msg", "J", "R", "POST /v1/assessments + ID token"),
            ("self", "R", "Is the caller the adjudicator?"),
            ("msg", "R", "I", "Forward request"),
            ("self", "I", "Is every URI in our bucket?"),
            ("frame", "loop: each document", "loop"),
            ("msg", "I", "G", "Download the exact generation"),
            ("reply", "G", "I", "File bytes"),
            ("end",),
            ("msg", "I", "M", "Prompt + files + output schema"),
            ("reply", "M", "I", "Structured answer"),
            ("frame", "if the answer fits the schema", "alt"),
            ("reply", "I", "J", "200 facts"),
            ("else", "else, still invalid after one retry"),
            ("reply", "I", "J", "503, caller retries later"),
            ("end",),
        ],
        gap=230,
        right=110,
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
            ("frame", "The AI result is stored twice: the original, and a copy for staff", "stage"),
            ("msg", "S", "SD", "Save AI result + outcome (original, never changed)"),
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


def adjudication_database():
    d = Diagram(1090, 690, "Tables of the adjudication database")
    adjudications = d.table(
        20,
        20,
        "adjudications",
        [
            ("uuid", "id", "PK", ""),
            ("uuid", "claim_id", "UK", "one per claim"),
            ("uuid", "source_event_id", "", ""),
            ("jsonb", "assessment", "", "AI result, never changed"),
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
        360,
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
    d.link([(x, adjudications[1] + adjudications[3]), (x, 360)], "judged by", (x + 50, 335))
    d.text(20, 670, EVENTKIT_NOTE, 12, 400, "#5f6368", "start")
    d.save("14-adjudication-database")


def ci_cd():
    """22: how a change reaches Cloud Run (docs/gcp/04-deployment-guide.md 5.5)."""
    d = Diagram(1050, 260, "CI/CD with GitHub Actions")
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
        ("step", "Smoke test"),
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
                ("data", "Cloud Storage", "Uploaded documents", "Large files bypass the API"),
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
    d = Diagram(1120, 500, "What exists before, during and after a demo")
    d.zone(20, 70, 1080, 120, "BASE, made once: costs nothing or a few cents, nothing runs")
    kept = ["Identities and rights", "Image store", "Sign-in settings", "Terraform state"]
    for n, title in enumerate(kept):
        d.box(40 + n * 265, 112, 245, 54, "person", title)
    d.zone(290, 220, 540, 210, "DEMO, only between up and down: billed, or holds data", "#d93025", "#fef7f6")
    parts = [
        ("event", "Managed Kafka", "$0.23 per hour"),
        ("data", "2 x Cloud SQL", "$0.02 per hour"),
        ("data", "Documents", "bucket with files"),
        ("person", "Secrets", "new passwords"),
        ("worker", "Worker pools", "from feature 031"),
        ("service", "Cloud Run services", "from feature 031"),
    ]
    for n, (kind, title, note) in enumerate(parts):
        d.box(305 + n % 3 * 173, 262 + n // 3 * 84, 163, 62, kind, title, note)
    d.box(30, 290, 150, 70, "step", "Before", "nothing runs")
    d.box(940, 290, 150, 70, "step", "After", "nothing runs,", "all data deleted")
    d.arrow([(180, 325), (290, 325)], "apply", (232, 312))
    d.text(232, 345, "30 min", 12)
    d.arrow([(830, 325), (940, 325)], "destroy", (882, 312))
    d.text(882, 345, "8 min", 12)
    d.arrow(
        [(1015, 360), (1015, 465), (105, 465), (105, 360)], "next demo: apply again, with an empty system", (560, 457)
    )
    d.text(560, 40, "Two Terraform folders: base (once) and demo (up and down every time)", 14, 700)
    d.save("24-up-and-down")


def systems():
    """00: the four systems and every connection between them (docs/systems/README.md, Connections)."""
    d = Diagram(1240, 640, "The four systems and how they connect")
    d.zone(20, 20, 380, 600, "CLAIMS SYSTEM", "#1a73e8", "#f3f7fe", dash=True)
    d.zone(450, 20, 330, 600, "INTEGRATION", "#8430ce", "#fbf5ff", dash=True)
    d.zone(830, 20, 390, 330, "ADJUDICATION SYSTEM", "#188038", "#f2faf4", dash=True)
    d.zone(830, 380, 390, 240, "AI PRE-ADJUDICATION", "#1a73e8", "#f3f7fe", dash=True)

    d.box(60, 70, 300, 60, "service", "web", "React app for people")
    d.box(60, 180, 300, 60, "service", "claims-api", "public REST API")
    d.box(60, 300, 300, 70, "worker", "claims-worker", "sends the outbox, saves outcomes")
    d.box(60, 420, 140, 60, "data", "claims", "database")
    d.box(220, 420, 140, 60, "data", "documents", "bucket")

    d.box(480, 90, 270, 50, "event", "claim.submitted.v1")
    d.box(480, 210, 270, 50, "event", "claim.adjudicated.v1")
    d.box(480, 330, 270, 50, "event", "claim.reviewed.v1")
    d.box(480, 450, 270, 50, "bad", "claims.dead-letter.v1", "from any consumer")
    d.text(615, 545, "contracts · eventkit", 13, 700, "#8430ce")
    d.text(615, 565, "no business logic", 12, color="#5f6368")

    d.box(870, 90, 310, 70, "worker", "adjudicator", "rules decide; groups adjudicator, ai-feedback")
    d.box(870, 230, 200, 60, "data", "adjudication", "database")
    d.box(870, 430, 310, 60, "service", "ai-pre-adjudication", "private REST, reports facts")
    d.box(870, 530, 310, 60, "external", "Gemini", "or the fake reader locally")

    d.arrow([(210, 130), (210, 180)], "REST", (220, 160), 1, "start")
    d.arrow([(360, 310), (410, 310), (410, 115), (480, 115)], "publish", (420, 165), 2, "start")
    d.arrow([(750, 115), (870, 115)], "consume", (810, 107))
    d.arrow([(1130, 160), (1130, 430)], "ask for facts", (1068, 395), 3)
    d.arrow([(1025, 490), (1025, 530)])
    d.arrow([(870, 480), (820, 480), (820, 595), (290, 595), (290, 480)], "read the exact files", (555, 587), 4)
    d.arrow([(870, 135), (790, 135), (790, 235), (750, 235)], "publish", (800, 190), 5, "start")
    d.arrow([(480, 235), (440, 235), (440, 345), (360, 345)], "consume", (450, 290), None, "start")
    d.arrow([(360, 360), (480, 360)], "publish", (435, 385), 6)
    d.arrow([(750, 355), (820, 355), (820, 155), (870, 155)], "consume", (830, 300), None, "start")
    d.save("00-systems")


def architecture():
    d = Diagram(1240, 790, "Architecture: the numbered path of one claim through Google Cloud")
    d.zone(195, 12, 1030, 766, "GOOGLE CLOUD", "#80868b", "#ffffff", dash=True)
    d.zone(215, 45, 990, 310, "CLAIMS SYSTEM · submit a claim, show the outcome", "#1a73e8", "#f3f7fe")
    d.zone(795, 385, 410, 110, "INTEGRATION · Managed Kafka", "#8430ce", "#fbf5ff")
    d.zone(215, 530, 520, 125, "AI PRE-ADJUDICATION · read the documents", "#1a73e8", "#f3f7fe")
    d.zone(795, 530, 410, 225, "ADJUDICATION SYSTEM · decide", "#188038", "#f2faf4")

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
    d.box(40, 212, 150, 56, "service", "claims.py", "create · submit · list")
    d.box(205, 212, 150, 56, "service", "reviews.py", "staff list · decision")
    d.box(370, 212, 130, 56, "service", "results.py", "save outcome")
    d.box(515, 212, 125, 56, "service", "stuck.py", "late claims")
    d.box(740, 212, 220, 56, "good", "rules.py", "states, limits · no I/O")
    d.box(40, 370, 200, 60, "person", "auth.py", "Firebase, permissions")
    d.box(270, 370, 200, 60, "data", "storage.py", "Cloud Storage")
    d.box(500, 370, 200, 60, "data", "database.py", "Cloud SQL")
    d.box(740, 370, 220, 60, "event", "eventkit", "Kafka, outbox, retries")
    d.arrow([(115, 118), (115, 212)], "call", (125, 162), anchor="start")
    d.arrow([(260, 118), (260, 212)])
    d.arrow([(435, 118), (435, 212)], "call", (445, 162), anchor="start")
    d.arrow([(577, 118), (577, 212)])
    d.arrow([(640, 240), (740, 240)], "ask", (690, 232))
    d.arrow([(70, 118), (70, 157), (10, 157), (10, 400), (40, 400)], "who?", (28, 308), anchor="start")
    d.arrow([(170, 268), (170, 300), (330, 300), (330, 370)], "sign, check files", (250, 314))
    d.arrow([(600, 268), (600, 370)], "load, save", (610, 322), anchor="start")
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
        (730, "3. May they, to this claim?", "owner; staff: group, not own", "404", "nothing to see"),
    ]
    for n, (x, title, subtitle, code, meaning) in enumerate(checks):
        d.box(x, 60, 200, 70, "step", title, subtitle)
        d.arrow([(170 if n == 0 else x - 50, 95), (x, 95)], "yes" if n else "", (x - 25, 87))
        d.box(x + 30, 200, 140, 60, "bad", code, meaning)
        d.arrow([(x + 100, 130), (x + 100, 200)], "no", (x + 110, 170), anchor="start")
    d.box(980, 60, 70, 70, "good", "Do it")
    d.arrow([(930, 95), (980, 95)], "yes", (955, 87))
    d.save("21-access-check")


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
        adjudication_database,
        assessment,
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
    ):
        draw()
