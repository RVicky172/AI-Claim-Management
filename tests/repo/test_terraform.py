"""Feature 030: the design lists what Terraform creates, and nothing private reaches the state or this repository."""

import re
import subprocess

import pytest

EMAIL = re.compile(r"[\w.+-]+@(?:[\w-]+\.)+[A-Za-z]{2,}\b")
ALLOWED_EMAIL = re.compile(  # fictional people, the project's own identities, and git@github.com
    r"@([\w-]+\.)*example(\.(com|org|net))?$|\.(test|example|invalid)$|\.iam\.gserviceaccount\.com$|^git@"
)
BILLING = re.compile(r"\b[0-9A-F]{6}-[0-9A-F]{6}-[0-9A-F]{6}\b")
PRIVATE_FILE = re.compile(r"\.(tfstate|tfplan|tfvars|tfbackend)(\.|$)")
TEXT = {".py", ".md", ".tf", ".hcl", ".yml", ".yaml", ".json", ".toml", ".sh", ".sql", ".ts", ".tsx", ".html", ".txt"}
GENERATED = {"package-lock.json"}


@pytest.fixture(scope="module")
def code(root):
    files = sorted((root / "infra/terraform").glob("*/*.tf"))
    assert files
    return {f"{p.parent.name}/{p.name}": p.read_text(encoding="utf-8") for p in files}


def types(code):
    return {t for text in code.values() for t in re.findall(r'^resource "(\w+)"', text, re.MULTILINE)}


def private(text):
    return [found for found in EMAIL.findall(text) if not ALLOWED_EMAIL.search(found)] + BILLING.findall(text)


def test_the_design_lists_every_kind_of_resource(root, code):
    text = (root / "docs/gcp/03-low-level-design.md").read_text(encoding="utf-8")
    section = text.split("## 4.18 ", 1)[1].split("\n## ", 1)[0]
    # A row marked "target" is designed but not built. Building it without removing the mark fails here.
    built = "\n".join(line for line in section.splitlines() if "(031, target)" not in line)
    assert types(code) == set(re.findall(r"`(google_\w+)`", built))


def test_the_deployer_has_exactly_the_rights_of_the_design(root, code):
    text = (root / "docs/gcp/03-low-level-design.md").read_text(encoding="utf-8")
    table = text.split("**The role `claimsDeployer`", 1)[1].split("It cannot create", 1)[0]
    designed = set()
    for row in re.findall(r"^\| (`run\..*?) \|", table, re.MULTILINE):
        kind = ""  # `run.jobs.get`, `.list` is short for run.jobs.get and run.jobs.list
        for right in re.findall(r"`([\w.]+)`", row):
            kind = kind if right.startswith(".") else right.rsplit(".", 1)[0]
            designed.add(kind + "." + right.rsplit(".", 1)[1])
    assert designed == set(re.findall(r'"(run\.\w+\.\w+)"', code["base/github.tf"]))


def test_up_leaves_what_a_deployment_changes(code):
    """The images are tested in Terraform; these cannot be seen there. D-044."""
    for file, split in (("services", "traffic"), ("workers", "instance_splits"), ("migrations", "run_execution_token")):
        ignored = re.search(r"ignore_changes = \[(.*?)\]\n", code[f"demo/{file}.tf"], re.DOTALL)[1]
        needed = {split, "client", "client_version", "template[0].labels"}
        assert needed <= {name.strip() for name in ignored.split(",")} and "].image" in ignored


def test_passwords_only_in_write_only_arguments(code):
    text = "\n".join(code.values())
    assert re.findall(r"^\s*(?:password|secret_data|root_password)\s*=", text, re.MULTILINE) == []
    assert {t for t in types(code) if not t.startswith("google_")} == set()  # a random_password would be in the state
    assert int(re.search(r'^ephemeral "random_password".*?length\s*=\s*(\d+)', text, re.DOTALL | re.M)[1]) >= 24
    assert "google_service_account_key" not in types(code)


def test_rights_are_added_never_replaced(code):
    assert [t for t in types(code) if re.search(r"_iam_(policy|binding)$", t)] == []


def test_the_project_has_no_default(code):
    for folder in ("base", "demo"):
        block = re.search(r'variable "project_id" \{(.*?)\n\}', code[f"{folder}/variables.tf"], re.DOTALL)[1]
        assert "default " not in block


def test_topics_are_the_local_ones(root, code):
    script = (root / "infra/local/create-topics.sh").read_text(encoding="utf-8")
    local = set(re.search(r"for topic in (.*?);", script)[1].split())
    assert set(re.findall(r'"((?:claims?|failed-event)\.[\w.-]+\.v\d+)"', code["demo/kafka.tf"])) == local


def test_the_setup_guide_enables_the_same_apis(root, code):
    guide = (root / "docs/gcp/01-account-and-cli-setup.md").read_text(encoding="utf-8")
    block = re.search(r"apis = toset\(\[(.*?)\]\)", code["base/main.tf"], re.DOTALL)[1]
    command = re.search(r"gcloud services enable(.*?)```", guide, re.DOTALL)[1]
    assert set(re.findall(r"(\w+)\.googleapis\.com", command)) == set(re.findall(r'"(\w+)"', block))


def test_checker_finds_private_values():
    # Built from parts, so that this file does not contain what it looks for.
    email, billing = "someone" + "@mail.com", "-".join(["01AB23", "45CD67", "89EF01"])
    assert private(f"{email}, sa-web@p.iam.gserviceaccount.com, alex@example.com") == [email]
    assert private(f"account {billing}") == [billing]


def test_nothing_private_is_in_the_repository(root):
    # Also files that are new and not ignored, so that a mistake is found before the commit.
    command = ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"]
    names = subprocess.run(command, cwd=root, capture_output=True, encoding="utf-8", check=True).stdout.split("\0")
    found = {name: ["must not be committed"] for name in names if PRIVATE_FILE.search(name)}
    for path in (root / name for name in names if name):
        if path.suffix not in TEXT or path.name in GENERATED or not path.is_file():
            continue
        if values := private(path.read_text(encoding="utf-8", errors="replace")):
            found[path.relative_to(root).as_posix()] = values
    assert found == {}
