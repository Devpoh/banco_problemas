"""Vistas de quien propone: proponer, ver sus propuestas y corregir las devueltas."""

from typing import Any

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from banco.cuentas.models import Usuario
from banco.cuentas.vistas import pedir_nombre
from banco.problemas import consultas, consultas_solicitudes, servicios
from banco.problemas.flujo import SITUACION_PARA_EL_AUTOR
from banco.problemas.formularios import CorregirForm, ProblemaForm
from banco.problemas.formularios_errores import errores_de, errores_de_partes
from banco.problemas.formularios_partes import filas_de, formulario_de_partes
from banco.problemas.models import Problema
from banco.problemas.permisos import falta_nombre, puede_corregir, puede_proponer, puede_ver
from banco.problemas.validadores import AdjuntoInvalido, DatoInvalido, InstitucionInvalida

PARAMETRO_SOLICITUDES = "solicitudes"
MENSAJE_VERIFICAR = "Confirma tu correo para poder proponer problemas."
MENSAJE_NOMBRE = "Pon tu nombre y apellidos para poder proponer problemas."
MENSAJE_NOMBRE_CORREGIR = "Pon tu nombre y apellidos para poder enviar la corrección."
MENSAJE_PROPUESTA_ENVIADA = "Propuesta enviada. Te avisaremos por correo cuando tenga respuesta."
MENSAJE_CORRECCION_ENVIADA = "Corrección enviada. Tu propuesta volvió a la cola de revisión."


def _usuario(request: HttpRequest) -> Usuario:
    # `login_required` ya garantizó que no es anónimo.
    usuario = request.user
    assert isinstance(usuario, Usuario)
    return usuario


def _marcar_error(formulario: ProblemaForm, error: DatoInvalido) -> None:
    campo = "proyecto"
    if isinstance(error, AdjuntoInvalido):
        campo = "adjuntos"
    elif isinstance(error, InstitucionInvalida):
        campo = "institucion"
    formulario.add_error(campo, str(error))


@login_required
def proponer_problema(request: HttpRequest) -> HttpResponse:
    usuario = _usuario(request)
    if falta_nombre(usuario):
        return pedir_nombre(request, MENSAJE_NOMBRE)
    if not puede_proponer(usuario, servicios.correo_verificado(usuario)):
        messages.warning(request, MENSAJE_VERIFICAR)
        return redirect("account_email")
    formulario = ProblemaForm(
        request.POST or None,
        request.FILES or None,
        initial={"institucion": usuario.institucion_id},
    )
    partes = formulario_de_partes(Problema(), request.POST or None)
    # Se validan los dos: así un error en uno no oculta los del otro.
    validos = [formulario.is_valid(), partes.is_valid()] if request.method == "POST" else []
    if validos and all(validos):
        url = request.build_absolute_uri(reverse("mis_propuestas"))
        try:
            servicios.proponer(
                usuario,
                formulario.cleaned_data,
                formulario.cleaned_data["adjuntos"],
                url,
                filas_de(partes),
            )
        except DatoInvalido as error:
            _marcar_error(formulario, error)
        else:
            messages.success(request, MENSAJE_PROPUESTA_ENVIADA)
            return redirect("mis_propuestas")
    return render(
        request,
        "problemas/formulario.html",
        {
            "formulario": formulario,
            "partes": partes,
            "corrigiendo": False,
            "errores": [*errores_de(formulario), *errores_de_partes(partes)],
        },
    )


def _fila(usuario: Usuario, problema: Problema) -> dict[str, Any]:
    principal = problema.fusionado_en
    return {
        "problema": problema,
        "situacion": SITUACION_PARA_EL_AUTOR[problema.estado],
        "puede_corregir": puede_corregir(usuario, problema),
        "estado_principal": principal.get_estado_display() if principal else "",
        # El título de una principal privada es de otra persona: solo se nombra si se puede ver.
        "titulo_principal": principal.titulo if principal and puede_ver(usuario, principal) else "",
    }


@login_required
def mis_propuestas(request: HttpRequest) -> HttpResponse:
    usuario = _usuario(request)
    pagina = Paginator(consultas.propuestas_de(usuario), consultas.PROPUESTAS_POR_PAGINA).get_page(
        request.GET.get("pagina")
    )
    filas = [_fila(usuario, problema) for problema in pagina]
    solicitudes = Paginator(
        consultas_solicitudes.solicitudes_de(usuario), consultas.PROPUESTAS_POR_PAGINA
    ).get_page(request.GET.get(PARAMETRO_SOLICITUDES))
    return render(
        request,
        "problemas/mis_propuestas.html",
        {
            "pagina": pagina,
            "filas": filas,
            "solicitudes": solicitudes,
            "parametro_solicitudes": PARAMETRO_SOLICITUDES,
        },
    )


@login_required
def corregir_propuesta(request: HttpRequest, pk: int) -> HttpResponse:
    usuario = _usuario(request)
    problema = get_object_or_404(Problema, pk=pk)
    # Lo que no se puede ver no se revela: ni siquiera se admite que existe.
    if not puede_ver(usuario, problema):
        raise Http404
    if not puede_corregir(usuario, problema):
        raise PermissionDenied
    if falta_nombre(usuario):
        return pedir_nombre(request, MENSAJE_NOMBRE_CORREGIR)
    formulario = CorregirForm(request.POST or None, request.FILES or None, instance=problema)
    if request.method == "POST" and formulario.is_valid():
        url = request.build_absolute_uri(reverse("mis_propuestas"))
        try:
            servicios.corregir(
                problema.pk,
                usuario,
                formulario.cleaned_data,
                formulario.cleaned_data["adjuntos"],
                [adjunto.pk for adjunto in formulario.cleaned_data["quitar"]],
                url,
            )
        except DatoInvalido as error:
            _marcar_error(formulario, error)
        else:
            messages.success(request, MENSAJE_CORRECCION_ENVIADA)
            return redirect("mis_propuestas")
    return render(
        request,
        "problemas/formulario.html",
        {
            "formulario": formulario,
            "corrigiendo": True,
            "problema": problema,
            "errores": errores_de(formulario),
        },
    )
