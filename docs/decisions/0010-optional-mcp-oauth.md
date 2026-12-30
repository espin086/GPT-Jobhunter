# 0010 Optional OAuth for hosted MCP

Proposed for [#203](https://github.com/espin086/GPT-Jobhunter/issues/203).
Supersedes the HTTP authentication assumption in ADR 0008 and the OAuth deferral in ADR 0009.

## Context

A shared bearer token gives every client the same credential. Hosted clients need
individual sign-in while local installations must keep working offline.

## Decision

Use the MCP SDK for resource metadata, challenges and scope enforcement. Use
PyJWT with the operator's HTTPS key set for RS256 verification. Trust a single
issuer and owner and an explicit list of clients. Verify the resource audience
on every request. The deployer owns the provider and callback registrations.

## Options considered

Requiring one provider would tie installation to an operator's infrastructure.
Accepting both bearer modes together would leave an alternate way around sign-in.

## Consequences

Local defaults and private shared tokens remain available. The backend login
and tool allowlist stay separate. Deployments must verify provider compatibility
and perform a real refresh test before publishing an endpoint.

## Revisit when

Multiple users need isolated accounts or a provider requires another access token format.
