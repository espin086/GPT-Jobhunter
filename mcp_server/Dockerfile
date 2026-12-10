# MCP server for GPT Job Hunter. Small on purpose: it holds no app code and talks
# to the backend container over HTTP. Built and run by the repo's docker-compose.yml.
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /srv
COPY pyproject.toml README.md ./
COPY jobhunter_mcp/ ./jobhunter_mcp/
RUN pip install . && useradd --system --no-create-home mcp

USER mcp
EXPOSE 8765
CMD ["jobhunter-mcp", "--transport", "streamable-http", "--host", "0.0.0.0", "--port", "8765"]
