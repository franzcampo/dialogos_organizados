"""
API mínima que expone el algoritmo de Diálogos Organizados (DO's) de la
Tesis "DEE-DO's-DA".

Este prototipo se limita, a propósito, al algoritmo en sí (generación de
la Matriz de Diálogos y el Diagrama de Diálogos ronda a ronda). No
implementa autenticación con Google, gestión de proyectos, integración
con Google Calendar/Meet ni análisis con IA de las conversaciones — eso
queda fuera del alcance de este prototipo mínimo (ver README.md).

Ejecutar con:
    uvicorn app.main:app --reload
"""

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .algorithm import DialogosOrganizadosEngine
from .models import GenerarMatrizRequest, GenerarMatrizResponse

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(
    title="Diálogos Organizados (DEE-DO's-DA)",
    description=(
        "Prototipo mínimo que implementa el algoritmo de la sección "
        "2.6.4 de la Tesis DEE-DO's-DA para generar la Matriz y el "
        "Diagrama de Diálogos de un grupo de jugadores."
    ),
    version="0.1.0",
)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(str(STATIC_DIR / "index.html"))


@app.post("/api/dialogos-organizados/matriz", response_model=GenerarMatrizResponse)
def generar_matriz(payload: GenerarMatrizRequest) -> GenerarMatrizResponse:
    """
    Genera la Matriz de Diálogos para `n_jugadores`, ronda a ronda,
    siguiendo el algoritmo descrito en la sección 2.6.4.1.2 del documento.
    """
    if payload.estados_individuo:
        for jugador in payload.estados_individuo:
            if not (1 <= jugador <= payload.n_jugadores):
                raise HTTPException(
                    status_code=422,
                    detail=f"Jugador {jugador} fuera de rango 1..{payload.n_jugadores}",
                )

    engine = DialogosOrganizadosEngine(
        n=payload.n_jugadores,
        estados_individuo=payload.estados_individuo or {},
    )
    engine.generate(payload.num_rondas)

    rondas = [
        {str(j): p for j, p in sorted(round_map.items())} for round_map in engine.history
    ]

    return GenerarMatrizResponse(
        n_jugadores=payload.n_jugadores,
        num_rondas=len(engine.history),
        rondas=rondas,
        matriz=engine.matriz_de_dialogos(),
        cobertura=engine.cobertura(),
        nombres=payload.nombres,
    )


@app.get("/api/dialogos-organizados/rondas-por-defecto/{n_jugadores}")
def rondas_por_defecto(n_jugadores: int) -> dict:
    if n_jugadores < 2:
        raise HTTPException(status_code=422, detail="Se requieren al menos 2 jugadores.")
    engine = DialogosOrganizadosEngine(n=n_jugadores)
    return {"n_jugadores": n_jugadores, "rondas_recomendadas": engine.default_num_rounds()}


@app.get("/api/health", include_in_schema=False)
def health() -> dict:
    return {"status": "ok"}
