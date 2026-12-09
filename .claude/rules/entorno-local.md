---
paths:
  - "pyproject.toml"
  - "requirements*.txt"
  - "compose.yml"
  - "Dockerfile"
  - "scripts/verificar.mjs"
  - "scripts/limpiar.mjs"
  - ".claude/settings*.json"
---

# Reglas — Entorno local (Windows 11, todo en D:)

- Python 3.13 en `.venv/` (`.venv/Scripts/python`), Node 25, git y Docker. 7,3 GB de RAM.
- **Todo en D: (en C: no hay espacio).** Las cachés se fijan en archivos de configuración: pip en
  `.venv/pip.ini`; ruff, mypy, pytest y coverage en `pyproject.toml`; temporales en `.temporal/`.
- Claude nunca usa su carpeta temporal del sistema (está en C:). Planes en `.claude/plans/`, memoria
  en `.claude/memoria/`.
- **Dependencias:** solo las del plan, con versión exacta en `requirements*.txt`. Cualquier otra se
  justifica en `docs/mapa/decisiones.md`.
- Los secretos van en `.env`, que nunca se lee ni se sube. Las variables nuevas se documentan en `.env.example`.
- Los heredocs largos con comillas triples fallan en este Git Bash: Write/Edit o un script guardado.
- Una sola tanda de tests o de sabotaje a la vez; en segundo plano Claude Code puede matar procesos por memoria.
- Permisos: nada de comodines de intérprete; el código ejecutable va en scripts guardados y revisados.
