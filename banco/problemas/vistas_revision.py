"""Vistas de quien revisa: la cola y las decisiones sobre cada propuesta."""

from collections.abc import Callable
from copy import copy
from typing import Any, cast

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from banco.cuentas.models import Usuario
from banco.cuentas.roles import Rol
from banco.problemas import consultas, servicios_revision
from banco.problemas.flujo import (
    ESTADOS_ABIERTOS,
    Estado,
    TransicionInvalida,
    destinos_de_seguimiento,
)
from banco.problemas.formularios import FusionForm, MotivoForm, RechazoForm, RevisionForm
from banco.problemas.models import Problema
from banco.problemas.permisos import puede_entrar_a_revision, puede_revisar, puede_ver
from banco.problemas.validadores import DatoInvalido

MENSAJE_GUARDADA = "Cambios guardados."
MENSAJE_APROBADA = "Propuesta aprobada y publicada."
MENSAJE_DEVUELTA = "Propuesta devuelta al autor."
MENSAJE_RECHAZADA = "Propuesta rechazada."
MENSAJE_FUSIONADA = "Propuesta fusionada."
MENSAJE_SEGUIMIENTO = "Seguimiento actualizado."
ALCANCE_ADMIN = "todas las instituciones"
CAMPO_APROBAR = "aprobar"
CAMPO_DESTINO = "destino"
CAMPO_BUSCAR = "buscar"
PREFIJO_DEVOLVER = "devolver"
PREFIJO_RECHAZAR = "rechazar"
PREFIJO_FUSION = "fusion"
TEXTO_SEGUIMIENTO: dict[str, str] = {
    Estado.DISPONIBLE.value: "Volver a disponible",
    Estado.EN_DESARROLLO.value: "Marcar en desarrollo",
    Estado.RESUELTO.value: "Marcar como resuelto",
}


def _revisable(request: HttpRequest, pk: int) -> tuple[Usuario, Problema]:
    # `login_required` ya garantizó que no es anónimo.
    usuario = cast(Usuario, request.user)
    problema = get_object_or_404(consultas.ficha_de_revision(), pk=pk)
    # Lo que no se puede ver no se revela: ni siquiera se admite que existe.
    if not puede_ver(usuario, problema):
        raise Http404
    if not puede_revisar(usuario, problema):
        raise PermissionDenied
    return usuario, problema


def _url_seguimiento(request: HttpRequest) -> str:
    return request.build_absolute_uri(reverse("mis_propuestas"))


def _texto_buscado(request: HttpRequest) -> str:
    texto = request.POST.get(CAMPO_BUSCAR) or request.GET.get(CAMPO_BUSCAR, "")
    # PostgreSQL rechaza el carácter nulo: sin quitarlo, la URL tumbaría la página.
    return texto.replace("\x00", "").strip()


def _pantalla(
    request: HttpRequest,
    problema: Problema,
    *,
    edicion: RevisionForm | None = None,
    devolver: MotivoForm | None = None,
    rechazar: RechazoForm | None = None,
    fusion: FusionForm | None = None,
) -> HttpResponse:
    """Cada formulario se muestra solo si el estado admite esa decisión."""
    pendiente = problema.estado == Estado.PENDIENTE
    if edicion is None and problema.estado in ESTADOS_ABIERTOS:
        # Una copia: un envío inválido no debe cambiar la ficha que se muestra.
        edicion = RevisionForm(instance=copy(problema))
    contexto: dict[str, Any] = {
        "problema": problema,
        "edicion": edicion,
        "pendiente": pendiente,
        "esperando_autor": problema.estado == Estado.DEVUELTA,
        "seguimiento": [
            {"valor": destino.value, "texto": TEXTO_SEGUIMIENTO[destino.value]}
            for destino in destinos_de_seguimiento(problema.estado)
        ],
    }
    if pendiente:
        buscar = _texto_buscado(request)
        fusion = fusion or FusionForm(problema=problema, prefix=PREFIJO_FUSION, buscar=buscar)
        contexto |= {
            "devolver": devolver or MotivoForm(prefix=PREFIJO_DEVOLVER),
            "rechazar": rechazar or RechazoForm(prefix=PREFIJO_RECHAZAR),
            "fusion": fusion,
            "buscar": buscar,
            "hay_candidatas": consultas.candidatas_a_principal(problema).exists(),
        }
    return render(request, "problemas/revisar.html", contexto)


def _decidir(
    request: HttpRequest,
    problema: Problema,
    mensaje: str,
    accion: Callable[..., Problema],
    *argumentos: Any,
    volver_a_la_ficha: bool = False,
) -> HttpResponse:
    try:
        accion(*argumentos)
    except (TransicionInvalida, DatoInvalido) as error:
        messages.error(request, str(error))
        return redirect("revisar", problema.pk)
    messages.success(request, mensaje)
    return redirect("revisar", problema.pk) if volver_a_la_ficha else redirect("cola_revision")


