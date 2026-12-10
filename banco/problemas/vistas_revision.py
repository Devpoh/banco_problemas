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
from django.utils import timezone
from django.views.decorators.http import require_POST

from banco.cuentas.models import Usuario
from banco.cuentas.roles import Rol
from banco.problemas import consultas, consultas_reparto, servicios_reparto, servicios_revision
from banco.problemas.flujo import (
    ESTADOS_ABIERTOS,
    ESTADOS_ASIGNABLES,
    ESTADOS_PUBLICOS,
    PLAZO_REVISION_DIAS,
    Estado,
    TransicionInvalida,
)
from banco.problemas.formularios import (
    AsignarForm,
    FusionForm,
    MotivoForm,
    RechazoForm,
    RevisionForm,
)
from banco.problemas.formularios_errores import Aviso, errores_de, errores_de_partes
from banco.problemas.formularios_partes import filas_de, formulario_de_partes
from banco.problemas.models import Evento, Problema
from banco.problemas.permisos import (
    puede_asignar,
    puede_entrar_a_revision,
    puede_revisar,
    puede_ver,
)
from banco.problemas.validadores import AdjuntoInvalido, DatoInvalido

MENSAJE_ASIGNADA = "Propuesta asignada."
# Pasos que da el autor: en una propuesta anónima no se dice quién fue.
EVENTOS_DEL_AUTOR = frozenset({Evento.Tipo.CORREGIDA, Evento.Tipo.SIN_ASIGNAR})
MENSAJE_GUARDADA = "Cambios guardados."
MENSAJE_APROBADA = "Propuesta aprobada y publicada."
MENSAJE_DEVUELTA = "Propuesta devuelta al autor."
MENSAJE_RECHAZADA = "Propuesta rechazada."
MENSAJE_FUSIONADA = "Propuesta fusionada."
ALCANCE_ADMIN = "todas las instituciones"
CAMPO_APROBAR = "aprobar"
CAMPO_DESTINO = "destino"
CAMPO_BUSCAR = "buscar"
PREFIJO_DEVOLVER = "devolver"
PREFIJO_RECHAZAR = "rechazar"
PREFIJO_FUSION = "fusion"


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


def _reparto(problema: Problema, asignar: AsignarForm | None) -> dict[str, Any]:
    """Lo que solo ve quien reparte: a quién asignar y el historial con fechas y horas."""
    historial = [
        {
            "evento": evento,
            "oculto": problema.anonimo and evento.tipo in EVENTOS_DEL_AUTOR,
        }
        for evento in consultas_reparto.historial_de(problema)
    ]
    if asignar is None and problema.estado in ESTADOS_ASIGNABLES:
        asignar = AsignarForm(problema=problema, initial={"destinatario": problema.asignado_id})
    return {"reparte": True, "asignar": asignar, "historial": historial}


def _formulario_de_partes(problema: Problema, datos: Any = None) -> Any:
    """Sin partes todavía, la primera sale con el título del problema."""
    return formulario_de_partes(problema, datos, sugerir_titulo=not problema.partes.all())


def _errores(contexto: dict[str, Any]) -> list[Aviso]:
    """Todo lo que falló en la pantalla; lo que no se pinta no está en el contexto."""
    asignar = contexto.get("asignar")
    fusion = errores_de(contexto.get("fusion"), "Fusionar")
    # Sin candidatas no se pintan sus campos: el aviso sale, pero sin enlace.
    if not contexto.get("hay_candidatas"):
        fusion = [Aviso(error.texto, "") for error in fusion]
    return [
        *errores_de(contexto["edicion"]),
        *errores_de_partes(contexto["partes"]),
        *errores_de(contexto.get("devolver"), "Devolver"),
        *errores_de(contexto.get("rechazar"), "Rechazar"),
        *fusion,
        # Su error general se resuelve en el desplegable de a quién asignar.
        *errores_de(asignar, "Reparto", asignar["destinatario"].auto_id if asignar else ""),
    ]


