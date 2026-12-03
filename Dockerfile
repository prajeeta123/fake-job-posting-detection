FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1
ENV STREAMLIT_SERVER_HEADLESS=true
ENV STREAMLIT_SERVER_ADDRESS=0.0.0.0
ENV STREAMLIT_SERVER_PORT=8501
ENV STREAMLIT_BROWSER_GATHER_USAGE_STATS=false
ENV STREAMLIT_CLIENT_SHOW_ERROR_DETAILS=false
ENV SCAMLENS_AUTH_DB=/app/data/scamlens_auth.sqlite3
ENV SCAMLENS_DEMO_MODE=false

WORKDIR /app

RUN addgroup --system scamlens && adduser --system --ingroup scamlens scamlens

COPY requirements.txt .
RUN pip install --no-cache-dir --disable-pip-version-check -r requirements.txt

COPY --chown=scamlens:scamlens app.py ./
COPY --chown=scamlens:scamlens frontend ./frontend
COPY --chown=scamlens:scamlens src ./src
COPY --chown=scamlens:scamlens utils ./utils
COPY --chown=scamlens:scamlens assets ./assets
COPY --chown=scamlens:scamlens models ./models

RUN mkdir -p /app/data /app/logs && chown -R scamlens:scamlens /app

USER scamlens

EXPOSE 8501
HEALTHCHECK --interval=30s --timeout=10s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8501/_stcore/health', timeout=5)"

CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.port=8501"]
