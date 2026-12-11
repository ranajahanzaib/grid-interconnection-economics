# Contributing

Contributions that improve analytical correctness, data provenance, accessibility, reliability, or documentation are welcome. For substantial changes, open an issue first so the scope and data assumptions can be discussed before implementation.

## Development setup

Requirements: Node.js 22, pnpm 10, Python 3.12, and uv.

```sh
pnpm install --frozen-lockfile
uv sync --project services/replay-engine --locked --all-groups
```

Start the web application and API in separate terminals:

```sh
pnpm dev
pnpm engine:api
```

## Checks

Run the relevant checks before submitting a change:

```sh
pnpm lint
pnpm build
uv run --project services/replay-engine --locked pytest
uv run --project services/replay-engine --locked ruff check services/replay-engine/src services/replay-engine/tests
uv run --project services/replay-engine --locked pyright
```

The GitHub Actions workflow runs the web lint/build and replay-engine test, lint, and type checks.

## Contribution guidelines

- Keep market observations, modeled values, and scenario assumptions distinct.
- Do not add fabricated queue, price, generation, or curtailment observations.
- Include source, license, retrieval details, and schema information for new datasets.
- Add or update tests when changing analytical behavior or data parsers.
- Update the README or relevant documentation when setup, inputs, or supported behavior changes.
- Keep generated data, credentials, local environment files, and build artifacts out of commits.
- Describe assumptions and limitations in pull requests, especially when a change affects financial results.

## Pull requests

Use the provided pull request template. Include a concise description, relevant test results, and any documentation or data provenance changes. Link related issues and note breaking changes.
