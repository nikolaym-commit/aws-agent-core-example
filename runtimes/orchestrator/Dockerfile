FROM public.ecr.aws/docker/library/python:3.13-slim

WORKDIR /app


RUN apt-get update \
    && apt-get install -y --no-install-recommends gcc \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ /app/

ENV PYTHONUNBUFFERED=1

EXPOSE 8080

CMD ["python", "main.py"]
