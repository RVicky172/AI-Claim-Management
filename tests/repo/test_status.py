"""Feature 030 AC-17: `infra/status.py` tells what runs and costs money, reads only, and never guesses."""

import importlib.util
import sys
import time

import pytest

KAFKA = [{"name": "projects/p/locations/us-central1/clusters/claims-kafka", "createTime": "2026-12-22T08:00:00Z"}]
SQL = [
    {"name": "claims-pg", "createTime": "2026-12-22T08:01:00Z", "state": "RUNNABLE"},
    {"name": "adjudication-pg", "createTime": "2026-12-22T08:01:00Z", "state": "RUNNABLE"},
]

MACHINE = [
    {
        "name": "data-uploader-vm",
        "creationTimestamp": "2026-12-22T01:02:00.000-07:00",
        "status": "RUNNING",
        "metadata": {"items": [{"key": "enable-oslogin", "value": "TRUE"}]},  # its settings, not its name
    }
]
DISKS = [
    {"name": name, "creationTimestamp": "2026-12-22T01:02:00.000-07:00", "sizeGb": "10", "status": "READY"}
    for name in ("data-uploader-vm", "data-uploader-database")
]


@pytest.fixture(scope="module")
def status(root):
    spec = importlib.util.spec_from_file_location("status", root / "infra/status.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["status"] = module
    spec.loader.exec_module(module)
    return module


def gcloud(status, answers, calls=None):
    """A stand-in: answers by the first words of the command, and an empty list for everything else."""

    def ask(arguments):
        if calls is not None:
            calls.append(arguments)
        for words, answer in answers.items():
            if " ".join(arguments).startswith(words):
                if answer is None:
                    raise status.Unknown("PERMISSION_DENIED")
                return answer
        return []

    return ask


def test_nothing_runs(status):
    lines, code = status.report(gcloud(status, {}))
    assert code == 0
    assert lines[0] == "Nothing is running."


def test_kafka_comes_first_with_its_age_and_cost(status):
    lines, code = status.report(gcloud(status, {"managed-kafka": KAFKA, "sql": SQL}))
    text = "\n".join(lines)
    assert code == 3
    assert lines[0].startswith("KAFKA IS ON: claims-kafka, since 2026-12-22T08:00:00Z")
    assert "claims-pg" in text and "adjudication-pg" in text
    assert "about $0.25 per hour" in text
    assert "terraform -chdir=infra/terraform/demo destroy" in text


def test_a_cluster_terraform_does_not_know_is_shown_too(status):
    extra = [{"name": "projects/p/locations/us-central1/clusters/forgotten", "createTime": "2026-12-01T00:00:00Z"}]
    lines, code = status.report(gcloud(status, {"managed-kafka": KAFKA + extra}))
    assert code == 3
    assert any("forgotten" in line for line in lines)
    assert "about $0.46 per hour" in "\n".join(lines)


def test_what_cannot_be_read_is_never_reported_as_off(status):
    lines, code = status.report(gcloud(status, {"managed-kafka": None}))
    assert code == 1
    assert lines[0] == "COULD NOT READ Kafka: PERMISSION_DENIED"
    assert "Nothing is running" not in "\n".join(lines)


def test_running_and_unreadable_together(status):
    lines, code = status.report(gcloud(status, {"managed-kafka": KAFKA, "sql": None}))
    assert code == 1
    assert lines[0].startswith("KAFKA IS ON")
    assert "at least" in "\n".join(lines)


def test_a_complete_platform_counts_its_workers(status):
    def named(*names):
        return [{"metadata": {"name": name, "creationTimestamp": "2026-12-22T09:00:00Z"}} for name in names]

    answers = {
        "managed-kafka": KAFKA,
        "sql": SQL,
        "run worker-pools": named("claims-worker", "adjudicator"),
        "run services": named("web", "claims-api", "ai-pre-adjudication"),
        "compute instances": MACHINE,
        "compute disks": DISKS,
        "run jobs": named("claims-api-migrations", "adjudicator-migrations"),
    }
    lines, code = status.report(gcloud(status, answers))
    text = "\n".join(lines)
    assert code == 3
    assert [name for name in ("web", "claims-api", "claims-worker", "adjudicator-migrations") if name not in text] == []
    assert "about $0.32 per hour" in text


def test_a_stopped_database_is_still_listed(status):
    stopped = [{"name": "claims-pg", "createTime": "2026-12-22T08:01:00Z", "state": "STOPPED"}]
    lines, code = status.report(gcloud(status, {"sql": stopped}))
    assert code == 3
    assert any("claims-pg" in line and "STOPPED" in line for line in lines)


def test_the_virtual_machine_and_its_disks_are_counted(status):
    stopped = [{**MACHINE[0], "status": "TERMINATED"}]
    lines, code = status.report(gcloud(status, {"compute instances": stopped, "compute disks": DISKS}))
    assert code == 3
    assert lines[0].startswith("Virtual machine: data-uploader-vm, since 2026-12-22") and "TERMINATED" in lines[0]
    assert any(line.startswith("Disk: data-uploader-database") for line in lines)
    assert "about $0.02 per hour" in lines[-1]


def test_a_forgotten_large_disk_costs_what_its_size_says(status):
    disk = [{"name": "forgotten", "creationTimestamp": "2026-12-01T00:00:00Z", "sizeGb": "1000"}]
    lines, _ = status.report(gcloud(status, {"compute disks": disk}))
    assert "about $0.14 per hour" in lines[-1]


def test_cloud_run_parts_and_leftover_data(status):
    pool = {"metadata": {"name": "adjudicator", "creationTimestamp": "2026-12-22T09:00:00Z"}}
    answers = {
        "run worker-pools": [pool],
        "secrets": [{"name": "projects/1/secrets/claims-database-url"}, {"name": "projects/1/secrets/other"}],
        "storage": [{"name": f"p-{n}"} for n in ("claims-documents", "data-uploader-documents", "terraform-state")],
    }
    lines, code = status.report(gcloud(status, answers))
    text = "\n".join(lines)
    assert code == 3
    assert "adjudicator" in text and "claims-database-url" in text and "p-claims-documents" in text
    assert "p-data-uploader-documents" in text
    assert "terraform-state" not in text and "other" not in text  # the base stays, and foreign secrets are not ours


def test_it_only_reads(status):
    calls = []
    status.report(gcloud(status, {}, calls))
    assert len(calls) == 9
    assert [call for call in calls if "list" not in call] == []
    assert [call for call in calls if {"create", "delete", "update", "patch"} & set(call)] == []


def test_without_gcloud_it_says_what_to_do(status, monkeypatch, capsys):
    monkeypatch.setattr(status.shutil, "which", lambda name: None)
    assert status.main() == 1
    assert "01-account-and-cli-setup.md" in capsys.readouterr().out


def test_a_hanging_gcloud_is_stopped_with_everything_it_started(status, tmp_path, monkeypatch):
    """gcloud is a small script that starts Python. If only the script is ended, the wait for its child goes on."""
    windows = sys.platform == "win32"
    script = tmp_path / ("gcloud.cmd" if windows else "gcloud")
    wait = f'"{sys.executable}" -c "import time; time.sleep(8)"'
    script.write_text(f"@{wait}\n@exit /b 0\n" if windows else f"#!/bin/sh\n{wait}\nexit 0\n")
    script.chmod(0o755)
    monkeypatch.setattr(status.shutil, "which", lambda name: str(script))
    monkeypatch.setattr(status, "SECONDS", 0.5)

    begin = time.monotonic()
    with pytest.raises(status.Unknown, match="no answer"):
        status.gcloud(["secrets", "list"])
    assert time.monotonic() - begin < 4
