"""AC-8: samples and examples use plainly invented provider names."""

import json
from collections.abc import Iterator
from pathlib import Path


def provider_names(value) -> Iterator[str]:
    if isinstance(value, dict):
        for key, item in value.items():
            if key == "provider_name" and isinstance(item, str):
                yield item
            else:
                yield from provider_names(item)
    elif isinstance(value, list):
        for item in value:
            yield from provider_names(item)


def bad_names(files: list[Path]) -> list[str]:
    return [
        f"{file.name}: {name}"
        for file in files
        for name in provider_names(json.loads(file.read_text(encoding="utf-8")))
        if not name.startswith("Sample ")
    ]


def test_sample_names_are_generic(root):
    files = [*(root / "tests/samples").rglob("*.json"), *(root / "shared/contracts/events/examples").glob("*.json")]
    assert len(files) >= 10
    assert bad_names(files) == []


def test_a_bad_name_is_found(tmp_path):
    file = tmp_path / "claim.json"
    file.write_text(json.dumps({"claims": [{"provider_name": "Main Street Clinic"}]}), encoding="utf-8")
    assert bad_names([file]) == ["claim.json: Main Street Clinic"]
