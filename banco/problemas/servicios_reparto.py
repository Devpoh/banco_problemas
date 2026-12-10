"""El admin reparte: decide quién revisa cada propuesta y queda anotado en el historial."""

from functools import partial

from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import Http404

from banco.cuentas.models import Usuario
from banco.problemas import correos
from banco.problemas.flujo import validar_asignacion
from banco.problemas.models import Evento, Problema
from banco.problemas.permisos import es_autor, puede_asignar, puede_recibir
from banco.problemas.servicios import registrar
from banco.problemas.validadores import DatoInvalido

ERROR_DESTINATARIO = "Esa persona no puede revisar esta propuesta."
ERROR_PROPIA = (
    "Esa persona es quien envió la propuesta. Confirma si quieres asignársela igualmente."
)


@transaction.atomic
def asignar(
    problema_id: int,
    admin: Usuario,
    destinatario_id: int,
    url_revision: str,
    *,
    confirmada_propia: bool = False,
) -> Problema:
    if not puede_asignar(admin):
        raise PermissionDenied
    problema = Problema.objects.select_for_update().filter(pk=problema_id).first()
    if problema is None:
        raise Http404
    validar_asignacion(problema.estado)
    destinatario = Usuario.objects.filter(pk=destinatario_id).first()
    if destinatario is None or not puede_recibir(destinatario, problema):
        raise DatoInvalido(ERROR_DESTINATARIO)
    if es_autor(destinatario, problema) and not confirmada_propia:
        raise DatoInvalido(ERROR_PROPIA)
    # Repetir la misma asignación no ensucia el historial ni vuelve a enviar correo.
    if problema.asignado_id == destinatario.pk:
        return problema
    problema.asignado = destinatario
    # Sin tocar `actualizado`: el catálogo ordena por él y repartir no es una novedad pública.
    problema.save(update_fields=["asignado"])
    registrar(problema, Evento.Tipo.ASIGNADA, admin, destinatario=destinatario)
    transaction.on_commit(
        partial(correos.avisar_asignacion, problema.pk, destinatario.pk, url_revision)
    )
    return problema
