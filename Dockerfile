# Billing MCP server: read-only, scale-to-zero on Cloud Run
FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app/src PORT=8080
WORKDIR /app
COPY requirements-mcp.txt .
RUN pip install --no-cache-dir -r requirements-mcp.txt
COPY src/bda/__init__.py src/bda/__init__.py
COPY src/bda/engine src/bda/engine
COPY src/bda/mcp_server src/bda/mcp_server
COPY data/synthetic data/synthetic
COPY config/mcp_tenants.json config/mcp_tenants.json
RUN useradd --uid 10001 --no-create-home app && chown -R app /app
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn bda.mcp_server.app:app --host 0.0.0.0 --port ${PORT} --proxy-headers --no-server-header"]
