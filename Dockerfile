FROM python:3.12-slim

# Hindari pembuatan file .pyc dan pastikan log langsung ter-flush ke stdout
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Install dependensi sistem minimal (jika diperlukan driver/build)
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Copy dan install library Python terlebih dahulu untuk memanfaatkan Docker layer cache
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy seluruh source code aplikasi
COPY . .

CMD ["python", "-u", "main.py"]
