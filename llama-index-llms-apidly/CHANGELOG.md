# Changelog

All notable changes are listed here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

- New read-only `spend_status_tool()` (a `FunctionTool`) and `get_spend_status()`: the key's scope, its monthly limit and use, the member's limit, the organization's monthly budget and the balance. A limit it cannot read is `known: False`, never unlimited.
- `limit_message(exc)` and `ApidlyAPIError`: limit and balance refusals say which limit was reached, to stop and ask a person, and link the docs. They are never retried.
- Depends on `httpx` directly.
