from typing import Dict, List, Optional

from pydantic import BaseModel, Field, field_validator


class GenerarMatrizRequest(BaseModel):
    n_jugadores: int = Field(..., ge=2, le=60, description="Número de jugadores del grupo")
    num_rondas: Optional[int] = Field(
        None,
        ge=1,
        le=200,
        description="Número de rondas a generar. Si se omite, se usa la regla de la "
        "tesis: el número par más cercano (mayor o igual) al número de "
        "integrantes, menos 1.",
    )
    estados_individuo: Optional[Dict[int, int]] = Field(
        None,
        description="Mapa opcional jugador -> Estado de Individuo (0=Planeación, "
        "1=Operación, 2=Realización) para aplicar la regla de precedencia "
        "adicional de la sección 2.6.4.1.1.1.",
    )
    nombres: Optional[Dict[int, str]] = Field(
        None, description="Mapa opcional jugador -> nombre para mostrar en la UI."
    )

    @field_validator("estados_individuo")
    @classmethod
    def _validate_estados(cls, v, info):
        if v is None:
            return v
        n = info.data.get("n_jugadores")
        if n is not None:
            for player in v:
                if not (1 <= player <= n):
                    raise ValueError(f"Jugador {player} fuera de rango 1..{n}")
        return v


class RondaResponse(BaseModel):
    ronda: int
    parejas: Dict[str, Optional[int]]


class CoberturaResponse(BaseModel):
    parejas_posibles: int
    parejas_realizadas: int
    cobertura_pct: float


class GenerarMatrizResponse(BaseModel):
    n_jugadores: int
    num_rondas: int
    rondas: List[Dict[str, Optional[int]]]
    matriz: List[List[Optional[int]]]
    cobertura: CoberturaResponse
    nombres: Optional[Dict[int, str]] = None
