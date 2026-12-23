FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=5000 \
    DATABASE_PATH=/app/instance/contacts.db \
    UPLOAD_FOLDER=/app/uploads

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY app.py database.py ./
COPY templates ./templates
COPY static ./static

# Create persistent directories
RUN mkdir -p /app/instance /app/uploads

VOLUME ["/app/instance", "/app/uploads"]

EXPOSE 5000

CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "2", "--threads", "4", "app:app"]

