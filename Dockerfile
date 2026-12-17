FROM python:3.11.14-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && groupadd --gid 10001 robonav \
    && useradd --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin robonav \
    && mkdir /artifacts \
    && chown 10001:10001 /artifacts

COPY robonav/ robonav/
COPY maps/ maps/
COPY scenarios/ scenarios/
USER 10001:10001
EXPOSE 8765
ENTRYPOINT ["python", "-m", "robonav"]
CMD ["--help"]