@login_required
def cola_revision(request: HttpRequest) -> HttpResponse:
    usuario = cast(Usuario, request.user)
    if not puede_entrar_a_revision(usuario):
        raise PermissionDenied
    nombre = request.GET.get("bandeja", consultas.BANDEJA_INICIAL)
    if nombre not in consultas.BANDEJAS:
        nombre = consultas.BANDEJA_INICIAL
    pagina = Paginator(
        consultas.cola_de(usuario, nombre), consultas.FILAS_POR_PAGINA_COLA
    ).get_page(request.GET.get("pagina"))
    alcance = ALCANCE_ADMIN if usuario.rol == Rol.ADMIN else usuario.institucion.nombre
    return render(
        request,
        "problemas/cola.html",
        {
            "pagina": pagina,
            "bandejas": consultas.BANDEJAS,
            "actual": nombre,
            "bandeja": consultas.BANDEJAS[nombre],
            "inicial": consultas.BANDEJA_INICIAL,
            "alcance": alcance,
        },
    )


@login_required
def revisar_propuesta(request: HttpRequest, pk: int) -> HttpResponse:
    usuario, problema = _revisable(request, pk)
    if request.method != "POST":
        return _pantalla(request, problema)
    formulario = RevisionForm(request.POST, instance=copy(problema))
    if not formulario.is_valid():
        return _pantalla(request, problema, edicion=formulario)
    aprobar = CAMPO_APROBAR in request.POST
    try:
        if aprobar:
            servicios_revision.editar_y_aprobar(
                problema.pk, usuario, formulario.cleaned_data, _url_seguimiento(request)
            )
        else:
            servicios_revision.editar(problema.pk, usuario, formulario.cleaned_data)
    except (TransicionInvalida, DatoInvalido) as error:
        # Se queda en la ficha para no perder lo escrito.
        formulario.add_error(None, str(error))
        return _pantalla(request, problema, edicion=formulario)
    if aprobar:
        messages.success(request, MENSAJE_APROBADA)
        return redirect("cola_revision")
    messages.success(request, MENSAJE_GUARDADA)
    return redirect("revisar", problema.pk)


@login_required
@require_POST
def devolver_propuesta(request: HttpRequest, pk: int) -> HttpResponse:
    usuario, problema = _revisable(request, pk)
    formulario = MotivoForm(request.POST, prefix=PREFIJO_DEVOLVER)
    if not formulario.is_valid():
        return _pantalla(request, problema, devolver=formulario)
    return _decidir(
        request,
        problema,
        MENSAJE_DEVUELTA,
        servicios_revision.devolver,
        problema.pk,
        usuario,
        formulario.cleaned_data["motivo"],
        _url_seguimiento(request),
    )


@login_required
@require_POST
def rechazar_propuesta(request: HttpRequest, pk: int) -> HttpResponse:
    usuario, problema = _revisable(request, pk)
    formulario = RechazoForm(request.POST, prefix=PREFIJO_RECHAZAR)
    if not formulario.is_valid():
        return _pantalla(request, problema, rechazar=formulario)
    return _decidir(
        request,
        problema,
        MENSAJE_RECHAZADA,
        servicios_revision.rechazar,
        problema.pk,
        usuario,
        formulario.cleaned_data["motivo"],
        _url_seguimiento(request),
    )


@login_required
@require_POST
def fusionar_propuesta(request: HttpRequest, pk: int) -> HttpResponse:
    usuario, problema = _revisable(request, pk)
    formulario = FusionForm(
        request.POST, problema=problema, prefix=PREFIJO_FUSION, buscar=_texto_buscado(request)
    )
    if not formulario.is_valid():
        return _pantalla(request, problema, fusion=formulario)
    return _decidir(
        request,
        problema,
        MENSAJE_FUSIONADA,
        servicios_revision.fusionar,
        problema.pk,
        formulario.cleaned_data["principal"].pk,
        usuario,
        _url_seguimiento(request),
    )


@login_required
@require_POST
def cambiar_seguimiento(request: HttpRequest, pk: int) -> HttpResponse:
    usuario, problema = _revisable(request, pk)
    return _decidir(
        request,
        problema,
        MENSAJE_SEGUIMIENTO,
        servicios_revision.cambiar_seguimiento,
        problema.pk,
        usuario,
        request.POST.get(CAMPO_DESTINO, ""),
        _url_seguimiento(request),
        volver_a_la_ficha=True,
    )
