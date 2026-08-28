# Adding a demo

Every page in this repository is generated from
[`demos/manifest.yml`](../demos/manifest.yml). Adding a demo means adding a
notebook, adding a manifest entry, and re-running two scripts.

## 1. Add the notebook

```
demos/<nn>_<short_name>/<nn>_<Short_Name>.ipynb
```

Use the next free two-digit number. The directory name is the lower-cased
notebook stem — the tooling relies on that, and checks it.

## 2. Add a manifest entry

Copy the block for a similar demo in `demos/manifest.yml` and fill it in. Field
meanings are documented at the top of that file. The parts that matter most:

- `image` — the container image the notebook actually defaults to. Pin it to the
  version you verified. Do not "upgrade" other demos to match; each keeps the
  combination it was tested with.
- `default_model` — what the notebook selects with no user input.
- `models` — every model the notebook offers, each with its licence. Check the
  licence rather than assuming; some require accepting terms on the model page.
- `flow` — the pipeline stages, which become the diagram on the demo's page.
- `inputs` / `outputs` — in plain language, from the customer's point of view.
- `use_case` — must be one of the keys in `groups` at the end of the file.

## 3. Generate the docs and check the repository

```bash
python tools/generate_docs.py     # writes README.md, docs/CATALOG.md, demos/*/README.md
python tools/check_repo.py        # must pass before you push
```

`check_repo.py` verifies, among other things, that the model and image in the
manifest are what the notebook really uses — so the docs cannot drift away from
the code.

---

## What a demo must do

These come from demos that shipped and the problems that came back.

**Self-contained.** The first step checks the environment and installs missing
Python packages. Never force-reinstall PyTorch: if a working XPU build is
present, use it untouched; install only when it is missing or has no XPU. A
downgrade breaks the user's other work.

**A result with no input.** *Run All* must produce real output on a built-in
sample, with nothing typed and nothing clicked. Someone evaluating the hardware
should see it work before they learn the interface.

**Bring your own input.** Alongside the sample, accept the customer's own file,
image, audio or text.

**Two interfaces.** An app plus an inline notebook panel. The panel is the
fallback when ports or public links are blocked.

**Fail with a diagnosis.** When the model server does not come up, print the tail
of the container log and the command to see more. "Timed out" alone sends people
nowhere.

**Clean up.** A final cell stops containers and frees the GPU. It must not run
automatically during *Run All* — that would tear down the app the user is about
to try.

**Bound the input.** Vision models emit tokens in proportion to image area, so an
un-resized photo from a phone can exceed the context window and fail the request.
Cap the longest edge at one place every path goes through, and size the context
window to match.

**Keep the browser light.** Do not put an image and streaming text in one HTML
block that is reassigned per token — that re-sends the image on every token and
makes the notebook crawl. Send a downscaled JPEG preview once, separately, and
throttle repaints. The model still gets the full-quality image.

**Update panels by assigning to a widget's `.value`.** The
`display(..., display_id=True)` plus `handle.update(...)` pattern does not
reliably re-render in JupyterLab, and the panel can stay blank while the run
succeeds.

## What a demo must not contain

`tools/check_repo.py` enforces all of these.

- **No credentials.** No tokens, keys or passwords, in code or in saved output.
  Ask for a token with a password-type widget; never print it.
- **No saved outputs.** Commit notebooks cleared. Outputs can capture data from
  the machine they ran on, and they bloat the repository. In JupyterLab:
  *Edit → Clear Outputs of All Cells*.
- **No private addresses.** No internal hostnames, private IPs, or absolute home
  directories. Loopback is fine; so is the standard Hugging Face cache path.
- **No comparative or throughput claims.** No tokens per second, no "N× faster",
  no comparisons against other vendors' hardware. A demo shows what it does; it
  is not a benchmark. Reporting how long a run took is fine.
- **Supported product names only** — Arc™ Pro B50, B60, B70. No codenames, no
  other product families.
- **No internal process notes.** Review history, ticket numbers, personal names
  and internal tooling references do not belong in a customer-facing repository.

## Style

- Intel blue (`#0071c5`) for accents.
- Set text colour explicitly wherever you set a background. A dark-theme user
  otherwise gets pale text on a pale panel — including inside functions that
  build HTML at run time.
- Number the steps in markdown and code identically, and make cross-references
  point at the right step.
- Write for someone who has not used the hardware before. Say what a step does,
  why it matters, and what they should expect to see.

## Versioning and releases

Releases are tracked with Git tags and GitHub Releases, and summarised in
[`CHANGELOG.md`](../CHANGELOG.md). The project follows
[Semantic Versioning](https://semver.org/) — `vMAJOR.MINOR.PATCH`:

- **MAJOR** — a change to how the demos run across the board (for example a
  repository-wide vLLM, SGLang or PyTorch upgrade), or removing a demo.
- **MINOR** — new demos or new capabilities, added compatibly.
- **PATCH** — fixes and documentation improvements.

To cut a release: move the `Unreleased` notes in `CHANGELOG.md` under a new
version heading with the date, tag that commit (`git tag -a vX.Y.Z -m "…"`,
pushed with `git push origin vX.Y.Z`), and publish a GitHub Release from the tag
with the same notes.
