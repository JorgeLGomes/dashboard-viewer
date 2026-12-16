"""Acesso somente-leitura aos produtos em DATA_DIR (catálogo STAC, cubos Zarr e COGs).

Nada neste módulo escreve em DATA_DIR: os Zarr são abertos com xr.open_zarr (modo "r") e os COGs
com rasterio em modo leitura.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
import xarray as xr
from dotenv import load_dotenv
from rasterio.enums import Resampling
from rasterio.windows import Window, from_bounds

RAIZ_REPO = Path(__file__).resolve().parent.parent

COLECOES = {
    "t2_ciclo_diurno": "Ciclo diurno",
    "t2_distribuicao": "Distribuição",
}
FASES = ["todos", "neutro", "el_nino", "la_nina"]
NOMES_FASE = {"todos": "Todos os anos", "neutro": "Neutro", "el_nino": "El Niño", "la_nina": "La Niña"}
MESES = [f"{m:02d}" for m in range(1, 13)]
ESTACOES = ["djf", "mam", "jja", "son"]
PERIODOS = MESES + ESTACOES
HORAS_3H = ["00", "03", "06", "09", "12", "15", "18", "21"]  # usado só se o catálogo não listar as horas
# bandas dos COGs da distribuição: 23 quantis, média, desvio
BANDAS_DIST = [
    "p1", "p2_5", "p5", "p10", "p15", "p20", "p25", "p30", "p35", "p40", "p45", "p50",
    "p55", "p60", "p65", "p70", "p75", "p80", "p85", "p90", "p95", "p97_5", "p99",
    "media", "desvio",
]


def data_dir() -> Path:
    """Lê DATA_DIR do .env do repositório (ou do ambiente)."""
    load_dotenv(RAIZ_REPO / ".env")
    valor = os.environ.get("DATA_DIR")
    if not valor:
        raise RuntimeError("DATA_DIR não definido: copie .env.example para .env e ajuste o caminho.")
    caminho = Path(valor)
    if not (caminho / "catalog.json").is_file():
        raise RuntimeError(f"catalog.json não encontrado em DATA_DIR={caminho}")
    return caminho


def carregar_catalogo(raiz: Path) -> pd.DataFrame:
    """Uma linha por item STAC (fase × período) de cada coleção."""
    linhas = []
    for colecao in COLECOES:
        for arq in sorted((raiz / colecao / "items").glob("*.json")):
            item = json.loads(arq.read_text())
            p = item["properties"]
            assets = item["assets"]
            linhas.append({
                "colecao": colecao,
                "id": item["id"],
                "titulo": p.get("title", ""),
                "fase": p.get("enso:fase"),
                "periodo": p.get("periodo"),
                "periodo_nome": p.get("periodo_nome"),
                "n_meses": p.get("n_meses"),
                "n_arquivos": len(assets),
                "assets": {k: str((arq.parent / a["href"]).resolve()) for k, a in assets.items()},
                "item_json": str(arq),
            })
    df = pd.DataFrame(linhas)
    df["fase"] = pd.Categorical(df["fase"], FASES, ordered=True)
    df["periodo"] = pd.Categorical(df["periodo"], PERIODOS, ordered=True)
    return df.sort_values(["colecao", "fase", "periodo"]).reset_index(drop=True)


def abrir_cubo(raiz: Path, colecao: str) -> xr.Dataset:
    """Abre o cubo Zarr (preguiçoso, via dask); open_zarr sempre abre em modo "r"."""
    return xr.open_zarr(raiz / colecao / f"{colecao}.zarr", consolidated=True)


def _ponto(da: xr.DataArray, lat: float, lon: float) -> xr.DataArray:
    return da.sel(lat=lat, lon=lon, method="nearest")


def ponto_mais_proximo(ds: xr.Dataset, lat: float, lon: float) -> tuple[float, float]:
    p = ds[["lat", "lon"]].sel(lat=lat, lon=lon, method="nearest")
    return float(p.lat), float(p.lon)


def serie_ciclo_diurno(ds: xr.Dataset, lat: float, lon: float, periodo: str) -> pd.DataFrame:
    """T2 média por hora UTC (linhas) × fase (colunas)."""
    da = _ponto(ds["t2"], lat, lon).sel(periodo=periodo).load()
    df = da.to_pandas().T  # hora × fase
    df.index = [f"{h:02d}" for h in df.index]
    df.index.name = "hora_utc"
    return df[FASES]


def serie_ciclo_anual(ds: xr.Dataset, lat: float, lon: float) -> pd.DataFrame:
    """T2 média diária por mês (linhas) × fase (colunas)."""
    da = _ponto(ds["t2_media_diaria"], lat, lon).sel(periodo=MESES).load()
    df = da.to_pandas().T
    df.index.name = "mes"
    return df[FASES]


def serie_quantis(ds: xr.Dataset, lat: float, lon: float, periodo: str, hora: str) -> pd.DataFrame:
    """Quantis da T2 (linhas, em %) × fase (colunas); xarray aplica scale_factor e _FillValue."""
    da = _ponto(ds["q"], lat, lon).sel(periodo=periodo, hora=hora).load()
    df = da.to_pandas().T  # quantil × fase
    df.index.name = "quantil_pct"
    return df[FASES]


def media_desvio(ds: xr.Dataset, lat: float, lon: float, periodo: str, hora: str) -> pd.DataFrame:
    sub = ds[["media", "desvio"]].sel(lat=lat, lon=lon, method="nearest").sel(periodo=periodo, hora=hora).load()
    return pd.DataFrame({"media": sub["media"].to_pandas(), "desvio": sub["desvio"].to_pandas()}).loc[FASES]


def n_meses(ds: xr.Dataset) -> pd.DataFrame:
    df = ds["n_meses"].load().to_pandas()
    return df.loc[FASES, PERIODOS]


def horas_cog(raiz: Path, colecao: str) -> list[str]:
    """Horas UTC ('00'..'23') com COG, pelos summaries da coleção STAC (ciclo diurno: horas_utc; distribuição: hora)."""
    resumo = json.loads((raiz / colecao / "collection.json").read_text()).get("summaries", {})
    horas = resumo.get("horas_utc") or resumo.get("hora") or HORAS_3H
    return [f"{int(h):02d}" for h in horas if str(h) != "todas"]


def horas_zarr(ds: xr.Dataset) -> list[str]:
    """Horas UTC ('00'..'23') do cubo, sem 'todas'."""
    return [f"{int(h):02d}" for h in ds["hora"].values if str(h) != "todas"]


def caminho_cog(catalogo: pd.DataFrame, colecao: str, fase: str, periodo: str, hora: str) -> str:
    """hora: '00'..'23' (as de horas_cog), ou 'media' (ciclo diurno) / 'todas' (distribuição)."""
    linha = catalogo[(catalogo.colecao == colecao) & (catalogo.fase == fase) & (catalogo.periodo == periodo)]
    if linha.empty:
        raise KeyError(f"item não encontrado: {colecao} {fase} {periodo}")
    assets = linha.iloc[0]["assets"]
    if colecao == "t2_ciclo_diurno":
        chave = "t2_media" if hora == "media" else f"t2_{hora}Z"
    else:
        chave = "t2q_todas" if hora == "todas" else f"t2q_{hora}Z"
    return assets[chave]


def ler_cog(caminho: str, banda: int = 1, max_lado: int = 900,
            caixa: tuple[float, float, float, float] | None = None) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Lê uma banda, reduzida para no máximo max_lado pixels (usa as overviews do COG).

    caixa = (lon_min, lon_max, lat_min, lat_max) lê só essa janela: quanto menor a caixa, maior a
    resolução, até a nativa (0,1°). Retorna (valores, lats, lons) com lats decrescentes.
    """
    with rasterio.open(caminho) as src:
        b = src.bounds
        if caixa is None:
            janela = Window(0, 0, src.width, src.height)
        else:
            lon0, lon1, lat0, lat1 = caixa
            lon0, lon1 = max(min(lon0, lon1), b.left), min(max(lon0, lon1), b.right)
            lat0, lat1 = max(min(lat0, lat1), b.bottom), min(max(lat0, lat1), b.top)
            janela = from_bounds(lon0, lat0, lon1, lat1, src.transform).round_offsets().round_lengths()
            janela = janela.intersection(Window(0, 0, src.width, src.height))
        fator = max(1, int(np.ceil(max(janela.width, janela.height) / max_lado)))
        h, w = max(1, int(janela.height // fator)), max(1, int(janela.width // fator))
        arr = src.read(banda, window=janela, out_shape=(h, w), resampling=Resampling.average, masked=True)
        esq, baixo, dir_, topo = rasterio.windows.bounds(janela, src.transform)
    valores = arr.filled(np.nan).astype("float32")
    dy, dx = (topo - baixo) / h, (dir_ - esq) / w
    lats = topo - dy * (np.arange(h) + 0.5)
    lons = esq + dx * (np.arange(w) + 0.5)
    return valores, lats, lons


# ---------------------------------------------------------------- contornos (Natural Earth, no repositório)
ARQ_CONTORNOS = Path(__file__).resolve().parent / "contornos.npz"


def carregar_contornos() -> dict[str, np.ndarray]:
    """Camadas (N, 2) lon/lat com linhas separadas por NaN; gerado por tools/preparar_contornos.py."""
    with np.load(ARQ_CONTORNOS) as z:
        return {k: z[k] for k in z.files}


def recortar_linhas(linhas: np.ndarray, caixa: tuple[float, float, float, float] | None,
                    passo: int = 1) -> tuple[np.ndarray, np.ndarray]:
    """Recorta as linhas à caixa (lon_min, lon_max, lat_min, lat_max) e, com passo > 1, rarefaz os pontos.

    Retorna (lons, lats) com NaN entre as linhas, prontos para um go.Scatter em modo "lines".
    """
    pts = linhas
    if passo > 1:
        finito = np.isfinite(pts[:, 0])
        idx = np.arange(len(pts))
        # mantém separadores, o 1º e o último ponto de cada linha e um a cada `passo`
        borda = np.zeros(len(pts), bool)
        borda[:-1] |= ~finito[1:]
        borda[1:] |= ~finito[:-1]
        pts = pts[~finito | borda | (idx % passo == 0)]
    if caixa is not None:
        lon0, lon1, lat0, lat1 = caixa
        folga_x, folga_y = (lon1 - lon0) * 0.02, (lat1 - lat0) * 0.02
        dentro = ((pts[:, 0] >= lon0 - folga_x) & (pts[:, 0] <= lon1 + folga_x)
                  & (pts[:, 1] >= lat0 - folga_y) & (pts[:, 1] <= lat1 + folga_y))
        manter = dentro.copy()
        manter[1:] |= dentro[:-1]
        manter[:-1] |= dentro[1:]
        pts = pts.copy()
        pts[~manter] = np.nan
    finito = np.isfinite(pts[:, 0])
    # remove NaN repetidos (e no início)
    util = finito | np.concatenate([[False], finito[:-1]])
    pts = pts[util]
    return pts[:, 0], pts[:, 1]
