FROM python:3.12-slim
LABEL org.opencontainers.image.source="https://github.com/rxlee123/mcp-migration-report" \
      io.modelcontextprotocol.server.name="io.github.rxlee123/mcp-migration-report"
WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY src ./src
RUN pip install --no-cache-dir --no-deps . && adduser --disabled-password --gecos "" mcp && chown -R mcp:mcp /app
USER mcp
ENTRYPOINT ["mcp-migration-mcp"]
