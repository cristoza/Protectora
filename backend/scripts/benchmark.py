"""Pruebas de rendimiento: credenciales C2PA, sus transformaciones y la protección tipo Glaze.

Uso (desde backend/):
    python -m scripts.benchmark c2pa  [--reps 10] [--out results]
    python -m scripts.benchmark glaze [--reps 3]  [--out results]   (necesita PyTorch y el VAE)

c2pa  mide tiempo de firma y de lectura/validación por formato y tamaño, detección de
      manipulación, y qué pasa con el manifiesto tras cada transformación de la suite.
glaze mide tiempo, memoria y eficacia (SSIM humano, SSIM del modelo, tras JPEG 75) del
      cloak PGD sobre el VAE de Stable Diffusion, por intensidad y tamaño de entrada,
      junto a la marca de agua visible como línea base.

Escribe results/benchmark_c2pa_*.csv o results/benchmark_glaze.csv. Usa la imagen
frontend/public/examples/original.png reescalada, y el certificado de prueba de scripts/certs.
"""
from __future__ import annotations

import argparse
import csv
import io
import os
import resource
import statistics
import sys
import tempfile
import time
from typing import Any, Dict, List

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = os.path.join(os.path.dirname(ROOT), "frontend", "public", "examples", "original.png")
CERT_DIR = os.path.join(ROOT, "scripts", "certs")


def source_image(side: int) -> Image.Image:
    """La imagen de ejemplo con el lado mayor `side` (se amplía si hace falta)."""
    with Image.open(SOURCE) as im:
        im = im.convert("RGB")
    ratio = side / max(im.size)
    return im.resize((max(1, round(im.width * ratio)), max(1, round(im.height * ratio))), Image.LANCZOS)


def encode(img: Image.Image, fmt: str) -> bytes:
    buf = io.BytesIO()
    img.save(buf, fmt, **({"quality": 92} if fmt in ("JPEG", "WEBP") else {}))
    return buf.getvalue()


def stats(xs: List[float]) -> Dict[str, float]:
    xs = sorted(xs)
    p95 = xs[min(len(xs) - 1, int(round(0.95 * (len(xs) - 1))))]
    return {"median_ms": round(statistics.median(xs) * 1000, 1), "p95_ms": round(p95 * 1000, 1),
            "min_ms": round(xs[0] * 1000, 1), "max_ms": round(xs[-1] * 1000, 1)}


def write_csv(path: str, rows: List[Dict[str, Any]]) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"-> {path} ({len(rows)} filas)")


def table(rows: List[Dict[str, Any]]) -> None:
    cols = list(rows[0])
    w = {c: max(len(c), *(len(str(r[c])) for r in rows)) for c in cols}
    print("  ".join(c.ljust(w[c]) for c in cols))
    for r in rows:
        print("  ".join(str(r[c]).ljust(w[c]) for c in cols))


