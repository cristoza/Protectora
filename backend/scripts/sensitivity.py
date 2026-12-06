"""Análisis de sensibilidad del puntaje de exposición (pesos y cortes de riesgo).

Uso (desde backend/):
    python -m scripts.sensitivity [--out results] [--samples 20000] [--seed 1]

El puntaje de `MetadataReader._score` solo depende de cuatro hechos: hay autoría, hay copyright,
hay etiquetas de exclusión de IA y los derechos aparecen también en XMP/IPTC (este último exige
autoría y copyright). Eso da 10 perfiles posibles, así que el análisis es exhaustivo: no necesita
un corpus. Los valores base se importan de `core.metadata_reader`.

Dos análisis:
1. Una variable a la vez: cada peso y cada corte se desplazan por separado y se cuenta cuántos
   perfiles cambian de nivel de riesgo.
2. Simulación conjunta: todos los pesos y los cortes varían a la vez (Monte Carlo) y se mide la
   estabilidad del nivel de cada perfil y del orden entre perfiles.

Escribe results/sensitivity_oat.csv, results/sensitivity_profiles.csv y results/sensitivity_summary.md.
"""
from __future__ import annotations

import argparse
import csv
import itertools
import os
from typing import Dict, List, Tuple

import numpy as np

from core import metadata_reader as mr

WEIGHTS = ("author", "copyright", "exclusion", "extra")
BASE_WEIGHTS = {"author": mr.PENALTY_AUTHOR, "copyright": mr.PENALTY_COPYRIGHT,
                "exclusion": mr.PENALTY_EXCLUSION, "extra": mr.PENALTY_EXTRA_RIGHTS}
BASE_CUTS = (35, 70)  # medio desde 35, alto desde 70; igual que `_score`
LEVELS = ("bajo", "medio", "alto")


def profiles() -> List[Tuple[int, int, int, int]]:
    """(autor, copyright, exclusión, extra) válidos: extra solo con autor y copyright."""
    return [p for p in itertools.product((0, 1), repeat=4) if not p[3] or (p[0] and p[1])]


def score(p: Tuple[int, int, int, int], w: Dict[str, float]) -> float:
    s = 100 - (p[0] * w["author"] + p[1] * w["copyright"] + p[2] * w["exclusion"] + p[3] * w["extra"])
    return max(0.0, min(100.0, s))


def level(s: float, cuts: Tuple[float, float]) -> int:
    return 2 if s >= cuts[1] else 1 if s >= cuts[0] else 0


def name(p: Tuple[int, int, int, int]) -> str:
    parts = [n for n, v in zip(("autor", "copyright", "exclusión", "derechos en XMP/IPTC"), p) if v]
    return " + ".join(parts) or "sin señales"


