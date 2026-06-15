# Single image used by BOTH the api and worker services (same code, different command).
#
# python:3.12-slim is a good default: small, but with enough libc for asyncpg/bcrypt
# wheels to install without a compiler. (alpine would force building those from source.)
FROM python:3.12-slim

# Faster, cleaner Python in containers:
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /code

# Copy requirements FIRST and install — this layer is cached and only rebuilds when
# requirements.txt changes, not on every code edit. Classic Docker layer-caching win.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Now copy the app code.
COPY . .

EXPOSE 8000

# Default command (overridden per-service in docker-compose.yml).
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
