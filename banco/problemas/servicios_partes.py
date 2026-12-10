"""Partes de un problema: crear, corregir y borrar. Quien llama ya bloqueó el problema."""

from collections.abc import Sequence
from dataclasses import dataclass

from banco.problemas.flujo import validar_borrado_parte
from banco.problemas.models import Parte, Problema
from banco.problemas.validadores import DatoInvalido

ERROR_PARTE_AJENA = "Una de las partes no pertenece a este problema."


@dataclass(frozen=True)
class FilaParte:
    """Una fila del formulario de partes. Sin `id` es una parte nueva."""

    id: int | None
    titulo: str = ""
    descripcion: str = ""
    nivel: str = ""
    borrar: bool = False


def aplicar(problema: Problema, filas: Sequence[FilaParte]) -> None:
    """Crea, corrige y borra partes. Lo que no se pueda borrar deshace la transacción entera."""
    existentes = {parte.pk: parte for parte in Parte.objects.filter(problema=problema)}
    for fila in filas:
        if fila.id is None:
            if not fila.borrar:
                Parte.objects.create(
                    problema=problema,
                    titulo=fila.titulo,
                    descripcion=fila.descripcion,
                    nivel=fila.nivel,
                )
            continue
        # Se busca entre las de este problema: un id ajeno no corrige ni borra nada.
        parte = existentes.get(fila.id)
        if parte is None:
            raise DatoInvalido(ERROR_PARTE_AJENA)
        if fila.borrar:
            # PROTECT en las solicitudes: sin esta regla sería un 500, no un error con nombre.
            validar_borrado_parte(parte.titulo, parte.estado, parte.solicitudes.count())
            parte.delete()
            continue
        parte.titulo = fila.titulo
        parte.descripcion = fila.descripcion
        parte.nivel = fila.nivel
        parte.save()


def niveles_de(problema: Problema) -> list[str]:
    """El nivel de cada parte, leído de la base: lo precargado puede estar desfasado."""
    return list(Parte.objects.filter(problema=problema).values_list("nivel", flat=True))
