FROM python:3.13-slim

WORKDIR /app

# 先只拷贝依赖清单并安装，利用 Docker 层缓存
COPY pyproject.toml ./
RUN pip install --no-cache-dir .

# 再拷贝源码
COPY src/ ./src/

EXPOSE 8000

CMD ["uvicorn", "main:app", "--app-dir", "src", "--host", "0.0.0.0", "--port", "8000"]
