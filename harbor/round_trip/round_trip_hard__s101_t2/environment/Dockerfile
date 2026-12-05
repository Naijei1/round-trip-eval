FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN mkdir -p /app/output /app/data
COPY world.db /app/data/world.db
COPY rt-sql /usr/local/bin/rt-sql
RUN chmod 0444 /app/data/world.db && chmod 0755 /usr/local/bin/rt-sql
WORKDIR /app
