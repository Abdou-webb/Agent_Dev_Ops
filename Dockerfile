FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements*.txt ./
RUN pip install --no-cache-dir -r requirements-web.txt
COPY agent agent
COPY scripts scripts
COPY migrations migrations
COPY alembic.ini ./
COPY web web
USER 10001:10001
CMD ["python", "-m", "agent.web"]
