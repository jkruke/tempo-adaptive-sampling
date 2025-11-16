# This Dockerfile is based on best practices described at https://testdriven.io/blog/docker-best-practices/

FROM python:3.12.11-slim AS builder

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

RUN apt-get update && \
    apt-get install -y --no-install-recommends gcc

COPY requirements.txt .
RUN pip wheel --no-cache-dir --no-deps --wheel-dir /app/wheels -r requirements.txt


FROM python:3.12.11-slim

WORKDIR /app

COPY --from=builder /app/wheels /wheels
COPY --from=builder /app/requirements.txt .

RUN pip install --no-cache /wheels/*

RUN addgroup --system app && adduser --system --group app
RUN chown -R app:app /app
USER app

ENV DATA_DIR=data
RUN mkdir "$DATA_DIR"
COPY sampler.py .
COPY sampler_lib/ ./sampler_lib/
COPY jaeger_idl_proto/ ./jaeger_idl_proto/

ENV SERVER_PORT=5317
ENV COLLECTOR_DATA_FILE=$DATA_DIR/sampling-data.csv
ENV LATENCY_STRATEGY_ENABLED=false
ENV FREQUENCY_STRATEGY_ENABLED=false

EXPOSE $SERVER_PORT

ENTRYPOINT ["python", "sampler.py"]
