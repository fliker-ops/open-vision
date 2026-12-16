# Contributing to Open Vision

Thanks for helping! Vision aims to be the most useful *and* the safest open personal assistant.

## Setup

```bash
git clone https://github.com/fliker-ops/open-vision && cd open-vision
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pytest && ruff check .
```

## Where to start

* Issues labelled [`good first issue`](https://github.com/fliker-ops/open-vision/labels/good%20first%20issue)
  are small and come with pointers to the code.
* The [Roadmap](README.md#roadmap) lists bigger ideas. Open an issue first so we can agree on the shape.
* Spanish or English, both are welcome in issues and pull requests.

## Adding a tool

1. Pick the toolkit module in `src/openvision/tools/` (or create one and add it to
   `default_registry`).
2. Write a typed function with an `Args:` docstring and decorate it with `@reg.tool(risk=...)`.
3. Anything that changes the user's system must call `ctx.permissions.request(...)`.
4. Add a test in `tests/test_toolkits.py` that runs without network or hardware.
5. Run `python scripts/gen_tools_doc.py` to refresh `docs/tools.md`.

## Pull requests

* Keep them focused; explain *why* in the description.
* Tests and lint must pass on Windows, macOS and Linux (CI checks this).
* Be kind: see [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
