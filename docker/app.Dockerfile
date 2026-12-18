# The store: the real Lambda handler behind the local HTTP server,
# with the in-memory store (no AWS needed).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOST=0.0.0.0 \
    PORT=8000

WORKDIR /srv
COPY app/ app/

# Run as a non-root user.
RUN useradd --uid 10001 --no-create-home store
USER 10001

EXPOSE 8000
HEALTHCHECK --interval=5s --timeout=3s --retries=10 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/health', timeout=2)"

CMD ["python", "app/local_server.py"]
