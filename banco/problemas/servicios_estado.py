"""Estado de un problema publicado: lo calculan sus partes y, si cambia, queda anotado."""

from functools import partial

from django.db import transaction

from banco.cuentas.models import Usuario
from banco.problemas import correos
from banco.problemas.flujo import ESTADOS_PUBLICOS, estado_por_partes, validar_transicion
from banco.problemas.models import Evento, Parte, Problema
from banco.problemas.servicios import registrar
from banco.problemas.servicios_partes import niveles_de


def recalcular(problema: Problema, actor: Usuario, url_aviso: str | None = None) -> bool:
    """Pone el estado que piden las partes. Quien llama ya bloqueó el problema.

    Lo no publicado no se toca (sus partes son sugerencias) y, si el estado no cambia, no se
    guarda, anota ni avisa nada. Con `url_aviso` el autor recibe el aviso del nuevo estado.
    """
    if problema.estado not in ESTADOS_PUBLICOS:
        return False
    nuevo = estado_por_partes(
        Parte.objects.filter(problema=problema).values_list("estado", flat=True)
    )
    if nuevo is None or nuevo == problema.estado:
        return False
    validar_transicion(
        problema.estado,
        nuevo,
        niveles=niveles_de(problema),
        num_tematicas=problema.tematicas.count(),
    )
    problema.estado = nuevo.value
    problema.save()
    registrar(problema, Evento.Tipo.SEGUIMIENTO, actor, detalle=str(problema.get_estado_display()))
    if url_aviso is not None:
        transaction.on_commit(partial(correos.avisar_decision, problema.pk, url_aviso))
    return True
