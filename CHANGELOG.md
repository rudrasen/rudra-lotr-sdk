# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- **Async client support.** New `AsyncLotRClient` built on `httpx.AsyncClient`,
  mirroring the sync API with awaitable methods and `async with` support:
  ```python
  from lotr_sdk import AsyncLotRClient

  async with AsyncLotRClient.with_defaults() as client:
      movies = await client.movies.list()
      quote  = await client.quotes.get("5cd96e05de30eff6ebcce7e9")
  ```
  Includes async `movies` / `quotes` resources, `AsyncLotRClient.with_defaults()`,
  `aclose()`, and async context-manager support (`__aenter__` / `__aexit__`).
- `httpx` as an optional `async` extra — install with `pip install 'rudra-sdk[async]'`.
  `AsyncLotRClient` is exposed lazily, so `import lotr_sdk` never requires httpx
  for sync-only callers; accessing it without the extra raises an actionable error.
- Shared, backend-neutral HTTP core (`lotr_sdk._http_core`) holding the status →
  exception mapping, cache-key construction, TTL resolution, and retry-decision
  logic used by both the sync and async clients.

### Changed
- Refactored the sync `HTTPClient` to delegate status mapping and retry decisions
  to `lotr_sdk._http_core`. Public behaviour is unchanged.
- The async client reuses `InMemoryCache` unchanged (its operations are
  non-blocking) and reuses `CacheConfig` / `RetryConfig`. Dog-pile prevention in
  the async client uses per-key `asyncio.Lock` instead of `threading.Lock` so the
  event loop is never blocked.

## [0.1.0]

### Added
- Initial release: synchronous `LotRClient` for The One API with `movies` and
  `quotes` resources, Bearer-token auth, in-memory TTL/LRU cache with dog-pile
  prevention, retry-with-backoff, and Pydantic response models.
