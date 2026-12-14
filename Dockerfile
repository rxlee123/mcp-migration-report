FROM python:3.12-slim
LABEL org.opencontainers.image.source="https://github.com/rxlee123/mcp-migration-report" \
      io.modelcontextprotocol.server.name="io.github.rxlee123/mcp-migration-report"
WORKDIR /app
# The server and CLI use only the standard library. Build without a package index.
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN useradd --create-home mcp && chown mcp:mcp /app && \
    printf '%s\n' '#!/bin/sh' 'exec python -m mcp_migration_report.cli "$@"' > /usr/local/bin/mcp-migration-report && \
    printf '%s\n' '#!/bin/sh' 'exec python -m mcp_migration_report.mcp "$@"' > /usr/local/bin/mcp-migration-mcp && \
    chmod +x /usr/local/bin/mcp-migration-report /usr/local/bin/mcp-migration-mcp
COPY LICENSE ./
COPY src ./src
USER mcp
ENTRYPOINT ["python", "-m", "mcp_migration_report.mcp"]
