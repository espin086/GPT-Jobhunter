# 0012 Optional US feed preview and import

Proposed for [#210](https://github.com/espin086/GPT-Jobhunter/issues/210).
Supersedes only the single-source assumption in ADR 0004.

## Context

Trying the web search requires a JSearch subscription. A reader evaluating the importer may only need a few real postings.

## Decision

Use a separate command for a single page of US title matches. The default prints results. Only `--save` passes postings to the existing SQLite loader. No résumé or profile goes to the feed.

## Options considered

An automatic fallback would silently change coverage when JSearch fails. A separate command keeps the choice explicit.

## Consequences

The command has no paid search dependency. Importing inherits the loader's company and title deduplication and optional OpenAI costs. Multi-location postings leave city and state blank.

## Revisit when

A second source needs to participate in the web search or scheduled ingestion.
