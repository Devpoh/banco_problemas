"""Contadores de la campana: lo que está esperando a quien reparte o revisa."""

from typing import Any

from django.http import HttpRequest
from django.urls import reverse

from banco.problemas import consultas
from banco.problemas.permisos import puede_entrar_a_revision

TEXTOS_TAREA = {
    consultas.BANDEJA_SIN_ASIGNAR: "{cantidad} sin asignar",
    consultas.BANDEJA_INICIAL: "{cantidad} por revisar",
    consultas.BANDEJA_SOLICITUDES: "Solicitudes de tesis por decidir: {cantidad}",
}


def tareas(request: HttpRequest) -> dict[str, Any]:
    usuario: Any = getattr(request, "user", None)
    # Sin consultas para visitantes y miembros, que no tienen nada que repartir ni revisar.
    if usuario is None or not puede_entrar_a_revision(usuario):
        return {}
    cola = reverse("cola_revision")
    pendientes = consultas.tareas_de(usuario)
    return {
        "tareas": [
            {
                "texto": TEXTOS_TAREA[bandeja].format(cantidad=cantidad),
                "url": f"{cola}?bandeja={bandeja}",
            }
            for bandeja, cantidad in pendientes
        ],
        "total_tareas": sum(cantidad for _, cantidad in pendientes),
    }
