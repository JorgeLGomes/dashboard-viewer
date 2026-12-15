"""Gera src/contornos.npz (linhas de costa, fronteiras de países e divisas dos estados do Brasil).

Fonte: Natural Earth (domínio público), shapefiles instalados com o Magics em /usr/share/magics.
Uso (só é preciso rodar de novo para trocar a fonte ou o recorte):

    .venv/bin/pip install -r requirements-dev.txt
    .venv/bin/python tools/preparar_contornos.py [pasta_natural_earth]

Cada camada vira um array float32 (N, 2) de lon/lat com linhas separadas por NaN, recortado ao
domínio do SisMOM/Eta 10 km (com 1° de folga).
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import shapefile  # pyshp

RAIZ = Path(__file__).resolve().parent.parent
SAIDA = RAIZ / "src" / "contornos.npz"
CAIXA = (-136.4, 46.2, -67.5, 40.6)  # lon_min, lon_max, lat_min, lat_max (domínio + 1°)

CAMADAS = {
    # nome: (arquivo, filtro por registro)
    "costa_50m": ("50m/ne_50m_land", None),
    "costa_10m": ("10m/ne_10m_land", None),
    "paises": ("50m/ne_50m_admin_0_boundary_lines_land", None),
    "estados_br": ("10m/ne_10m_admin_1_states_provinces_lines", lambda r: r.get("adm0_a3") == "BRA"),
}


def _partes(shape) -> list[np.ndarray]:
    pts = np.asarray(shape.points, dtype="float64")
    limites = list(shape.parts) + [len(pts)]
    return [pts[a:b] for a, b in zip(limites[:-1], limites[1:]) if b - a > 1]


def _recortar(seg: np.ndarray) -> list[np.ndarray]:
    """Divide o segmento onde ele sai da caixa (mantém 1 ponto fora para a linha chegar à borda)."""
    dentro = ((seg[:, 0] >= CAIXA[0]) & (seg[:, 0] <= CAIXA[1])
              & (seg[:, 1] >= CAIXA[2]) & (seg[:, 1] <= CAIXA[3]))
    if not dentro.any():
        return []
    manter = dentro.copy()
    manter[1:] |= dentro[:-1]
    manter[:-1] |= dentro[1:]
    pedacos, atual = [], []
    for ok, p in zip(manter, seg):
        if ok:
            atual.append(p)
        elif atual:
            pedacos.append(np.array(atual)); atual = []
    if atual:
        pedacos.append(np.array(atual))
    return [p for p in pedacos if len(p) > 1]


def extrair(arquivo: Path, filtro) -> np.ndarray:
    leitor = shapefile.Reader(str(arquivo))
    campos = [f[0] for f in leitor.fields[1:]]
    pedacos = []
    for i in range(len(leitor)):
        if filtro and not filtro(dict(zip(campos, leitor.record(i)))):
            continue
        for parte in _partes(leitor.shape(i)):
            pedacos.extend(_recortar(parte))
    saida = []
    for p in pedacos:
        saida.append(p)
        saida.append(np.full((1, 2), np.nan))
    return np.concatenate(saida).astype("float32") if saida else np.empty((0, 2), "float32")


def main():
    fonte = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/usr/share/magics")
    camadas = {}
    for nome, (rel, filtro) in CAMADAS.items():
        camadas[nome] = extrair(fonte / rel, filtro)
        print(f"{nome}: {np.isfinite(camadas[nome][:, 0]).sum()} pontos")
    np.savez_compressed(SAIDA, **camadas)
    print(f"{SAIDA} ({SAIDA.stat().st_size / 1e6:.2f} MB)")


if __name__ == "__main__":
    main()
