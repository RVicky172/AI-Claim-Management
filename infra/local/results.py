"""Show what the AI found, from the local BigQuery stand-in. Reads only. Start the platform first.

python infra/local/results.py              the 20 newest runs
python infra/local/results.py CLAIM_ID     one claim: facts, comparison and the steps of the agent
"""

import json
import sys
import urllib.error
import urllib.request
import uuid
from datetime import UTC, datetime

URL = "http://127.0.0.1:9050/bigquery/v2/projects/demo-claims/queries"


def query(sql: str) -> list[dict]:
    body = json.dumps({"query": sql, "useLegacySql": False}).encode()
    request = urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=20) as response:
        answer = json.load(response)
    fields = answer.get("schema", {}).get("fields", [])
    return [record(fields, row) for row in answer.get("rows", [])]


def record(fields: list[dict], row: dict) -> dict:
    return {field["name"]: value(field, cell["v"]) for field, cell in zip(fields, row["f"], strict=True)}


def value(field: dict, cell: object) -> object:
    if field.get("mode") == "REPEATED":
        return [value({**field, "mode": "NULLABLE"}, item["v"]) for item in cell or []]
    if field["type"] in ("RECORD", "STRUCT") and cell is not None:
        return record(field["fields"], cell)
    if field["type"] == "TIMESTAMP" and cell is not None:
        return datetime.fromtimestamp(float(cell), UTC).isoformat(timespec="milliseconds")
    return cell


def newest() -> None:
    columns = "claim_id, claim_type, status, failure_code, provider_name, invoice_total_cents, confidence, model"
    rows = query(f"SELECT {columns} FROM pre_adjudication.results ORDER BY completed_at DESC LIMIT 20")
    if not rows:
        print("No results yet. Submit a claim first.")
    for row in rows:
        print("  ".join(str(cell) if cell is not None else "-" for cell in row.values()))


def one(claim_id: str) -> int:
    where = f"WHERE claim_id = '{uuid.UUID(claim_id)}'"  # refuses everything that is not an ID
    runs = query(f"SELECT * FROM pre_adjudication.results {where}")
    if not runs:
        print("No result for this claim.")
        return 1
    steps = query(f"SELECT DISTINCT * FROM pre_adjudication.agent_steps {where} ORDER BY position")
    print(json.dumps({**runs[0], "agent_steps": steps}, indent=2, ensure_ascii=False))
    return 0


def main(arguments: list[str]) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if len(arguments) > 1 or arguments[:1] in (["-h"], ["--help"]):
        print(__doc__)
        return 2
    try:
        if arguments:
            return one(arguments[0])
        newest()
    except ValueError:
        print("A claim ID looks like 7b1c2f9e-4f5d-4c43-8f0a-0c6a0c1d2e3f.")
        return 2
    except urllib.error.HTTPError as error:
        print(f"The BigQuery stand-in refused the question: HTTP {error.code}")
        return 1
    except OSError:
        print("The BigQuery stand-in does not answer. Start the platform: docker compose up --build --wait")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
