"""AC-4: the gate runs everything, names the failure and returns the right exit code."""

import importlib.util
import sys

import pytest


@pytest.fixture(scope="module")
def check(root):
    spec = importlib.util.spec_from_file_location("check", root / "scripts/check.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["check"] = module
    spec.loader.exec_module(module)
    return module


def project(check, folder, name, code):
    path = folder / name
    path.mkdir()
    return check.Project(name, path, [check.Step("test", [sys.executable, "-c", code])])


def test_all_passing_returns_zero(check, tmp_path, capsys):
    assert check.run([project(check, tmp_path, "good", "pass")]) == 0
    assert "PASS  good" in capsys.readouterr().out


def test_failure_is_named_and_the_rest_still_runs(check, tmp_path, capsys):
    bad = project(check, tmp_path, "bad", "print('details here'); raise SystemExit(3)")
    later = project(check, tmp_path, "later", "open('ran', 'w').close()")
    assert check.run([bad, later]) == 1
    out = capsys.readouterr().out
    assert "FAIL  bad: test" in out
    assert "details here" in out
    assert "PASS  later" in out
    assert (later.path / "ran").exists()


def test_missing_program_is_a_failure_not_a_crash(check, tmp_path):
    missing = check.Project("x", tmp_path, [check.Step("lint", ["no-such-program-here"])])
    assert check.run([missing]) == 1


def test_one_service_can_be_selected(check, root):
    assert [p.name for p in check.plan(root, "claims-api", "default")] == ["claims-api"]


def test_everything_is_selected_by_default(check, root):
    names = {p.name for p in check.plan(root, None, "default")}
    assert {"repository", "claims-api", "adjudicator", "ai-pre-adjudication", "web", "terraform"} <= names


def test_unknown_service_is_refused(check, root):
    with pytest.raises(SystemExit, match="Unknown service"):
        check.plan(root, "nope", "default")


def test_terraform_is_downloaded_only_when_missing(check, tmp_path):
    for folder in ("base", "demo"):
        (tmp_path / folder).mkdir()
        (tmp_path / folder / "versions.tf").touch()
    (tmp_path / "base/.terraform/providers").mkdir(parents=True)
    names = [step.name for step in check.terraform_steps(tmp_path, "default")]
    assert names == ["format", "base validate", "base tests", "demo download", "demo validate", "demo tests"]


def test_terraform_never_touches_the_cloud(check, root):
    commands = [step.command for mode in ("default", "fix") for step in check.terraform_steps(root, mode)]
    assert [c for c in commands if {"apply", "destroy", "plan"} & set(c)] == []
