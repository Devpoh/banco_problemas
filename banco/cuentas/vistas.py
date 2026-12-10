"""La cuenta propia: el nombre con el que sale lo que se propone o se desarrolla."""

from typing import cast

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme

from banco.cuentas.formularios_nombre import NombreForm
from banco.cuentas.models import Usuario

PARAMETRO_VOLVER = "next"
MENSAJE_GUARDADO = "Nombre guardado."


def pedir_nombre(request: HttpRequest, motivo: str) -> HttpResponse:
    """Manda a «Mi nombre» explicando por qué; al guardarlo se vuelve a donde se iba."""
    messages.warning(request, motivo)
    return redirect(reverse("mi_nombre", query={PARAMETRO_VOLVER: request.get_full_path()}))


def _destino(request: HttpRequest) -> str:
    """A dónde volver, solo si es una dirección de este sitio; si no, vacío."""
    destino = request.POST.get(PARAMETRO_VOLVER) or request.GET.get(PARAMETRO_VOLVER, "")
    propio = url_has_allowed_host_and_scheme(
        destino, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    )
    return destino if propio else ""


@login_required
def mi_nombre(request: HttpRequest) -> HttpResponse:
    usuario = cast(Usuario, request.user)
    volver = _destino(request)
    formulario = NombreForm(
        request.POST or None,
        initial={"first_name": usuario.first_name, "last_name": usuario.last_name},
    )
    if request.method == "POST" and formulario.is_valid():
        usuario.first_name = formulario.cleaned_data["first_name"]
        usuario.last_name = formulario.cleaned_data["last_name"]
        usuario.save(update_fields=["first_name", "last_name"])
        messages.success(request, MENSAJE_GUARDADO)
        # No `redirect`: tomaría un destino sin barras por el nombre de una ruta y fallaría.
        return HttpResponseRedirect(volver or reverse("mi_nombre"))
    return render(request, "cuentas/nombre.html", {"formulario": formulario, "volver": volver})
