"""Rutas de problemas."""

from django.urls import path

from banco.problemas import vistas_autor, vistas_publicas, vistas_revision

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
    path("revision/<int:pk>/seguimiento/", vistas_revision.cambiar_seguimiento, name="seguimiento"),
    path("adjuntos/<int:pk>/", vistas_publicas.descargar_adjunto, name="descargar_adjunto"),
]
