# The test runner: Pytest + Playwright with Chromium already installed.
# The image tag matches the Playwright version in requirements-dev.txt.
FROM mcr.microsoft.com/playwright/python:v1.49.1-noble

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    API_URL=http://app:8000 \
    WEB_URL=http://app:8000

WORKDIR /tests
COPY requirements-dev.txt .
RUN pip install --no-cache-dir -r requirements-dev.txt

COPY pyproject.toml .
COPY app/ app/
COPY tests/ tests/

# API and UI tests by default; pass other pytest arguments to override,
# e.g. `docker compose run tests -m smoke`.
ENTRYPOINT ["pytest"]
CMD ["-m", "api or ui", "--junitxml=reports/results.xml", "--tracing", "retain-on-failure", "--screenshot", "only-on-failure"]
