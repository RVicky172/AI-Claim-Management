"""Did a change touch any of these folders or files? Used by .github/workflows/check.yml.

python scripts/changed.py <base commit> <folder> [<folder> ...]     "." means: every change counts

Prints run=true or run=false for GitHub, and the reason on stderr for the log. If the base commit is unknown, for
example after the first push of a branch, the answer is true: when in doubt, check.
"""

import subprocess
import sys
from pathlib import PurePosixPath


def affected(changed: list[str] | None, folders: list[str]) -> bool:
    """Compares whole path parts, so services/web does not match services/web-admin."""
    if changed is None:
        return True
    return any(PurePosixPath(path).is_relative_to(folder) for path in changed for folder in folders)


def changed_files(base: str) -> list[str] | None:
    # Without renames, a moved file counts for the folder it left and the folder it reached.
    command = ["git", "diff", "--name-only", "--no-renames", "-z", base, "HEAD", "--"]
    result = subprocess.run(command, capture_output=True, encoding="utf-8")
    return [path for path in result.stdout.split("\0") if path] if result.returncode == 0 else None


def main() -> int:
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    base, *folders = sys.argv[1:]
    changed = changed_files(base)
    run = affected(changed, folders)
    known = "Base commit unknown" if changed is None else f"{len(changed)} files changed"
    print(f"{known}; {'checking' if run else 'nothing to check'}: {' '.join(folders)}", file=sys.stderr)
    print(f"run={str(run).lower()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
