FROM python:3.11-slim

WORKDIR /app

# 安装 uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

# 先拷贝依赖文件，利用缓存
COPY requirements.txt .

# 用 uv 安装依赖（带代理）
ENV HTTP_PROXY=http://127.0.0.1:7890
ENV HTTPS_PROXY=http://127.0.0.1:7890
RUN uv pip install --system --no-cache -r requirements.txt
ENV HTTP_PROXY=
ENV HTTPS_PROXY=

# 拷贝代码
COPY . .

CMD ["python", "main.py"]
