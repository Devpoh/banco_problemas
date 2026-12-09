"""Vistas de lectura: el catálogo y el detalle son públicos; los adjuntos, según el permiso."""

from urllib.parse import urlencode

from django.core.paginator import Paginator
from django.http import FileResponse, Http404, HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.cache import cache_control

from banco.problemas import consultas
from banco.problemas.formularios import FiltrosCatalogoForm
from banco.problemas.models import Adjunto
from banco.problemas.permisos import puede_revisar, puede_ver


def catalogo(request: HttpRequest) -> HttpResponse:
    formulario = FiltrosCatalogoForm(request.GET, label_suffix="")
    formulario.is_valid()  # un filtro inválido simplemente no se aplica
    pagina = Paginator(
        consultas.catalogo(**formulario.cleaned_data), consultas.CATALOGO_POR_PAGINA
    ).get_page(request.GET.get("pagina"))
    # Los enlaces de página conservan los filtros que el usuario eligió, y solo esos.
    elegidos = {campo: request.GET[campo] for campo in formulario.fields if request.GET.get(campo)}
    return render(
        request,
        "problemas/catalogo.html",
        {
            "formulario": formulario,
            "nivel_actual": formulario.cleaned_data.get("nivel", ""),
            "pagina": pagina,
            "filtros_url": urlencode(elegidos),
            "hay_filtros": bool(elegidos),
        },
    )


def detalle_problema(request: HttpRequest, pk: int) -> HttpResponse:
    # Solo públicos: lo pendiente, devuelto, rechazado o fusionado no existe para el público.
    problema = get_object_or_404(consultas.ficha_publica(), pk=pk)
    return render(
        request,
        "problemas/detalle.html",
        {
            "problema": problema,
            "autores": consultas.autores_publicos(problema),
            "puede_revisar": puede_revisar(request.user, problema),
        },
    )


@cache_control(private=True)
def descargar_adjunto(request: HttpRequest, pk: int) -> FileResponse:
    """Los adjuntos se sirven por aquí y nunca desde una carpeta pública."""
    adjunto = get_object_or_404(Adjunto.objects.select_related("problema"), pk=pk)
    if not puede_ver(request.user, adjunto.problema):
        raise Http404
    try:
        archivo = adjunto.archivo.open("rb")
    except FileNotFoundError:
        raise Http404 from None
    # Siempre como descarga: el navegador no interpreta lo subido como página.
    return FileResponse(archivo, as_attachment=True, filename=adjunto.nombre_original)
