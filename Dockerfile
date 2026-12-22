# The container an agent works in. It holds dbt and Python, and nothing from tasks/.
FROM python:3.12-slim
RUN pip install --no-cache-dir uv
WORKDIR /opt/gbw
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project && rm pyproject.toml uv.lock
ENV PATH="/opt/gbw/.venv/bin:$PATH" HOME=/tmp
WORKDIR /work
