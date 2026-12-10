"""Vistas de la tesis: pedir una parte y, quien revisa, decidir, liberar y resolver."""

from collections.abc import Callable
from typing import Any, cast

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from banco.cuentas.models import Usuario
from banco.cuentas.vistas import pedir_nombre
from banco.problemas import (
    consultas_solicitudes,
    servicios,
    servicios_resolucion,
    servicios_solicitudes,
)
from banco.problemas.flujo import ESTADOS_PUBLICOS, TransicionInvalida, validar_solicitud
from banco.problemas.formularios_errores import errores_de
from banco.problemas.formularios_solicitudes import LiberarForm, ResolverForm, SolicitudForm
from banco.problemas.models import Parte, Problema, Solicitud
from banco.problemas.permisos import falta_nombre, puede_revisar, puede_solicitar
from banco.problemas.validadores import DatoInvalido

MENSAJE_VERIFICAR = "Confirma tu correo para poder solicitar una parte."
MENSAJE_NOMBRE = "Pon tu nombre y apellidos para poder solicitar una parte."
MENSAJE_SOLICITADA = "Solicitud enviada. Quien revisa el problema la decidirá."
MENSAJE_ACEPTADA = "Solicitud aceptada: la parte quedó en desarrollo."
MENSAJE_RECHAZADA = "Solicitud rechazada."
MENSAJE_LIBERADA = "Parte liberada: vuelve a admitir solicitudes."
MENSAJE_RESUELTA = "Constancia guardada: la parte consta como resuelta."


def _usuario(request: HttpRequest) -> Usuario:
    # `login_required` ya garantizó que no es anónimo.
    return cast(Usuario, request.user)


def _publicado(problema: Problema) -> Problema:
    """Las solicitudes solo existen en lo publicado: lo demás no existe para esta pantalla."""
    if problema.estado not in ESTADOS_PUBLICOS:
        raise Http404
    return problema


def _url_mis_propuestas(request: HttpRequest) -> str:
    return request.build_absolute_uri(reverse("mis_propuestas"))


@login_required
def solicitar_parte(request: HttpRequest, pk: int) -> HttpResponse:
    usuario = _usuario(request)
    parte = get_object_or_404(Parte.objects.select_related("problema"), pk=pk)
    problema = _publicado(parte.problema)
    if falta_nombre(usuario):
        return pedir_nombre(request, MENSAJE_NOMBRE)
    if not puede_solicitar(usuario, servicios.correo_verificado(usuario)):
        messages.warning(request, MENSAJE_VERIFICAR)
        return redirect("account_email")
    formulario = SolicitudForm(request.POST or None)
    if request.method == "POST" and formulario.is_valid():
        try:
            servicios_solicitudes.solicitar(parte.pk, usuario, **formulario.cleaned_data)
        except (TransicionInvalida, DatoInvalido) as error:
            formulario.add_error(None, str(error))
        else:
            messages.success(request, MENSAJE_SOLICITADA)
            return redirect("mis_propuestas")
    elif request.method != "POST":
        # Avisar antes de que la persona escriba: una parte ocupada no admite solicitudes.
        try:
            validar_solicitud(problema.estado, parte.titulo, parte.estado)
        except TransicionInvalida as error:
            messages.error(request, str(error))
            return redirect("detalle", problema.pk)
    return render(
        request,
        "problemas/solicitar.html",
        {"formulario": formulario, "parte": parte, "problema": problema},
    )


def _del_problema(request: HttpRequest, problema: Problema) -> Problema:
    # Lo que no se puede decidir no se revela: se trata como si no existiera.
    _publicado(problema)
    if not puede_revisar(_usuario(request), problema):
        raise PermissionDenied
    return problema


@login_required
def solicitudes_del_problema(request: HttpRequest, pk: int) -> HttpResponse:
    problema = _del_problema(request, get_object_or_404(Problema, pk=pk))
    partes: list[Any] = list(consultas_solicitudes.partes_con_solicitudes(problema))
    for parte in partes:
        # Un formulario por parte, con identificadores propios para sus etiquetas.
        parte.formulario_liberar = LiberarForm(auto_id=f"parte-{parte.pk}-%s")
        parte.formulario_resolver = ResolverForm(auto_id=f"parte-{parte.pk}-%s")
    return render(request, "problemas/solicitudes.html", {"problema": problema, "partes": partes})


def _decidir(
    request: HttpRequest,
    pk: int,
    accion: Callable[[int, Usuario, str], Solicitud],
    mensaje: str,
) -> HttpResponse:
    solicitud = get_object_or_404(Solicitud.objects.select_related("parte__problema"), pk=pk)
    problema = _del_problema(request, solicitud.parte.problema)
    try:
        accion(solicitud.pk, _usuario(request), _url_mis_propuestas(request))
    except (TransicionInvalida, DatoInvalido) as error:
        messages.error(request, str(error))
    else:
        messages.success(request, mensaje)
    return redirect("solicitudes_problema", problema.pk)


@login_required
@require_POST
def aceptar_solicitud(request: HttpRequest, pk: int) -> HttpResponse:
    return _decidir(request, pk, servicios_solicitudes.aceptar, MENSAJE_ACEPTADA)


@login_required
@require_POST
def rechazar_solicitud(request: HttpRequest, pk: int) -> HttpResponse:
    return _decidir(request, pk, servicios_solicitudes.rechazar, MENSAJE_RECHAZADA)


def _sobre_parte(
    request: HttpRequest,
    pk: int,
    formulario: LiberarForm | ResolverForm,
    accion: Callable[[Usuario, str], object],
    mensaje: str,
) -> HttpResponse:
    parte = get_object_or_404(Parte.objects.select_related("problema"), pk=pk)
    problema = _del_problema(request, parte.problema)
    if not formulario.is_valid():
        for aviso in errores_de(formulario):
            messages.error(request, aviso.texto)
    else:
        try:
            accion(_usuario(request), _url_mis_propuestas(request))
        except (TransicionInvalida, DatoInvalido) as error:
            messages.error(request, str(error))
        else:
            messages.success(request, mensaje)
    return redirect("solicitudes_problema", problema.pk)


@login_required
@require_POST
def liberar_parte(request: HttpRequest, pk: int) -> HttpResponse:
    def liberar(revisor: Usuario, url: str) -> object:
        return servicios_resolucion.liberar(pk, revisor, url)

    return _sobre_parte(request, pk, LiberarForm(request.POST), liberar, MENSAJE_LIBERADA)


@login_required
@require_POST
def resolver_parte(request: HttpRequest, pk: int) -> HttpResponse:
    formulario = ResolverForm(request.POST)

    def resolver(revisor: Usuario, url: str) -> object:
        datos = formulario.cleaned_data
        return servicios_resolucion.resolver(pk, revisor, datos["anio"], datos["referencia"], url)

    return _sobre_parte(request, pk, formulario, resolver, MENSAJE_RESUELTA)
