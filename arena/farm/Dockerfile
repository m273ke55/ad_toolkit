FROM python:3.12-slim

RUN pip install --no-cache-dir flask==3.1.0 requests==2.32.3 pyjwt==2.10.1

WORKDIR /app
COPY farm.py /app/farm.py

EXPOSE 8888
CMD ["python3", "/app/farm.py"]
