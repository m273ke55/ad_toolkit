FROM python:3.12-slim

RUN pip install --no-cache-dir flask==3.1.0 requests==2.32.3

WORKDIR /app
COPY jury.py /app/jury.py

EXPOSE 8080 31337
CMD ["python3", "/app/jury.py"]
