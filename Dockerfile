FROM python:3.12.13-slim-bookworm
WORKDIR /app
RUN mkdir /data && chown 10001:10001 /data
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
COPY app.py dbtool.py schema.sql index.html ./
USER 10001:10001
CMD ["python", "app.py"]
