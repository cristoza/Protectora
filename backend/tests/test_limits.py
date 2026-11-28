import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from PIL import Image

import main
from core.ratelimit import RateLimiter

client = TestClient(main.app)


def test_limiter_blocks_after_limit_and_recovers():
    rl = RateLimiter()
    for i in range(3):
        rl.hit("k", 3, 60, now=i)
    with pytest.raises(HTTPException) as e:
        rl.hit("k", 3, 60, now=10)
    assert e.value.status_code == 429
    assert "Retry-After" in e.value.headers
    rl.hit("other", 3, 60, now=10)  # otra clave no se ve afectada
    rl.hit("k", 3, 60, now=61)  # pasada la ventana, el primer intento ya no cuenta


def test_login_is_rate_limited():
    body = {"username": "ana", "password": "incorrecta1"}
    codes = [client.post("/api/auth/login", json=body).status_code for _ in range(11)]
    assert codes[-1] == 429
    assert 429 not in codes[:10]


def test_register_is_rate_limited():
    codes = [client.post("/api/auth/register", json={"username": "ana", "password": "corta"}).status_code for _ in range(6)]
    # La validación (422) ocurre antes del límite: solo cuentan los intentos que llegan a registrar.
    assert 429 not in codes
    valid = [client.post("/api/auth/register", json={"username": f"user{i}", "password": "contraseña-larga"}).status_code for i in range(6)]
    assert valid[-1] == 429


def test_study_submissions_are_rate_limited(monkeypatch):
    monkeypatch.setattr(main, "STUDY_LIMIT", 2)
    body = {"participant_code": "ABCD-2345", "sus": [3] * 10}
    codes = [client.post("/api/evaluations", json=body).status_code for _ in range(3)]
    assert codes[-1] == 429


@pytest.mark.parametrize("path", ["/api/audit", "/api/stress-test", "/api/publication-advice"])
def test_decompression_bomb_is_413(path, jpeg_bytes, monkeypatch, no_leftover_temp):
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 100)
    res = client.post(path, files={"file": ("foto.jpg", jpeg_bytes, "image/jpeg")})
    assert res.status_code == 413
    assert "píxeles" in res.json()["detail"]
