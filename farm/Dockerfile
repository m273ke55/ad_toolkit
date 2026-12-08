FROM python:3.11-slim

WORKDIR /app

COPY server/requirements.txt /app/server/requirements.txt
RUN pip install --no-cache-dir -r /app/server/requirements.txt

COPY server /app/server
COPY client /app/client

ENV FLASK_APP=/app/server/standalone.py
ENV PYTHONUNBUFFERED=1

EXPOSE 5000

CMD ["python3", "-m", "flask", "run", "--host", "0.0.0.0", "--port", "5000", "--with-threads"]
