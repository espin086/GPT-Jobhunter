## Why

Hosted MCP users need to sign in without sharing one permanent token (#203).

## What Changes

- Add optional resource-server discovery and verification for signed access tokens.
- Preserve stdio, local HTTP and shared bearer mode. Leave provider setup to operators.

## Impact

Only the MCP package and documentation change. No public route or application login changes.