def pairs_kept(base: List[float], new: List[float]) -> float:
    """Fracción de pares de perfiles cuyo orden (mayor, menor o igual) no cambia."""
    n, kept, total = len(base), 0, 0
    for i in range(n):
        for j in range(i + 1, n):
            total += 1
            kept += np.sign(base[i] - base[j]) == np.sign(new[i] - new[j])
    return kept / total


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="results")
    ap.add_argument("--samples", type=int, default=20000)
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()

    profs = profiles()
    base_scores = [score(p, BASE_WEIGHTS) for p in profs]
    base_levels = [level(s, BASE_CUTS) for s in base_scores]

    # 1. Una variable a la vez
    oat: List[Dict] = []
    for delta in (-10, -5, 5, 10):
        for k in WEIGHTS:
            w = dict(BASE_WEIGHTS)
            w[k] = max(0, w[k] + delta)
            lv = [level(score(p, w), BASE_CUTS) for p in profs]
            ch = [name(p) for p, b, n in zip(profs, base_levels, lv) if b != n]
            oat.append({"variable": f"peso {k}", "cambio": delta, "valor": w[k], "perfiles_que_cambian": len(ch),
                        "de_total": len(profs), "cuales": " | ".join(ch)})
        for i, label in enumerate(("corte medio", "corte alto")):
            cuts = list(BASE_CUTS)
            cuts[i] += delta
            lv = [level(s, tuple(cuts)) for s in base_scores]
            ch = [name(p) for p, b, n in zip(profs, base_levels, lv) if b != n]
            oat.append({"variable": label, "cambio": delta, "valor": cuts[i], "perfiles_que_cambian": len(ch),
                        "de_total": len(profs), "cuales": " | ".join(ch)})

    # 2. Simulación conjunta: cada peso y cada corte reciben un desplazamiento uniforme de +-`spread`.
    rng = np.random.default_rng(a.seed)
    sims = []
    for spread in (5, 10):
        same_level = np.zeros(len(profs))
        all_same, order_kept = 0, []
        for _ in range(a.samples):
            w = {k: max(0.0, BASE_WEIGHTS[k] + rng.uniform(-spread, spread)) for k in WEIGHTS}
            cuts = (BASE_CUTS[0] + rng.uniform(-spread, spread), BASE_CUTS[1] + rng.uniform(-spread, spread))
            if cuts[0] >= cuts[1]:
                cuts = (min(cuts), max(cuts))
            sc = [score(p, w) for p in profs]
            lv = [level(s, cuts) for s in sc]
            eq = np.array([x == y for x, y in zip(lv, base_levels)])
            same_level += eq
            all_same += int(eq.all())
            order_kept.append(pairs_kept(base_scores, sc))
        sims.append((spread, same_level / a.samples, all_same / a.samples, float(np.mean(order_kept))))

    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "sensitivity_oat.csv"), "w", newline="", encoding="utf-8") as fh:
        wr = csv.DictWriter(fh, fieldnames=list(oat[0]))
        wr.writeheader()
        wr.writerows(oat)
    with open(os.path.join(a.out, "sensitivity_profiles.csv"), "w", newline="", encoding="utf-8") as fh:
        wr = csv.writer(fh)
        wr.writerow(["perfil", "puntaje_base", "nivel_base"] + [f"estable_pct_pm{s[0]}" for s in sims])
        for i, p in enumerate(profs):
            wr.writerow([name(p), base_scores[i], LEVELS[base_levels[i]]] + [round(100 * s[1][i], 1) for s in sims])

    md = ["# Sensibilidad del puntaje de exposición", "",
          f"Pesos base: autor {BASE_WEIGHTS['author']}, copyright {BASE_WEIGHTS['copyright']}, "
          f"exclusión {BASE_WEIGHTS['exclusion']}, derechos extra {BASE_WEIGHTS['extra']}. "
          f"Cortes: medio desde {BASE_CUTS[0]}, alto desde {BASE_CUTS[1]}. {len(profs)} perfiles posibles.", "",
          "## Perfiles y nivel base", "", "| Perfil | Puntaje | Nivel |", "|---|---|---|"]
    for p, s, l in sorted(zip(profs, base_scores, base_levels), key=lambda t: -t[1]):
        md.append(f"| {name(p)} | {s:g} | {LEVELS[l]} |")
    md += ["", "## Una variable a la vez", "", "| Variable | Cambio | Nuevo valor | Perfiles que cambian de nivel |", "|---|---|---|---|"]
    for r in oat:
        md.append(f"| {r['variable']} | {r['cambio']:+d} | {r['valor']:g} | {r['perfiles_que_cambian']} de {r['de_total']} |")
    md += ["", f"## Simulación conjunta ({a.samples} muestras, semilla {a.seed})", "",
           "Todos los pesos y ambos cortes se desplazan a la vez con un valor uniforme en +-N.", "",
           "| N | Sorteos donde ningún perfil cambia de nivel | Orden entre perfiles conservado (promedio de pares) |", "|---|---|---|"]
    for spread, _, allsame, order in sims:
        md.append(f"| {spread} | {100 * allsame:.1f} % | {100 * order:.1f} % |")
    md += ["", "Estabilidad del nivel por perfil (porcentaje de sorteos con el mismo nivel que el base):", "",
           "| Perfil | " + " | ".join(f"+-{s[0]}" for s in sims) + " |", "|---|" + "---|" * len(sims)]
    for i, p in enumerate(profs):
        md.append(f"| {name(p)} | " + " | ".join(f"{100 * s[1][i]:.1f} %" for s in sims) + " |")
    path = os.path.join(a.out, "sensitivity_summary.md")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(md) + "\n")
    print("\n".join(md))
    print(f"\n-> {path}")


if __name__ == "__main__":
    main()
