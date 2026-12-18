FROM python:3.12-slim

# Run as a normal user, never root (server security)
RUN useradd --create-home --uid 10001 appuser
WORKDIR /app

# Install libraries first so Docker can reuse this layer when only code changes
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .
USER appuser

EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/health', timeout=2)"

# No DATABASE_URL here: secrets are passed in at runtime, never baked into the image
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "2", "--access-logfile", "-", "app:app"]
