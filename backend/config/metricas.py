import os
import time

from django.http import HttpResponse
from django.views.decorators.http import require_GET
from prometheus_client import CONTENT_TYPE_LATEST, REGISTRY, CollectorRegistry, Histogram, generate_latest
from prometheus_client.multiprocess import MultiProcessCollector

LATENCIA = Histogram("api_latencia_segundos", "Tempo de resposta da API, em segundos.", ["rota", "status"])


class LatenciaMiddleware:
    # Mede o tempo de cada requisição da API.
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        inicio = time.perf_counter()
        response = self.get_response(request)
        duracao = time.perf_counter() - inicio

        # A rota declarada no urls.py agrupa os IDs: /api/vacinas/1/ e /api/vacinas/2/ são a mesma rota.
        if request.path.startswith("/api/"):
            rota = request.resolver_match.route if request.resolver_match else "inexistente"
            LATENCIA.labels(rota=rota, status=response.status_code).observe(duracao)

        return response


@require_GET
def exibir_metricas(request):
    registro = REGISTRY
    # Na implantação, o Gunicorn usa vários processos; as medições de todos são somadas.
    if "PROMETHEUS_MULTIPROC_DIR" in os.environ:
        registro = CollectorRegistry()
        MultiProcessCollector(registro)

    return HttpResponse(generate_latest(registro), content_type=CONTENT_TYPE_LATEST)
