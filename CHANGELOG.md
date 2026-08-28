# Changelog

All notable changes to this repository are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html) — see
[how versioning works](docs/CONTRIBUTING.md#versioning-and-releases) for what
MAJOR, MINOR and PATCH mean here.

## [Unreleased]

_Nothing yet._

## [1.0.0] - 2026-08-22

Initial public release.

### Added
- 16 self-contained Jupyter demo notebooks for Intel® Arc™ Pro B-series GPUs
  (B50 / B60 / B70), grouped into six themes: getting started; multimodal &
  orchestration; agents, reasoning & code; documents & knowledge; creative &
  media; and vision & industry.
- Each demo detects the GPU, installs what it needs, serves an open model
  locally — vLLM or SGLang in Docker, or on-device PyTorch — and opens an
  interactive app. Nothing leaves the machine.
- Documentation generated from `demos/manifest.yml`: a setup guide, a page per
  demo, the full catalog, and troubleshooting and contributing guides.
- Repository tooling: `tools/generate_docs.py` (documentation generator) and
  `tools/check_repo.py` (pre-publication checks).
- Apache-2.0 licence. Third-party models and datasets are downloaded at run time
  under their own licences — see [NOTICE](NOTICE).

[Unreleased]: https://github.com/intel/intel-xpu-ai-demos/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/intel/intel-xpu-ai-demos/releases/tag/v1.0.0
