"""The quality gate. Uses only the standard library, so it runs before anything is installed.

python scripts/check.py                  lint, format, types and fast tests, for everything
python scripts/check.py claims-api       the same for one service
python scripts/check.py --integration    integration tests (each service with its real dependencies)
python scripts/check.py --e2e            end-to-end tests; start the system first: docker compose up --build --wait
python scripts/check.py --fix            format and auto-fix
"""

import argparse
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODES = ("integration", "e2e", "fix")


@dataclass
class Step:
    name: str
    command: list[str]


@dataclass
class Project:
    name: str
    path: Path
    steps: list[Step]


def repository_steps(root: Path, mode: str) -> list[Step]:
    uv = ["uv", "run", "--no-project", "--python", "3.13", "--with-requirements", "tests/requirements.txt"]
    if mode == "fix":
        return [Step("format", [*uv, "ruff", "format", "."]), Step("lint", [*uv, "ruff", "check", "--fix", "."])]
    if mode == "e2e":
        return [Step("e2e", [*uv, "pytest", "-q", "tests/e2e"])]
    if mode != "default":
        return []
    return [
        Step("lint", [*uv, "ruff", "check", "."]),
        Step("format", [*uv, "ruff", "format", "--check", "."]),
        Step("repository checks", [*uv, "pytest", "-q", "tests/repo"]),
    ]


def python_steps(path: Path, mode: str) -> list[Step]:
    uv = ["uv", "run", "--locked"]
    if mode == "fix":
        return [Step("format", [*uv, "ruff", "format", "."]), Step("lint", [*uv, "ruff", "check", "--fix", "."])]
    steps = []
    if mode == "default":
        steps = [
            Step("lint", [*uv, "ruff", "check", "."]),
            Step("format", [*uv, "ruff", "format", "--check", "."]),
            Step("types", [*uv, "mypy"]),
        ]
        steps.append(Step("tests", [*uv, "pytest", "-q", "tests", "--ignore=tests/integration"]))
    if mode == "integration" and (path / "tests/integration").is_dir():
        steps.append(Step("tests", [*uv, "pytest", "-q", "tests/integration"]))
    return steps


def web_steps(path: Path, mode: str) -> list[Step]:
    if mode in ("integration", "e2e"):
        return []
    installed, wanted = path / "node_modules/.package-lock.json", path / "package-lock.json"
    steps = []
    if not installed.exists() or installed.stat().st_mtime < wanted.stat().st_mtime:
        steps.append(Step("install", ["npm", "ci", "--no-audit", "--no-fund"]))
    if mode == "fix":
        return [*steps, Step("format", ["npm", "run", "fix"])]
    return [
        *steps,
        Step("lint and format", ["npm", "run", "lint"]),
        Step("types", ["npm", "run", "types"]),
        Step("tests", ["npm", "test"]),
    ]


def terraform_steps(path: Path, mode: str) -> list[Step]:
    if mode in ("integration", "e2e"):
        return []
    if mode == "fix":
        return [Step("format", ["terraform", "fmt", "-recursive"])]
    steps = [Step("format", ["terraform", "fmt", "-check", "-recursive", "-diff"])]
    for folder in sorted(p.parent.name for p in path.glob("*/versions.tf")):
        here = ["terraform", f"-chdir={folder}"]
        if not (path / folder / ".terraform/providers").exists():
            # Without the state in the cloud: nothing here needs a Google account.
            steps.append(Step(f"{folder} download", [*here, "init", "-backend=false", "-lockfile=readonly"]))
        steps.append(Step(f"{folder} validate", [*here, "validate"]))
        steps.append(Step(f"{folder} tests", [*here, "test"]))
    return steps


def plan(root: Path, only: str | None, mode: str) -> list[Project]:
    """Find the projects by folder, so that a new service is checked without changing this file."""
    projects = [Project("repository", root, repository_steps(root, mode))]
    for parent in ("services", "shared"):
        for path in sorted((root / parent).glob("*/")):
            if (path / "pyproject.toml").exists():
                projects.append(Project(path.name, path, python_steps(path, mode)))
            elif (path / "package.json").exists():
                projects.append(Project(path.name, path, web_steps(path, mode)))
    if (root / "infra/terraform").is_dir():
        projects.append(Project("terraform", root / "infra/terraform", terraform_steps(root / "infra/terraform", mode)))
    if only is None:
        return projects
    chosen = [p for p in projects if p.name == only]
    if not chosen:
        raise SystemExit(f"Unknown service '{only}'. Choose from: {', '.join(p.name for p in projects)}")
    return chosen


def run_project(project: Project) -> tuple[list[str], str, float]:
    """Run every step, also after a failure. Returns the failed step names, their output and the time taken."""
    started, failed, output = time.monotonic(), [], []
    env = {k: v for k, v in os.environ.items() if k != "VIRTUAL_ENV"}
    env["PYTHONUTF8"] = "1"
    for step in project.steps:
        program = shutil.which(step.command[0])
        if program is None:
            failed.append(step.name)
            output.append(f"--- {project.name}: {step.name}\n{step.command[0]} is not installed or not on PATH")
            continue
        result = subprocess.run(
            [program, *step.command[1:]],
            cwd=project.path,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            encoding="utf-8",
            errors="replace",
        )
        if result.returncode != 0:
            failed.append(step.name)
            output.append(f"--- {project.name}: {step.name}\n{result.stdout}")
    return failed, "\n".join(output), time.monotonic() - started


def run(projects: list[Project]) -> int:
    started = time.monotonic()
    with ThreadPoolExecutor(max_workers=max(1, len(projects))) as pool:
        results = list(pool.map(run_project, projects))
    for _, output, _ in results:
        if output:
            print(output)
    for project, (failed, _, seconds) in zip(projects, results, strict=True):
        if failed:
            print(f"FAIL  {project.name}: {', '.join(failed)}  ({seconds:.1f} s)")
        elif project.steps:
            print(f"PASS  {project.name}  ({seconds:.1f} s)")
        else:
            print(f"----  {project.name}: nothing to run")
    print(f"Finished in {time.monotonic() - started:.1f} s")
    return 1 if any(failed for failed, _, _ in results) else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("service", nargs="?", help="folder name, for example claims-api")
    group = parser.add_mutually_exclusive_group()
    for mode in MODES:
        group.add_argument(f"--{mode}", dest="mode", action="store_const", const=mode)
    arguments = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    return run(plan(ROOT, arguments.service, arguments.mode or "default"))


if __name__ == "__main__":
    sys.exit(main())
