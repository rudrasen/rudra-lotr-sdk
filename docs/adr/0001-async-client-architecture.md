# ADR-0001: Async client architecture

**Date**: 2026-06-10
**Status**: accepted
**Deciders**: Rudrasen (with Claude)

## Context

The SDK was synchronous only: `requests.Session` → `HTTPClient` → resources →
`LotRClient`. Async applications (FastAPI, async scripts) could not use it
without blocking the event loop, because every call ends in a blocking
`session.request(...)` and retries call `time.sleep(...)`. We needed first-class
async support without regressing the existing sync client or forcing new
dependencies on sync-only users.

## Decision

Ship a separate `AsyncLotRClient` built on `httpx.AsyncClient`, with the
status-mapping and retry-decision logic extracted into a shared, backend-neutral
`lotr_sdk/_http_core.py`. `httpx` is an optional `[async]` extra, lazily exposed
via PEP 562. `InMemoryCache` is reused unchanged, with `asyncio.Lock` for async
dog-pile prevention.

## Alternatives Considered

### Alternative 1: aiohttp instead of httpx
- **Pros**: Lighter, async-only, very fast.
- **Cons**: API diverges from the requests-shaped sync client; harder to keep the two stacks structurally parallel.
- **Why not**: httpx's requests-like API let the async stack mirror the sync one closely, easing review and future maintenance.

### Alternative 2: Duplicate retry/status logic in the async client
- **Pros**: Faster to write; no refactor of the working sync client.
- **Cons**: Status mapping and retry rules would live in two places and drift over time.
- **Why not**: Extracting pure helpers into `_http_core.py` gives one source of truth; the only sync/async difference is `time.sleep` vs `await asyncio.sleep`.

### Alternative 3: Add async methods to the existing client (e.g. `await client.movies.alist()`)
- **Pros**: One client object for both paradigms.
- **Cons**: Mixes sync and async on one object; confusing lifecycle and error surface.
- **Why not**: A dedicated `AsyncLotRClient` with `async with`/`await` is unambiguous and leaves the sync client untouched.

### Alternative 4: Make httpx a hard dependency
- **Pros**: Simpler packaging; `AsyncLotRClient` always importable.
- **Cons**: Forces httpx on every install, including sync-only users.
- **Why not**: An optional `[async]` extra plus lazy PEP 562 export keeps sync installs lean and gives a clear error if the extra is missing.

## Consequences

What becomes easier or harder as a result of this change.

### Positive
- Async callers get awaitable, non-blocking access with a familiar API.
- Retry/status behaviour is defined once and shared, so fixes apply to both clients.
- Sync-only users carry no new dependency; the sync client is byte-for-byte unchanged.

### Negative
- Two request stacks to maintain (sync + async), though most logic is shared.
- `httpx` and `requests` both ship as runtime concerns (one optional).

### Risks
- Async dog-pile correctness depends on `asyncio.Lock` (not `threading.Lock`),
  which would block the loop — covered by a concurrency test asserting 3 gathered
  calls collapse to 1 network hit, plus a test that retry backoff yields to other tasks.
