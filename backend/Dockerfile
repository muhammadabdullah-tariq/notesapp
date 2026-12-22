FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1
WORKDIR /app

# Copy requirements first so this layer is cached until they change.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .

# Do not run the API as root.
RUN useradd --no-create-home appuser
USER appuser

EXPOSE 5000
HEALTHCHECK --interval=10s --timeout=5s --retries=5 --start-period=10s \
  CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:5000/api/health', timeout=4)"

# gunicorn is a production server; the mid-term used Flask's development server.
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "2", "--worker-tmp-dir", "/dev/shm", "app:app"]
