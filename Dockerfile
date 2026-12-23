FROM python:3.13-slim
WORKDIR /app
COPY src src
COPY data data
CMD ["python", "src/web.py"]
