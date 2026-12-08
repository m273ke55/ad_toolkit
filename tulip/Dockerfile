FROM python:3.12-slim

RUN pip install --no-cache-dir flask==3.1.0 dpkt==1.9.8

WORKDIR /app
COPY tulip.py /app/tulip.py

EXPOSE 3337
CMD ["python3", "/app/tulip.py"]
