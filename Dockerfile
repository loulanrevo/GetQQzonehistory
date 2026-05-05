FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt ./
COPY app/ ./app/
COPY assets/ ./assets/
COPY run.py ./

RUN python -m venv /app/.venv && \
    /app/.venv/bin/pip install -i https://mirrors.aliyun.com/pypi/simple/ --upgrade pip && \
    /app/.venv/bin/pip install -i https://mirrors.aliyun.com/pypi/simple/ -r requirements.txt

RUN apt-get update && apt-get install -y libgtk-3-0 nginx && \
    rm /etc/nginx/sites-enabled/default

COPY nginx.conf /etc/nginx/conf.d/default.conf

ENV PATH="/app/.venv/bin:$PATH"
ENV FLET_SERVER_PORT=8000

EXPOSE 80

CMD service nginx start && python run.py
