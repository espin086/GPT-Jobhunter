# 0009 Authenticate MCP HTTP clients

This supersedes the unauthenticated HTTP assumption in ADR 0008.
The backend JWT authenticates the server to the application. A separate shared
bearer token authenticates a client to the server before MCP dispatch, including
session creation and deletion. The SDK still validates Host and Origin. Compose
keeps its local defaults. A shared token cannot identify individual clients.
Defer OAuth until the issuer, audience and registration method are agreed.