# ---------------------------------------------------------------- C2PA
def bench_c2pa(reps: int, out: str) -> None:
    from core.metadata_reader import read_c2pa
    from core.resistance_suite import run_suite
    from scripts.c2pa_test_signer import load_credentials, sign_c2pa

    chain, key = load_credentials(CERT_DIR)
    tmp = tempfile.mkdtemp(prefix="bench-c2pa-")
    sizes = (512, 1080, 2048, 4000)
    formats = ("JPEG", "PNG", "WEBP")
    ext = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}

    perf: List[Dict[str, Any]] = []
    for side in sizes:
        img = source_image(side)
        for fmt in formats:
            data = encode(img, fmt)
            sign_c2pa(data, fmt, chain, key)  # calentamiento
            t_sign, t_read, t_read0 = [], [], []
            signed = b""
            for _ in range(reps):
                t = time.perf_counter()
                signed = sign_c2pa(data, fmt, chain, key)
                t_sign.append(time.perf_counter() - t)
            path = os.path.join(tmp, f"s{side}{ext[fmt]}")
            plain = os.path.join(tmp, f"p{side}{ext[fmt]}")
            open(path, "wb").write(signed)
            open(plain, "wb").write(data)
            res = {}
            for _ in range(reps):
                t = time.perf_counter()
                res = read_c2pa(path, fmt)
                t_read.append(time.perf_counter() - t)
                t = time.perf_counter()
                read_c2pa(plain, fmt)
                t_read0.append(time.perf_counter() - t)
            s, r, r0 = stats(t_sign), stats(t_read), stats(t_read0)
            perf.append({
                "format": fmt, "side_px": side, "input_kb": round(len(data) / 1024),
                "signed_kb": round(len(signed) / 1024), "overhead_kb": round((len(signed) - len(data)) / 1024, 1),
                "sign_median_ms": s["median_ms"], "sign_p95_ms": s["p95_ms"],
                "read_valid_median_ms": r["median_ms"], "read_valid_p95_ms": r["p95_ms"],
                "read_no_manifest_median_ms": r0["median_ms"],
                "valid": res.get("valid"), "signs_per_s": round(1000 / s["median_ms"], 1),
            })
            print(f"c2pa {fmt} {side}px sign {s['median_ms']} ms read {r['median_ms']} ms valid={res.get('valid')}", flush=True)
    write_csv(os.path.join(out, "benchmark_c2pa_perf.csv"), perf)

    # Integridad: alterar un byte de los píxeles debe invalidar la firma.
    tamper: List[Dict[str, Any]] = []
    for fmt in formats:
        data = sign_c2pa(encode(source_image(1080), fmt), fmt, chain, key)
        for name, pos in (("pixeles (25 %)", 0.25), ("pixeles (60 %)", 0.60)):
            b = bytearray(data)
            i = int(len(b) * pos)
            b[i] ^= 0xFF
            p = os.path.join(tmp, "t" + ext[fmt])
            open(p, "wb").write(bytes(b))
            r = read_c2pa(p, fmt)
            tamper.append({"format": fmt, "alteracion": name, "present": r["present"], "valid": r["valid"],
                           "detectada": r["present"] and not r["valid"] or not r["present"],
                           "error": (r["errors"] or [""])[0][:80]})
    write_csv(os.path.join(out, "benchmark_c2pa_tamper.csv"), tamper)
    table(tamper)

    # Transformaciones: qué le pasa al manifiesto y cuánto tarda la suite completa.
    surv: List[Dict[str, Any]] = []
    for side in (1080, 2048):
        for fmt in ("JPEG", "PNG", "WEBP"):
            data = sign_c2pa(encode(source_image(side), fmt), fmt, chain, key)
            p = os.path.join(tmp, f"suite{side}{ext[fmt]}")
            open(p, "wb").write(data)
            times = []
            result = {}
            for _ in range(max(1, reps // 3)):
                t = time.perf_counter()
                result = run_suite(p, os.path.basename(p), watermark_text="© Prueba")
                times.append(time.perf_counter() - t)
            for row in result["rows"]:
                surv.append({"format": fmt, "side_px": side, "transform": row["id"],
                             "c2pa": row["c2pa"]["status"], "metadata": row["metadata"]["status"] if "status" in row["metadata"] else "",
                             "suite_total_ms": round(statistics.median(times) * 1000)})
            print(f"suite {fmt} {side}px {round(statistics.median(times), 2)} s", flush=True)
    write_csv(os.path.join(out, "benchmark_c2pa_transforms.csv"), surv)
    table([r for r in surv if r["side_px"] == 1080])


# ---------------------------------------------------------------- Glaze
def peak_rss_mb() -> float:
    return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024 / 1024, 0)  # macOS: bytes


def bench_glaze(reps: int, out: str) -> None:
    import torch

    from core import image_protector as ip

    tmp = tempfile.mkdtemp(prefix="bench-glaze-")
    rows: List[Dict[str, Any]] = []

    t = time.perf_counter()
    ip._model()
    load_s = round(time.perf_counter() - t, 2)
    print(f"carga del VAE: {load_s} s en {ip._device}", flush=True)

    def mps_mb() -> float:
        return round(torch.mps.driver_allocated_memory() / 1024 / 1024) if ip._device == "mps" else 0

    plan = [(512, s) for s in ("media",)] + [(1024, s) for s in ip.STRENGTHS] + [(2048, "media")]
    for side, strength in plan:
        path = os.path.join(tmp, f"in{side}.png")
        source_image(side).save(path)
        prot = ip.ImageProtector(path)
        prot.compare(strength, "© Prueba", 35) if (side, strength) == plan[0] else None  # calentamiento
        times, cloak_t, res = [], [], {}
        for _ in range(reps):
            t = time.perf_counter()
            res = prot.compare(strength, "© Prueba", 35)
            times.append(time.perf_counter() - t)
        # cloak solo (sin métricas)
        for _ in range(max(1, reps - 1)):
            t = time.perf_counter()
            with ip._lock, torch.enable_grad():
                prot.cloak(strength)
            cloak_t.append(time.perf_counter() - t)
        c, w = res["cloak"], res["watermark"]
        s = stats(times)
        rows.append({
            "input_side_px": side, "strength": strength, "epsilon": ip.STRENGTHS[strength], "device": ip._device,
            "compare_median_s": round(s["median_ms"] / 1000, 1), "compare_p95_s": round(s["p95_ms"] / 1000, 1),
            "cloak_only_median_s": round(statistics.median(cloak_t), 1),
            "psnr_db": c["psnr"], "ssim_human": c["human_similarity"],
            "ssim_model": c["model_similarity"], "ssim_model_jpeg75": c["model_similarity_jpeg"],
            "wm_ssim_human": w["human_similarity"], "wm_ssim_model": w["model_similarity"],
            "wm_ssim_model_jpeg75": w["model_similarity_jpeg"],
            "gap_model_vs_human": round(c["human_similarity"] - c["model_similarity"], 4),
            "mps_driver_mb": mps_mb(), "peak_rss_mb": peak_rss_mb(), "vae_load_s": load_s,
        })
        print(f"glaze {side}px {strength}: {rows[-1]['compare_median_s']} s", flush=True)
        write_csv(os.path.join(out, "benchmark_glaze.csv"), rows)
    table(rows)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["c2pa", "glaze"])
    ap.add_argument("--reps", type=int, default=None)
    ap.add_argument("--out", default="results")
    a = ap.parse_args()
    if a.what == "c2pa":
        bench_c2pa(a.reps or 10, a.out)
    else:
        bench_glaze(a.reps or 3, a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
