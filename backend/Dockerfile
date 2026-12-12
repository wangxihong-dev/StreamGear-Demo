# ============================================================
# StreamGear 后端镜像（内网构建）
# 构建时通过 --build-arg PIP_INDEX_URL 指向内网 PyPI 镜像
#   docker build -t streamgear-backend ./backend \
#     --build-arg PIP_INDEX_URL=https://pypi.org/simple
# ============================================================
FROM python:3.13-slim

# pyzbar 运行需要 zbar 原生库
RUN apt-get update \
    && apt-get install -y --no-install-recommends libzbar0 libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

ARG PIP_INDEX_URL=https://pypi.org/simple
ENV PIP_INDEX_URL=${PIP_INDEX_URL} \
    PIP_TRUSTED_HOST="" \
    PIP_NO_CACHE_DIR=1 \
    PYTHONUNBUFFERED=1 \
    TZ=Asia/Shanghai

# constraints.txt 锁定 paddleocr/paddlex 传递依赖（详见 SETUP-NOTES.md）
COPY requirements.txt constraints.txt ./
RUN pip install -r requirements.txt -c constraints.txt

# 仅复制应用代码（模型、照片、数据库均通过卷挂载，不打进镜像）
COPY app ./app
COPY alembic.ini ./alembic.ini
COPY alembic ./alembic

# 容器内目录（uploads 与 models 由 compose 挂载覆盖）
RUN mkdir -p /app/uploads /app/models/paddleocr

EXPOSE 8000
# 迁移由 docker-compose command 在启动时执行（alembic upgrade head 幂等）
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
