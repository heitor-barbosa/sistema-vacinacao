FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PROMETHEUS_MULTIPROC_DIR=/tmp/metricas

WORKDIR /app

COPY requirements.txt .
RUN pip install --require-hashes --only-binary :all: --no-deps -r requirements.txt && pip check

COPY manage.py ./
COPY bot/ bot/
COPY config/ config/
COPY contas/ contas/
COPY usuarios/ usuarios/
COPY vacinacao/ vacinacao/

RUN useradd --create-home --uid 1000 app && chown -R app /app
USER app

EXPOSE 8000

# PORT e GUNICORN_WORKERS podem ser definidos pela hospedagem.
# As migrations são aplicadas a cada inicialização, antes de servir a API.
# A pasta das métricas, compartilhada pelos processos do Gunicorn, começa vazia.
CMD ["sh", "-c", "rm -rf $PROMETHEUS_MULTIPROC_DIR && mkdir -p $PROMETHEUS_MULTIPROC_DIR && python manage.py migrate --noinput && exec gunicorn config.wsgi:application --bind 0.0.0.0:${PORT:-8000} --workers ${GUNICORN_WORKERS:-2} --access-logfile -"]
