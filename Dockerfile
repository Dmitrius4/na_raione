FROM python:3.11-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1
ENV DATA_DIR=/app/data

COPY requirements.txt .

RUN python -m pip install --no-cache-dir -r requirements.txt

RUN python -c "import aiogram; import aiohttp; import dotenv; print('Dependencies OK')"

COPY . .

RUN mkdir -p /app/data

CMD ["python", "bot.py"]
