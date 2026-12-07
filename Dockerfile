FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PATH="/opt/venv/bin:$PATH"

WORKDIR /srv/ilmo

RUN --mount=type=bind,source=docker-build.sh,target=/run/ilmo-build.sh \
    --mount=type=bind,source=requirements.txt,target=/run/ilmo-requirements.txt \
    /bin/sh /run/ilmo-build.sh

COPY config.py wsgi.py ./
COPY app/ ./app/
COPY routes.conf.sample ./routes.conf

ENV DATABASE_URL=sqlite:////var/lib/ilmo/app.db

USER 10001:10001
EXPOSE 62733

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD ["python", "-c", "from urllib.request import urlopen; urlopen('http://127.0.0.1:62733/', timeout=3).close()"]

CMD ["gunicorn", "--bind=0.0.0.0:62733", "--workers=1", "--timeout=20", "--worker-tmp-dir=/tmp", "--umask=0o077", "wsgi:server"]
