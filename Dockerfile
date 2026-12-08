FROM python:3.12-slim-bookworm

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN mkdir -p /var/lib/wiremit \
    && touch /var/lib/wiremit/.keep \
    && chown -R 10001:10001 /var/lib/wiremit

COPY app.py database.py fees.py schema.sql seed.sql queries.sql ./

USER 10001:10001
EXPOSE 8000
CMD ["python", "-m", "app", "--host", "0.0.0.0"]
