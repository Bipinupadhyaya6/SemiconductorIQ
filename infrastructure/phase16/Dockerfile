# run.py prepares a temporary source-only context. Never build from the repo root.
ARG PYTHON_VERSION=3.12
FROM python:${PYTHON_VERSION}-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 HOME=/tmp
WORKDIR /app
COPY requirements.txt ./
RUN python -m pip install --no-cache-dir --only-binary=:all: -r requirements.txt && python -m pip check
COPY source/ ./
RUN mkdir -p machine_learning/secom_api/local machine_learning/evaluation /reports /review-store && chown 10001:10001 /review-store \
    && chmod -R a+rX /app
USER 10001:10001
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "backend.quality_console:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
