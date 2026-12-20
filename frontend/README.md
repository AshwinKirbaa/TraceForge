# TraceForge frontend

A buildless, 17-page brutalist interface with a conceptual WebGL landing model and operational views driven only by the TraceForge API.

## Serving

Run the backend from the repository root and open its origin. FastAPI mounts this directory at `/` after registering API routes. Docker copies it into the image. The default API base is the current HTTP(S) origin.

For a separate static server:

```sh
python3 -m http.server 4173 --directory frontend
```

Open Settings and enter the backend base URL. The backend must allow the frontend origin through `TRACEFORGE_CORS_ORIGINS`. Opening the pages directly from `file://` is possible, but use HTTP for reliable storage and navigation behavior.

## Data provenance

Operational values are absent until actual API responses are available. There are no hardcoded production counts, completeness percentages, risk ratios, sensor traces, inspection states, or counterfactual estimates. Data-quality views show the counters the backend actually supplies; no completeness percentage is inferred without a denominator.

The Benchmarks page separately loads `assets/benchmark-data.js`, an exact snapshot of `benchmarks/results.json` at commit `b442fe12e08a9beb1b276736e81b1f440647cba3`. It is identified as historical synthetic evaluation, not current measured performance. Its source is also linked. Update that snapshot and provenance together if the repository artifact changes.

The landing's models and technical illustrations show a conceptual production process. They contain no quantitative evidence and do not identify an actual root cause.

## State and exports

The local display profile, API base, selection, and case-history references use local storage. The actual investigation and dependent result views use session storage, scoped to API base, dataset version, batch, defect, and selected hypothesis. Selection, connection, or dataset changes invalidate dependent views. A new page verifies backend health and dataset version before restoring a stored result.

JSON and HTML exports require a computed investigation. CSV exports require actual impact data. The API returns aggregate inspection states and batch identifiers, so the frontend does not invent per-batch or per-product inspection counts.

Login/register are local profile demonstrations only. They do not verify passwords, create accounts, authenticate API requests, or restrict access. Passwords are cleared after submission and never stored or transmitted. A real identity provider and server authorization are required for private production use.

## Tests

Run `node --test frontend/tests/*.test.cjs` from the repository root. Backend and static-route integration tests are in `tests/test_engine.py` and require the project's Python dependencies. See `AUDIT.md` for what was run and what was blocked.
