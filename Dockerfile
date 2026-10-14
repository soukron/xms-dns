FROM python:3.11-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

ARG XMS_DNS_VERSION
RUN pip install --no-cache-dir "xms-dns==${XMS_DNS_VERSION}"

EXPOSE 8080

CMD ["xms-dns-server"]