def _pantalla(
    request: HttpRequest,
    problema: Problema,
    *,
    asignar: AsignarForm | None = None,
    edicion: RevisionForm | None = None,
    partes: Any = None,
    devolver: MotivoForm | None = None,
    rechazar: RechazoForm | None = None,
    fusion: FusionForm | None = None,
) -> HttpResponse:
    """Cada formulario se muestra solo si el estado admite esa decisión."""
    pendiente = problema.estado == Estado.PENDIENTE
    if edicion is None and problema.estado in ESTADOS_ABIERTOS:
        # Una copia: un envío inválido no debe cambiar la ficha que se muestra.
        edicion = RevisionForm(instance=copy(problema))
    if partes is None and edicion is not None:
        partes = _formulario_de_partes(problema)
    contexto: dict[str, Any] = {
        "problema": problema,
        "edicion": edicion,
        "partes": partes,
        "pendiente": pendiente,
        "esperando_autor": problema.estado == Estado.DEVUELTA,
        "publicado": problema.estado in ESTADOS_PUBLICOS,
    }
    usuario = cast(Usuario, request.user)
    if puede_asignar(usuario):
        contexto |= _reparto(problema, asignar)
    if pendiente:
        buscar = _texto_buscado(request)
        fusion = fusion or FusionForm(
            problema=problema, revisor=usuario, prefix=PREFIJO_FUSION, buscar=buscar
        )
        contexto |= {
            "devolver": devolver or MotivoForm(prefix=PREFIJO_DEVOLVER),
            "rechazar": rechazar or RechazoForm(prefix=PREFIJO_RECHAZAR),
            "fusion": fusion,
            "buscar": buscar,
            "hay_candidatas": consultas.candidatas_a_principal(problema, usuario).exists(),
        }
    contexto["errores"] = _errores(contexto)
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
    bandejas = consultas.bandejas_de(usuario)
    nombre = request.GET.get("bandeja", consultas.BANDEJA_INICIAL)
    if nombre not in bandejas:
        nombre = consultas.BANDEJA_INICIAL
    pagina = Paginator(
        consultas.cola_de(usuario, nombre), consultas.FILAS_POR_PAGINA_COLA
    ).get_page(request.GET.get("pagina"))
    ahora = timezone.now()
    consultas_reparto.marcar_plazos(pagina, ahora)
    alcance = ALCANCE_ADMIN if usuario.rol == Rol.ADMIN else usuario.institucion.nombre
    return render(
        request,
        "problemas/cola.html",
        {
            "pagina": pagina,
            "bandejas": bandejas,
            "actual": nombre,
            "bandeja": bandejas[nombre],
            "inicial": consultas.BANDEJA_INICIAL,
            "alcance": alcance,
            "reparte": puede_asignar(usuario),
            "ahora": ahora,
            "plazo": PLAZO_REVISION_DIAS,
        },
    )


@login_required
@require_POST
def asignar_propuesta(request: HttpRequest, pk: int) -> HttpResponse:
    usuario, problema = _revisable(request, pk)
    if not puede_asignar(usuario):
        raise PermissionDenied
    formulario = AsignarForm(request.POST, problema=problema)
    if not formulario.is_valid():
        return _pantalla(request, problema, asignar=formulario)
    try:
        servicios_reparto.asignar(
            problema.pk,
            usuario,
            formulario.cleaned_data["destinatario"].pk,
            request.build_absolute_uri(reverse("revisar", args=[problema.pk])),
            confirmada_propia=formulario.cleaned_data["confirmar_propia"],
        )
    except (TransicionInvalida, DatoInvalido) as error:
        formulario.add_error(None, str(error))
        return _pantalla(request, problema, asignar=formulario)
    messages.success(request, MENSAJE_ASIGNADA)
    return redirect("revisar", problema.pk)


@login_required
def revisar_propuesta(request: HttpRequest, pk: int) -> HttpResponse:
    usuario, problema = _revisable(request, pk)
    if request.method != "POST":
        return _pantalla(request, problema)
    formulario = RevisionForm(request.POST, request.FILES, instance=copy(problema))
    partes = _formulario_de_partes(problema, request.POST)
    # Se validan los dos: así un error en uno no oculta los del otro.
    if not all([formulario.is_valid(), partes.is_valid()]):
        return _pantalla(request, problema, edicion=formulario, partes=partes)
    aprobar = CAMPO_APROBAR in request.POST
    filas = filas_de(partes)
    documentos = (
        formulario.cleaned_data["adjuntos"],
        [adjunto.pk for adjunto in formulario.cleaned_data["quitar"]],
    )
    try:
        if aprobar:
            servicios_revision.editar_y_aprobar(
                problema.pk,
                usuario,
                formulario.cleaned_data,
                _url_seguimiento(request),
                filas,
                *documentos,
            )
        else:
            servicios_revision.editar(
                problema.pk, usuario, formulario.cleaned_data, filas, *documentos
            )
    except (TransicionInvalida, DatoInvalido) as error:
        # Se queda en la ficha para no perder lo escrito.
        campo = "adjuntos" if isinstance(error, AdjuntoInvalido) else None
        formulario.add_error(campo, str(error))
        return _pantalla(request, problema, edicion=formulario, partes=partes)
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
        request.POST,
        problema=problema,
        revisor=usuario,
        prefix=PREFIJO_FUSION,
        buscar=_texto_buscado(request),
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
