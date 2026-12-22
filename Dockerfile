FROM python:3.11-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 DATA_DIR=/app/data
COPY requirements.txt ./
RUN python -m pip install -q --no-cache-dir -r requirements.txt
COPY bot.py catalog.py game_v2.py start_v2.py check_v2.py ./
RUN mkdir -p /app/data && python -m py_compile catalog.py game_v2.py start_v2.py && python -c "import aiogram, aiohttp, dotenv" && python catalog.py && python check_v2.py
CMD ["python", "start_v2.py"]
