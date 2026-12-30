## Why

Hosted MCP users need to sign in without sharing one permanent token (#203).

## What Changes

- Add optional resource-server discovery and verification for signed access tokens.
- Preserve stdio, local HTTP and shared bearer mode. Leave provider setup to operators.

## Impact

The application change is confined to the MCP package. No public route or application login changes.

## GitHub release

The maintainer requested a GitHub release for this change. Publish v.0.7.0 after
the main push adds its notes, the images publish and the four CI checks pass.
Keep infrastructure dispatch separate.
