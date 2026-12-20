# Необязательно: хостинг может собрать проект сам. Dockerfile гарантирует Python 3.11.9.
FROM python:3.11.9-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN mkdir -p /app/data
EXPOSE 8080
CMD ["python", "main.py"]
