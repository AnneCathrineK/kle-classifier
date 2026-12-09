FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/cache/huggingface

WORKDIR /app

# CPU-only torch, like CI: the default wheel pulls in several GB of CUDA libraries.
COPY requirements.lock.txt .
RUN pip install -r requirements.lock.txt --extra-index-url https://download.pytorch.org/whl/cpu

COPY app ./app
COPY scripts ./scripts
COPY --chmod=755 docker-entrypoint.sh .

# data/ and the model cache are volumes (see docker-compose.yml); the app user owns both.
RUN useradd --create-home app \
    && mkdir -p data /cache/huggingface \
    && chown app data /cache/huggingface
USER app

EXPOSE 8000
CMD ["./docker-entrypoint.sh"]
