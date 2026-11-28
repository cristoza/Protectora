"""Límite de intentos por clave en una ventana de tiempo, en memoria.

Frena la fuerza bruta en el inicio de sesión y el registro masivo de cuentas (cada intento deriva una clave
PBKDF2, que es caro), y los envíos en bloque a las evaluaciones del estudio. Es por proceso: sirve con un único
worker de uvicorn. Detrás de un proxy hay que pasar la IP real, o todos compartirán el mismo contador.
"""
from __future__ import annotations

import time
from collections import defaultdict, deque
from typing import Deque, Dict, Optional

from fastapi import HTTPException


class RateLimiter:
    def __init__(self) -> None:
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)

    def hit(self, key: str, limit: int, window: float, now: Optional[float] = None) -> None:
        """Cuenta un intento. Si ya hubo `limit` en los últimos `window` segundos, responde 429."""
        now = time.monotonic() if now is None else now
        hits = self._hits[key]
        while hits and now - hits[0] >= window:
            hits.popleft()
        if len(hits) >= limit:
            wait = int(window - (now - hits[0])) + 1
            raise HTTPException(429, f"Demasiados intentos. Espera {max(1, wait // 60)} min y vuelve a probar.", headers={"Retry-After": str(wait)})
        hits.append(now)

    def reset(self) -> None:
        self._hits.clear()


limiter = RateLimiter()
