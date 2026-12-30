## ADDED Requirements

### Requirement: Optional OAuth for MCP HTTP

The server SHALL retain loopback HTTP and stdio defaults. Extending allowed hosts or origins
SHALL require shared bearer or OAuth authentication. OAuth SHALL require a trusted issuer,
signing key, unexpired access token, resource audience, designated owner, allowed client
and required scope. Missing or conflicting configuration SHALL fail at startup.

#### Scenario: Discover authorization and list tools
- **WHEN** a client connects without credentials and retries with an authorized token
- **THEN** the challenge links to protected resource metadata and the retry lists tools

#### Scenario: Reject unauthorized tokens
- **WHEN** verification fails or the required scope is absent
- **THEN** no tool runs and the client receives a challenge

#### Scenario: Preserve local access
- **WHEN** no authentication or extra hosts and origins are configured
- **THEN** local clients can use the existing tools without a provider
