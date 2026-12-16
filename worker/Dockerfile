FROM python:3.12-slim-bookworm
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 ANONYMIZED_TELEMETRY=false
RUN useradd -m -u 1000 agent && mkdir -p /app /data && chown -R agent:agent /app /data
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY jobbot.py .
USER agent
VOLUME /data
CMD ["python", "jobbot.py", "daemon"]
