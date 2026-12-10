"""Rutas de problemas."""

from django.urls import path

from banco.problemas import vistas_autor, vistas_publicas, vistas_revision, vistas_solicitudes

urlpatterns = [
    path("problemas/", vistas_publicas.catalogo, name="catalogo"),
    path("problemas/<int:pk>/", vistas_publicas.detalle_problema, name="detalle"),
    path("problemas/proponer/", vistas_autor.proponer_problema, name="proponer"),
    path("problemas/mis-propuestas/", vistas_autor.mis_propuestas, name="mis_propuestas"),
    path("problemas/<int:pk>/corregir/", vistas_autor.corregir_propuesta, name="corregir"),
    path("revision/", vistas_revision.cola_revision, name="cola_revision"),
    path("revision/<int:pk>/", vistas_revision.revisar_propuesta, name="revisar"),
    path("revision/<int:pk>/asignar/", vistas_revision.asignar_propuesta, name="asignar"),
    path("revision/<int:pk>/devolver/", vistas_revision.devolver_propuesta, name="devolver"),
    path("revision/<int:pk>/rechazar/", vistas_revision.rechazar_propuesta, name="rechazar"),
    path("revision/<int:pk>/fusionar/", vistas_revision.fusionar_propuesta, name="fusionar"),
    path("partes/<int:pk>/solicitar/", vistas_solicitudes.solicitar_parte, name="solicitar_parte"),
    path("partes/<int:pk>/liberar/", vistas_solicitudes.liberar_parte, name="liberar_parte"),
    path("partes/<int:pk>/resolver/", vistas_solicitudes.resolver_parte, name="resolver_parte"),
    path(
        "revision/<int:pk>/solicitudes/",
        vistas_solicitudes.solicitudes_del_problema,
        name="solicitudes_problema",
    ),
    path(
        "solicitudes/<int:pk>/aceptar/",
        vistas_solicitudes.aceptar_solicitud,
        name="aceptar_solicitud",
    ),
    path(
        "solicitudes/<int:pk>/rechazar/",
        vistas_solicitudes.rechazar_solicitud,
        name="rechazar_solicitud",
    ),
    path("adjuntos/<int:pk>/", vistas_publicas.descargar_adjunto, name="descargar_adjunto"),
]
