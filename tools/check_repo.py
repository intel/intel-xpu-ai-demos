#!/usr/bin/env python3
"""Pre-publication checks for this repository.

Run this before every push. It catches the mistakes that are easy to make and
expensive to ship:

  1. Credentials       no tokens, keys or passwords in any notebook
  2. Saved outputs     notebooks must be committed cleared (outputs leak data
                       and bloat the repository)
  3. Private addresses no internal hostnames, IPs or user home paths
  4. Manifest drift    the default model and container image recorded in
                       demos/manifest.yml must match what the notebook actually
                       does, and every demo must have a notebook and a README
  5. Hardware naming   only the supported product names appear
  6. Comparative       no speed or throughput comparisons; a demo shows what it
     claims            does, it is not a benchmark
  7. Rendering         the display(display_id=...) + handle.update() pattern
                       does not reliably re-render in JupyterLab; live panels
                       must assign to a widget's .value instead

Usage:
    python tools/check_repo.py              # all checks
    python tools/check_repo.py --list       # show what would be checked
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("PyYAML is required:  python -m pip install pyyaml")

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "demos" / "manifest.yml"

# --------------------------------------------------------------- patterns ----

# 1. Credentials. Deliberately narrow so it flags real values, not the widgets
#    and environment lookups the notebooks legitimately use to ask for a token.
CREDENTIALS = [
    (re.compile(r"hf_[A-Za-z0-9]{20,}"),                        "Hugging Face token"),
    (re.compile(r"\bsk-[A-Za-z0-9]{20,}"),                      "API key"),
    (re.compile(r"ghp_[A-Za-z0-9]{20,}"),                       "GitHub token"),
    (re.compile(r"AKIA[0-9A-Z]{16}"),                           "AWS access key"),
    (re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY"),"private key"),
    (re.compile(r"""(?ix) (?:password|passwd|secret|api_key|token)
                    \s*=\s* ['"][^'"\s]{8,}['"]"""),            "hardcoded secret"),
]

# 3. Private addresses. Loopback is fine — that is how the notebook reaches its
#    own container. Anything else routable-but-private is not.
PRIVATE_ADDR = [
    (re.compile(r"\b(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b"),
     "private IP address"),
    (re.compile(r"/home/(?!user\b)[a-z][a-z0-9_-]*/"),          "absolute home path"),
    (re.compile(r"\b[a-z0-9-]+\.(?:internal|corp|local)\b", re.I),
     "internal hostname"),
    (re.compile(r"\b(?!dgpu-docs\.|www\.|software\.|registrationcenter)"
                r"[a-z0-9-]+\.intel\.com\b", re.I),
     "possibly-internal intel.com hostname"),
]
# Documented public locations, not leaks: the standard Hugging Face cache, the
# generic placeholder home used in examples, and Intel's public doc sites.
ADDR_ALLOW = re.compile(r"/home/user/|\.cache/huggingface|~/\.cache"
                        r"|dgpu-docs\.intel\.com|www\.intel\.com"
                        r"|software\.intel\.com")

# 5. Hardware naming: this repository targets the Arc Pro B-series only.
HARDWARE = [
    (re.compile(r"\bData Center GPU Max\b", re.I), "unsupported product name"),
    (re.compile(r"\bMax\s*1550\b", re.I),          "unsupported product name"),
    (re.compile(r"\bPVC\b"),                       "internal product codename"),
    (re.compile(r"\bPonte Vecchio\b", re.I),       "internal product codename"),
]

# 6. Comparative claims. Bare units are fine in a UI-refresh comment; the
#    problem is claiming a rate, or claiming to be faster than something.
CLAIMS = [
    (re.compile(r"\b\d+(?:\.\d+)?\s*(?:tokens?|tok|words?)\s*(?:/|per\s)\s*s(?:ec|econd)?\b", re.I),
     "throughput claim"),
    (re.compile(r"\b\d+(?:\.\d+)?\s*[x×]\s*(?:faster|quicker|speed-?up|the speed)\b", re.I),
     "comparative speed claim"),
    (re.compile(r"\b(?:faster|slower)\s+than\s+(?:a\s+|an\s+|the\s+)?(?:NVIDIA|AMD|CUDA|H100|A100|RTX)", re.I),
     "competitive comparison"),
    (re.compile(r"\b\d+(?:\.\d+)?\s*(?:TFLOPS|TOPS|GFLOPS)\b", re.I),
     "hardware performance figure"),
]

# 7. Rendering anti-pattern. Matched on the keyword argument itself rather than
#    on the whole display(...) call, because the argument list routinely contains
#    nested parentheses -- display(HTML(""), display_id=True).
DISPLAY_ID = re.compile(r"\bdisplay_id\s*=\s*True\b")


class Report:
    def __init__(self) -> None:
        self.failures: list[str] = []
        self.warnings: list[str] = []
        self.checks = 0

    def fail(self, where: str, msg: str) -> None:
        self.failures.append(f"{where}: {msg}")

    def warn(self, where: str, msg: str) -> None:
        self.warnings.append(f"{where}: {msg}")


# ---------------------------------------------------------------- helpers ----

def notebook_paths() -> list[Path]:
    return sorted(ROOT.glob("demos/*/[0-9][0-9]_*.ipynb"))


def cell_lines(nb: dict):
    """Yield (cell_index, cell_type, line_number, text) for every source line."""
    for i, cell in enumerate(nb.get("cells", [])):
        for n, line in enumerate("".join(cell.get("source", "")).split("\n"), 1):
            yield i, cell.get("cell_type", "?"), n, line


def code_text(nb: dict) -> str:
    return "\n".join(
        "".join(c.get("source", "")) for c in nb.get("cells", [])
        if c.get("cell_type") == "code"
    )


COMMENT = re.compile(r"^\s*#")


def executable_code(nb: dict) -> str:
    """Code with whole-line comments removed.

    Needed for the rendering check: several notebooks carry comments that name
    the anti-pattern in order to explain why they avoid it, and flagging those
    would train people to ignore the check.
    """
    out = []
    for cell in nb.get("cells", []):
        if cell.get("cell_type") != "code":
            continue
        for line in "".join(cell.get("source", "")).split("\n"):
            if not COMMENT.match(line):
                out.append(line)
    return "\n".join(out)


# ----------------------------------------------------------------- checks ----

def check_notebook(path: Path, rep: Report) -> None:
    rel = path.relative_to(ROOT)
    try:
        nb = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        rep.fail(str(rel), f"cannot be parsed as a notebook ({exc})")
        return

    # 2. Saved outputs.
    with_outputs = [i for i, c in enumerate(nb.get("cells", [])) if c.get("outputs")]
    executed = [i for i, c in enumerate(nb.get("cells", [])) if c.get("execution_count")]
    if with_outputs:
        rep.fail(str(rel), f"{len(with_outputs)} cell(s) have saved outputs — "
                           f"clear all outputs before committing "
                           f"(first: cell {with_outputs[0]})")
    if executed:
        rep.fail(str(rel), f"{len(executed)} cell(s) carry execution counts — "
                           f"clear all outputs before committing")

    # 1 / 3 / 5 / 6, line by line so the message can point somewhere useful.
    for idx, ctype, lineno, line in cell_lines(nb):
        where = f"{rel} cell {idx} line {lineno}"
        for pat, label in CREDENTIALS:
            if pat.search(line):
                rep.fail(where, f"possible {label}")
        for pat, label in PRIVATE_ADDR:
            m = pat.search(line)
            if m and not ADDR_ALLOW.search(line):
                rep.fail(where, f"{label}: {m.group(0)}")
        for pat, label in HARDWARE:
            if pat.search(line):
                rep.fail(where, f"{label}: {pat.search(line).group(0)}")
        for pat, label in CLAIMS:
            if pat.search(line):
                rep.fail(where, f"{label}: {pat.search(line).group(0).strip()}")

    # 7. Rendering anti-pattern — a warning, because a static one-shot display()
    #    is harmless; it is the update() loop that fails to re-render.
    live = executable_code(nb)
    if DISPLAY_ID.search(live):
        n = len(DISPLAY_ID.findall(live))
        updates = len(re.findall(r"\.update\s*\(\s*HTML", live))
        msg = (f"{n} use(s) of display(..., display_id=True)"
               + (f" with {updates} handle.update(HTML(...)) call(s)" if updates else ""))
        rep.warn(str(rel), msg + " — live panels should assign to a widget's "
                                 ".value, which re-renders reliably in JupyterLab")

    rep.checks += 1


def check_manifest(rep: Report) -> None:
    """Verify the manifest against the notebooks it describes."""
    man = yaml.safe_load(MANIFEST.read_text(encoding="utf-8"))
    demos = man["demos"]

    group_keys = {g["key"] for g in man["groups"]}
    seen_ids: set[str] = set()

    for demo in demos:
        did = demo["id"]
        label = f"manifest demo {did}"

        if did in seen_ids:
            rep.fail(label, "duplicate id")
        seen_ids.add(did)

        if demo["use_case"] not in group_keys:
            rep.fail(label, f"use_case '{demo['use_case']}' is not in groups")

        d = ROOT / "demos" / Path(demo["notebook"]).stem.lower()
        nb_path = d / demo["notebook"]
        if not nb_path.exists():
            rep.fail(label, f"notebook is missing: {nb_path.relative_to(ROOT)}")
            continue
        if not (d / "README.md").exists():
            rep.fail(label, "README.md is missing — run tools/generate_docs.py")

        nb = json.loads(nb_path.read_text(encoding="utf-8"))
        code = code_text(nb)

        # The declared default model must appear in the notebook.
        if demo["default_model"] not in code:
            rep.fail(label, f"default_model '{demo['default_model']}' does not "
                            f"appear in {demo['notebook']}")

        # Every listed model must appear too — a stale entry misleads customers
        # about what they can pick.
        for m in demo["models"]:
            first = m["id"].split()[0].split("/")[-1].rstrip(",")
            if m["id"] not in code and first not in code:
                rep.warn(label, f"model '{m['id']}' is listed but not found in "
                                f"{demo['notebook']}")

        # The declared image must be the notebook's default, not merely present.
        if demo["serving"] == "container":
            image = demo["image"]
            if image not in code:
                rep.fail(label, f"image '{image}' does not appear in {demo['notebook']}")
            else:
                assigns = re.findall(
                    r"^\s*(?:_?DEFAULT_\w*IMAGE|_?\w*IMAGE|_REMOTE_DEFAULT)\s*=\s*"
                    r"[\"']([^\"']+)[\"']", code, re.M)
                combo = re.findall(r"Combobox\(\s*value\s*=\s*[\"']([^\"']+)[\"']", code)
                candidates = [a for a in assigns + combo if "/" in a and ":" in a]
                if candidates and image not in candidates:
                    rep.fail(label, f"image '{image}' is not the notebook's default "
                                    f"(notebook defaults to: {', '.join(sorted(set(candidates)))})")
            # Any declared extra image (e.g. a second container for image generation)
            # must genuinely appear in the notebook too.
            for extra in demo.get("extra_images", []) or []:
                if extra not in code:
                    rep.fail(label, f"extra_image '{extra}' does not appear in {demo['notebook']}")
        elif demo.get("image") is not None:
            rep.fail(label, "on-device demos must have image: null")

        if demo["status"] not in ("ready", "ready-for-review"):
            rep.fail(label, f"unknown status '{demo['status']}'")

        # Do not promise an interface the notebook does not build.
        claims_app = any("gradio" in u.lower() or "app" in u.lower()
                         for u in demo["ui"])
        has_app = "gr.Blocks" in code or "gradio" in code.lower()
        if claims_app and not has_app:
            rep.fail(label, "ui claims an app, but the notebook does not build one")
        if has_app and not claims_app:
            rep.warn(label, "the notebook builds an app, but ui does not mention it")

    # Every demo directory must be in the manifest.
    described = {Path(d["notebook"]).stem.lower() for d in demos}
    for d in sorted((ROOT / "demos").iterdir()):
        if d.is_dir() and d.name not in described:
            rep.fail("demos/", f"'{d.name}' is not described in manifest.yml")

    rep.checks += 1


def check_repo_files(rep: Report) -> None:
    """The files a customer expects to find must exist and be non-empty."""
    for name in ("README.md", "LICENSE", "NOTICE", "DISCLAIMER.md",
                 "SECURITY.md", "requirements.txt", "CHANGELOG.md",
                 "docs/SETUP.md", "docs/CATALOG.md", "docs/TROUBLESHOOTING.md",
                 "docs/CONTRIBUTING.md"):
        p = ROOT / name
        if not p.exists():
            rep.fail(name, "is missing")
        elif p.stat().st_size == 0:
            rep.fail(name, "is empty")
    rep.checks += 1


# ------------------------------------------------------------------- main ----

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--list", action="store_true", help="list the notebooks that would be checked")
    args = ap.parse_args()

    nbs = notebook_paths()
    if args.list:
        for p in nbs:
            print(p.relative_to(ROOT))
        return 0

    if not nbs:
        print("No notebooks found under demos/*/ — nothing to check.")
        return 1

    rep = Report()
    check_repo_files(rep)
    check_manifest(rep)
    for p in nbs:
        check_notebook(p, rep)

    print(f"Checked {len(nbs)} notebooks and the manifest.\n")

    if rep.warnings:
        print(f"Warnings ({len(rep.warnings)}):")
        for w in rep.warnings:
            print(f"  ! {w}")
        print()

    if rep.failures:
        print(f"FAILED ({len(rep.failures)} problem(s)):")
        for f in rep.failures:
            print(f"  x {f}")
        return 1

    print("All checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
