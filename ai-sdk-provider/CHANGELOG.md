# Changelog

All notable changes are listed here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

- New read-only tool `spendStatus`: the key's scope, its monthly limit and use (from `/api/v1/me` when reported), the member's limit, the organization's monthly budget and the balance. A limit it cannot read is `known: false`, never unlimited.
- Limit and balance refusals (`key_limit_reached`, `member_limit_reached`, `budget_reached`, `hard_limit_reached`, `insufficient_balance`, `owner_debt_elsewhere`) now say which limit was reached, to stop and ask a person, and link the docs. `ApidlyApiError.isLimit` / `limitKind` and `isLimitError()` added. They are never retried.
