FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOME=/tmp \
    GUI_HOST=0.0.0.0 \
    GUI_PORT=18112

WORKDIR /app
COPY frontierforge ./frontierforge
COPY gui/__init__.py ./gui/__init__.py
COPY gui/backend ./gui/backend
COPY gui/frontend ./gui/frontend
COPY gui/repo.json ./gui/repo.json

RUN addgroup --system --gid 10001 app \
    && adduser --system --uid 10001 --ingroup app app
USER 10001:10001

EXPOSE 18112
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:18112/api/health', timeout=2)" || exit 1

CMD ["python", "-m", "gui.backend.server", "--host", "0.0.0.0", "--port", "18112"]
