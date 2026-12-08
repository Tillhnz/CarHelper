FROM python:3.15-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1

# Texterkennung für das Einlesen des Fahrzeugscheins
RUN apt-get update \
    && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-deu tesseract-ocr-eng \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

# Der Dienst läuft ohne Root-Rechte
RUN useradd --system --uid 10001 --no-create-home carhelper
USER carhelper

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
