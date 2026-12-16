"""Dashboard Streamlit das climatologias de T2 por fase ENSO (SisMOM/Eta 10 km).

Rodar:  .venv/bin/streamlit run src/app.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dados as d  # noqa: E402

st.set_page_config(page_title="Climatologia da Temperatura em 2m - ERA5", layout="wide")
st.markdown("""<style>
/* sem esmaecer a página enquanto o script roda de novo (evita o "pisca" ao trocar o ponto) */
[data-stale="true"] { opacity: 1 !important; transition: none !important; }
/* botão de recolher a barra "Seleção" sempre visível (por padrão só aparece ao passar o mouse) */
[data-testid="stSidebarCollapseButton"] { display: inline-flex !important; visibility: visible !important; opacity: 1 !important; }
/* o Streamlit dá margem -1rem ao contêiner de markdown; nas linhas em HTML isso cobria o texto */
[data-testid="stMarkdownContainer"]:has(> .medias), [data-testid="stMarkdownContainer"]:has(> .cabecalho) { margin-bottom: 0 !important; }
/* no mapa, cursor em cruz fina de 19 px (SVG; ~20% menor que o padrão) no lugar da mão, que cobria o valor */
.stPlotlyChart .nsewdrag, .stPlotlyChart .nsewdrag.cursor-pan, .stPlotlyChart .nsewdrag.cursor-crosshair,
.stPlotlyChart .nsewdrag.cursor-move { cursor: url("data:image/svg+xml,%3Csvg xmlns=%27http://www.w3.org/2000/svg%27 width=%2719%27 height=%2719%27%3E%3Cpath d=%27M9.5 0v19M0 9.5h19%27 stroke=%27white%27 stroke-width=%273%27/%3E%3Cpath d=%27M9.5 0v19M0 9.5h19%27 stroke=%27black%27 stroke-width=%271%27/%3E%3C/svg%3E") 9 9, crosshair !important; }
.medias { display: flex; flex-wrap: wrap; gap: .4rem 1.2rem; align-items: baseline; font-size: .9rem;
          line-height: 1.6; min-height: 1.6em; }
.medias b { font-weight: 600; }
.medias .fase { white-space: nowrap; }
.medias .dif { color: #777; font-size: .8rem; }
/* layout compacto: menos margem no topo, título numa linha, rótulos e campos menores */
.block-container { padding-top: 2.6rem !important; padding-bottom: 1rem !important; }
.cabecalho { display: flex; flex-wrap: wrap; gap: .2rem 1rem; align-items: baseline; }
.cabecalho b { font-size: 1.6rem; font-weight: 700; line-height: 1.2; }
.cabecalho span { font-size: .8rem; color: #777; }
.cabecalho { margin-top: -.3rem; }
section.main [data-testid="stVerticalBlock"], [data-testid="stMain"] [data-testid="stVerticalBlock"] { gap: .3rem; }
[data-testid="stMain"] [data-testid="stHorizontalBlock"] { gap: .6rem; }
[data-testid="stMain"] [data-testid="stWidgetLabel"] { min-height: 0 !important; margin-bottom: 0 !important; }
[data-testid="stMain"] [data-testid="stWidgetLabel"] p { font-size: .72rem !important; line-height: 1.05; color: #555; }
[data-testid="stHeader"] { height: 2.2rem !important; min-height: 2.2rem !important; }
[data-testid="stMain"] [data-testid="stSelectbox"] .react-aria-ComboBox,
[data-testid="stMain"] [data-testid="stSelectbox"] .react-aria-ComboBox > div { height: 1.8rem !important; min-height: 1.8rem !important; font-size: .82rem; }
[data-testid="stMain"] [data-testid="stNumberInputContainer"], [data-testid="stMain"] [data-baseweb="input"] { height: 1.8rem !important; }
[data-testid="stMain"] [data-testid="stNumberInput"] input { font-size: .85rem; padding-top: 0; padding-bottom: 0; }
[data-testid="stMain"] [data-testid="stBaseButton-secondary"] { min-height: 1.8rem !important; height: 1.8rem; padding-top: 0 !important; padding-bottom: 0 !important; }
[data-testid="stMain"] [data-testid="stButtonGroup"] button { min-height: 1.7rem !important; height: 1.7rem; padding: 0 .6rem !important; font-size: .8rem; }
[data-testid="stMain"] [data-baseweb="tab-list"] button { padding-top: 0; padding-bottom: .1rem; height: 2rem; }
[data-testid="stMain"] [data-baseweb="tab-panel"] { padding-top: .25rem; }
/* ponto escolhido no mapa com o mesmo 📍 da linha de médias, com a ponta sobre o ponto: o Plotly não tem
   esse símbolo, então o CSS troca o desenho dos marcadores do mapa por um retângulo preenchido com o emoji
   (padrão SVG #pin-emoji, abaixo). Onde não houver suporte à propriedade "d", fica o × do Plotly. */
.st-key-mapa .scatterlayer path.point {
  d: path("M-8,-26 H8 V0 H-8 Z");
  fill: url(#pin-emoji) !important; fill-opacity: 1 !important; stroke: none !important; }
</style>
<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>
<pattern id="pin-emoji" patternUnits="userSpaceOnUse" x="-17.5" y="-33" width="40" height="40">
<text x="4" y="28" font-size="22" font-family="'Noto Color Emoji','Apple Color Emoji','Segoe UI Emoji',sans-serif">📍</text>
</pattern></defs></svg>""", unsafe_allow_html=True)

CORES_FASE = {"todos": "#333333", "neutro": "#8c8c8c", "el_nino": "#d62728", "la_nina": "#1f77b4"}
NOMES_PERIODO = {**{m: n for m, n in zip(d.MESES, "jan fev mar abr mai jun jul ago set out nov dez".split())},
                 "djf": "DJF", "mam": "MAM", "jja": "JJA", "son": "SON"}


# ---------------------------------------------------------------- cache (memória, sem disco)
@st.cache_data(show_spinner="Lendo catálogo…")
def catalogo(raiz: str) -> pd.DataFrame:
    return d.carregar_catalogo(Path(raiz))


@st.cache_resource(show_spinner="Abrindo cubos Zarr…")
def cubo(raiz: str, colecao: str):
    return d.abrir_cubo(Path(raiz), colecao)


@st.cache_data(show_spinner=False)
def horas(raiz: str) -> dict:
    """Horas disponíveis: mapas (COGs de cada coleção) e distribuição no ponto (Zarr; pode ser horária
    mesmo quando os COGs da distribuição são de 3 em 3 h)."""
    return {"cog": {c: d.horas_cog(Path(raiz), c) for c in d.COLECOES},
            "dist_ponto": d.horas_zarr(cubo(raiz, "t2_distribuicao"))}


@st.cache_data(show_spinner=False, max_entries=32)
def mapa(caminho: str, banda: int, caixa: tuple | None = None):
    return d.ler_cog(caminho, banda, caixa=caixa)


@st.cache_resource(show_spinner=False)
def contornos():
    return d.carregar_contornos()


@st.cache_data(show_spinner=False, max_entries=256)
def consulta_ponto(raiz: str, lat: float, lon: float, periodo: str, hora_dist: str):
    cd, dist = cubo(raiz, "t2_ciclo_diurno"), cubo(raiz, "t2_distribuicao")
    return {
        "ponto": d.ponto_mais_proximo(cd, lat, lon),
        "diurno": d.serie_ciclo_diurno(cd, lat, lon, periodo),
        "anual": d.serie_ciclo_anual(cd, lat, lon),
        "quantis": d.serie_quantis(dist, lat, lon, periodo, hora_dist),
        "media_desvio": d.media_desvio(dist, lat, lon, periodo, hora_dist),
        "n_meses": d.n_meses(dist)[periodo],
    }


def figura_graficos(r: dict, fases: list[str], rot_hd: str, altura: int, margem: dict) -> go.Figure:
    """Os quatro gráficos do ponto numa só figura 2×2, com a mesma altura do mapa."""
    fig = make_subplots(rows=2, cols=2, vertical_spacing=0.17, horizontal_spacing=0.13, subplot_titles=(
        "Ciclo diurno médio", "Ciclo anual (média diária)",
        f"Quantis da T2 · {rot_hd}", "Quantis: diferença vs “Todos”"))
    meses = [NOMES_PERIODO[m] for m in r["anual"].index]
    for f in fases:
        estilo = dict(color=CORES_FASE[f], width=2.5 if f == "todos" else 1.8)
        comum = dict(name=f"{d.NOMES_FASE[f]} (n={r['n_meses'][f]})", legendgroup=f, mode="lines+markers", line=estilo, marker=dict(size=4))
        fig.add_scatter(x=r["diurno"].index, y=r["diurno"][f], **comum, row=1, col=1)
        fig.add_scatter(x=meses, y=r["anual"][f], **comum, showlegend=False, row=1, col=2)
        fig.add_scatter(x=r["quantis"].index, y=r["quantis"][f], **comum, showlegend=False, row=2, col=1)
        if f != "todos":
            fig.add_scatter(x=r["quantis"].index, y=r["quantis"][f] - r["quantis"]["todos"], **comum,
                            showlegend=False, row=2, col=2)
    fig.update_xaxes(title_text="hora UTC", tickvals=[h for h in r["diurno"].index if int(h) % 3 == 0],
                     row=1, col=1)
    fig.update_xaxes(title_text="mês", tickangle=0, tickvals=meses, ticktext=[m[0].upper() for m in meses],
                     row=1, col=2)
    fig.update_xaxes(title_text="quantil (%)", row=2, col=1)
    fig.update_xaxes(title_text="quantil (%)", row=2, col=2)
    for (lin, col), y in {(1, 1): "T2 (°C)", (1, 2): "T2 (°C)", (2, 1): "T2 (°C)", (2, 2): "K"}.items():
        fig.update_yaxes(title_text=y, title_standoff=4, row=lin, col=col)
    fig.add_hline(y=0, line=dict(color="#999", width=1), row=2, col=2)
    for col in (1, 2):  # metade central da distribuição e mediana
        fig.add_vrect(x0=25, x1=75, fillcolor="#888", opacity=0.12, line_width=0, layer="below", row=2, col=col)
        fig.add_vline(x=50, line=dict(color="#888", width=1, dash="dot"), layer="below", row=2, col=col)
    fig.add_annotation(text="Q25–Q75", x=50, xref="x3", y=0.01, yref="y3 domain", yanchor="bottom",
                       showarrow=False, font=dict(size=10, color="#666"))
    fig.update_annotations(font_size=12)
    fig.update_layout(height=altura, margin=dict(margem, b=margem["b"] + 38), hovermode="x unified",
                      legend=dict(title=dict(text="n = meses no período:", font=dict(size=11)), orientation="h", x=0.5, xanchor="center", y=-0.095, yanchor="top"))
    return fig


def so_onde_ha_dado(cx: np.ndarray, cy: np.ndarray, valores: np.ndarray, lats: np.ndarray, lons: np.ndarray):
    """Corta as linhas fora da área com dados (a grade do Eta não é retangular em lat/lon)."""
    if len(cx) == 0 or len(lats) < 2 or len(lons) < 2:
        return cx, cy
    i = np.round((lats[0] - np.nan_to_num(cy, nan=1e9)) / (lats[0] - lats[1])).astype(np.int64)
    j = np.round((np.nan_to_num(cx, nan=1e9) - lons[0]) / (lons[1] - lons[0])).astype(np.int64)
    ok = (i >= 0) & (i < len(lats)) & (j >= 0) & (j < len(lons))
    tem = np.zeros(len(cx), bool)
    tem[ok] = np.isfinite(valores[i[ok], j[ok]])
    cx, cy = cx.astype("float64"), cy.astype("float64")
    cx[~tem], cy[~tem] = np.nan, np.nan
    return cx, cy


def figura_vazia(texto: str, altura: int, margem: dict) -> go.Figure:
    fig = go.Figure()
    fig.add_annotation(text=texto, showarrow=False, font=dict(size=15), x=0.5, y=0.5, xref="paper", yref="paper")
    fig.update_layout(height=altura, margin=margem, xaxis=dict(visible=False), yaxis=dict(visible=False))
    return fig


# ---------------------------------------------------------------- barra lateral
try:
    RAIZ = str(d.data_dir())
except RuntimeError as e:
    st.error(str(e))
    st.stop()

cat = catalogo(RAIZ)

# ---------------------------------------------------------------- estado: ponto e zoom
LIM_LAT, LIM_LON = (-66.5, 39.5), (-135.3, 45.1)
DOMINIO = (LIM_LON[0], LIM_LON[1], LIM_LAT[0], LIM_LAT[1])  # (lon_min, lon_max, lat_min, lat_max)
MAX_CLICAVEIS = 18_000  # pontos da camada clicável (SVG, sem WebGL): mais = mais preciso e mais lento
ZOOM_MIN = 2.0  # menor janela (graus) no zoom
ALTURA_PAINEL = 680  # px: altura comum do mapa e da figura de gráficos (mesma extensão vertical)
PROPORCAO_PAINEL = 0.92  # altura/largura da área útil do mapa (coluna de 60%, barra de cores embaixo): ~1,15 em 1366 px, 0,92 em 1600, 0,7 em 1920
MARGEM_PAINEL = dict(l=10, r=10, t=28, b=10)
# contornos (Natural Earth): nome na interface -> estilo da linha
ESTILO_CONTORNO = {"Costa": dict(color="#111", width=0.9),
                   "Países": dict(color="#222", width=0.8),
                   "Estados do Brasil": dict(color="#333", width=0.8, dash="dot")}
st.session_state.setdefault("lat", -15.8)
st.session_state.setdefault("lon", -47.9)
st.session_state.setdefault("zoom", None)  # começa no domínio inteiro (None); senão (lon_min, lon_max, lat_min, lat_max)


def _limitar(v: float, lim: tuple[float, float]) -> float:
    return round(min(max(float(v), lim[0]), lim[1]), 2)


def _caixa_centrada(lon: float, lat: float, larg: float, alt: float):
    """Caixa centrada em (lon, lat), ampliada para a proporção do painel e deslocada para dentro do domínio."""
    larg, alt = max(larg, ZOOM_MIN), max(alt, ZOOM_MIN)
    if alt / larg < PROPORCAO_PAINEL:
        alt = larg * PROPORCAO_PAINEL
    else:
        larg = alt / PROPORCAO_PAINEL
    larg_dom, alt_dom = DOMINIO[1] - DOMINIO[0], DOMINIO[3] - DOMINIO[2]
    if larg >= larg_dom and alt >= alt_dom:
        return None
    larg, alt = min(larg, larg_dom), min(alt, alt_dom)
    lon = min(max(lon, DOMINIO[0] + larg / 2), DOMINIO[1] - larg / 2)
    lat = min(max(lat, DOMINIO[2] + alt / 2), DOMINIO[3] - alt / 2)
    return (lon - larg / 2, lon + larg / 2, lat - alt / 2, lat + alt / 2)


def zoom_mais():
    """Aproxima 2× em torno do ponto escolhido."""
    z = st.session_state["zoom"] or DOMINIO
    st.session_state["zoom"] = _caixa_centrada(st.session_state["lon"], st.session_state["lat"],
                                               (z[1] - z[0]) / 2, (z[3] - z[2]) / 2)


def zoom_menos():
    """Afasta 2× mantendo o centro da vista."""
    z = st.session_state["zoom"]
    if z is not None:
        st.session_state["zoom"] = _caixa_centrada((z[0] + z[1]) / 2, (z[2] + z[3]) / 2,
                                                   (z[1] - z[0]) * 2, (z[3] - z[2]) * 2)


def zoom_dominio():
    st.session_state["zoom"] = None


def ao_selecionar_mapa():
    """Callback do mapa (roda antes do rerun, então pode alterar lat/lon dos number_input).

    Retângulo (ferramenta "Box Select") → zoom na área; clique num ponto → escolhe o ponto.
    """
    sel = st.session_state["mapa"].selection
    caixas = sel.get("box") or []
    if caixas and len(caixas[0].get("x", [])) == 2:
        (x0, x1), (y0, y1) = caixas[0]["x"], caixas[0]["y"]
        lon_c, lat_c = (x0 + x1) / 2, (y0 + y1) / 2
        st.session_state["zoom"] = _caixa_centrada(lon_c, lat_c, abs(x1 - x0), abs(y1 - y0))
        return
    pontos = sel.get("points") or []
    p = next((p for p in pontos if p.get("curve_number", p.get("curveNumber")) == 1), None)  # 1 = camada clicável
    if p is None or p.get("x") is None or p.get("y") is None:
        return
    st.session_state["lat"] = _limitar(p["y"], LIM_LAT)
    st.session_state["lon"] = _limitar(p["x"], LIM_LON)
    st.session_state["veio_do_clique"] = True  # o mapa já mostra o ponto (seleção do Plotly): não mexer na figura

with st.sidebar:
    st.header("Seleção")
    if st.button("🔄 Recarregar dados", width="stretch",
                 help="Limpa o cache e relê catálogo, Zarr e COGs de DATA_DIR"):
        st.cache_data.clear()
        st.cache_resource.clear()
        st.rerun()
    fases_sel = st.multiselect("Fases ENSO", d.FASES, default=d.FASES, format_func=d.NOMES_FASE.get)
    periodo = st.selectbox("Período", d.PERIODOS, index=12, format_func=NOMES_PERIODO.get)
    st.caption(f"DATA_DIR: `{RAIZ}`  \nSomente leitura.")

if not fases_sel:
    st.warning("Selecione ao menos uma fase.")
    st.stop()

st.markdown("<div class='cabecalho'><b>Climatologia da Temperatura em 2m - Fonte: ERA5</b>"
            "<span title='Fases pelo ONI (CPC) desde 1950 e Niño 3.4 da ERA5 antes.'>1940–2025, por fase ENSO, na grade do SisMOM/Eta 10 km, "
            "ajustada ao relevo (6,5 K/km) ⓘ</span></div>", unsafe_allow_html=True)

aba_cat, aba_mapa = st.tabs(["📋 Catálogo", "🗺️ Mapa e ponto"])

# ---------------------------------------------------------------- catálogo
with aba_cat:
    c1, c2, c3 = st.columns(3)
    col_f = c1.multiselect("Coleção", list(d.COLECOES), default=list(d.COLECOES), format_func=d.COLECOES.get)
    fase_f = c2.multiselect("Fase", d.FASES, default=fases_sel, format_func=d.NOMES_FASE.get)
    per_f = c3.multiselect("Período", d.PERIODOS, default=[], format_func=NOMES_PERIODO.get,
                           placeholder="todos os períodos")
    texto = st.text_input("Buscar no título", "")

    filtro = cat.colecao.isin(col_f) & cat.fase.isin(fase_f)
    if per_f:
        filtro &= cat.periodo.isin(per_f)
    if texto:
        filtro &= cat.titulo.str.contains(texto, case=False, regex=False)
    vis = cat[filtro].copy()
    vis["colecao"] = vis.colecao.map(d.COLECOES)
    vis["arquivos"] = vis.assets.map(lambda a: ", ".join(Path(p).name for p in a.values()))
    st.caption(f"{len(vis)} de {len(cat)} itens STAC")
    st.dataframe(
        vis[["colecao", "id", "titulo", "fase", "periodo_nome", "n_meses", "n_arquivos", "arquivos"]],
        hide_index=True, width="stretch", height=420,
        column_config={
            "colecao": "Coleção", "id": "Item", "titulo": "Título", "fase": "Fase",
            "periodo_nome": "Período", "n_arquivos": "COGs", "arquivos": "Arquivos",
            "n_meses": st.column_config.ProgressColumn("Meses na média", format="%d", min_value=0, max_value=258),
        },
    )

    st.subheader("Número de meses usados na média (fase × período)")
    nm = d.n_meses(cubo(RAIZ, "t2_ciclo_diurno"))
    nm.index = [d.NOMES_FASE[f] for f in nm.index]
    nm.columns = [NOMES_PERIODO[p] for p in nm.columns]
    st.dataframe(nm, width="stretch")
    st.caption("Poucos meses (ex.: El Niño em abr–mai) tornam a média e os quantis da fase menos robustos.")

# ---------------------------------------------------------------- mapa e ponto
@st.fragment
def painel_mapa(periodo: str, fases_sel: list[str]):
    """Fragment: clique, zoom e campos do ponto rodam só este painel, não a página inteira."""
    # controles do mapa
    c1, c2, c3, c4, c5 = st.columns([3, 3, 3, 3, 4])
    colecao = c1.selectbox("Produto do mapa", list(d.COLECOES), format_func=d.COLECOES.get, key="produto")
    if colecao == "t2_ciclo_diurno":
        hora_m = c2.selectbox("Hora do mapa", ["media"] + horas(RAIZ)["cog"][colecao],
                              format_func=lambda h: "média diária" if h == "media" else f"{h} UTC")
        banda_nome, banda = "T2 média", 1
    else:
        hora_m = c2.selectbox("Hora do mapa", ["todas"] + horas(RAIZ)["cog"][colecao],
                              format_func=lambda h: "todos os horários" if h == "todas" else f"{h} UTC")
        banda_nome = c3.selectbox("Variável", d.BANDAS_DIST, index=d.BANDAS_DIST.index("media"))
        banda = d.BANDAS_DIST.index(banda_nome) + 1
    fase_m = c4.selectbox("Fase do mapa", fases_sel, format_func=d.NOMES_FASE.get, key="fase_mapa")
    camadas = c5.pills("Contornos", list(ESTILO_CONTORNO), selection_mode="multi", default=["Costa"],
                       key="contornos") or []

    # ponto e zoom
    c1, c2, c3, c4, c5, c6, c7 = st.columns([2, 2, 2, 1, 1, 1, 3], vertical_alignment="bottom")
    lat = c1.number_input("Latitude", *LIM_LAT, step=0.1, format="%.2f", key="lat")
    lon = c2.number_input("Longitude", *LIM_LON, step=0.1, format="%.2f", key="lon")
    hora_d = c3.selectbox("Hora da distribuição", ["todas"] + horas(RAIZ)["dist_ponto"],
                          format_func=lambda h: "todos os horários" if h == "todas" else f"{h} UTC")
    c4.button("➕", on_click=zoom_mais, key="zoom_mais", help="Aproximar (2×) em torno do ponto", width="stretch")
    c5.button("➖", on_click=zoom_menos, key="zoom_menos", help="Afastar (2×)", width="stretch",
              disabled=st.session_state["zoom"] is None)
    c6.button("🌎", on_click=zoom_dominio, key="zoom_dominio", help="Domínio inteiro", width="stretch",
              disabled=st.session_state["zoom"] is None)
    anomalia = c7.toggle("Anomalia vs “Todos os anos”", value=False, disabled=fase_m == "todos", key="anomalia")

    # leitura do mapa (janela do zoom, até a resolução nativa de 0,1°)
    zoom = st.session_state["zoom"]
    caminho = d.caminho_cog(cat, colecao, fase_m, periodo, hora_m)
    valores, lats, lons = mapa(caminho, banda, zoom)
    unidade = "K" if banda_nome == "desvio" else "°C"
    if anomalia and fase_m != "todos":
        base, _, _ = mapa(d.caminho_cog(cat, colecao, "todos", periodo, hora_m), banda, zoom)
        valores = valores - base
        lim = float(np.nanpercentile(np.abs(valores), 99)) if np.isfinite(valores).any() else 1.0
        escala, zmin, zmax, unidade = "RdBu_r", -(lim or 1.0), lim or 1.0, "K"
        titulo = f"Anomalia {d.NOMES_FASE[fase_m]} − Todos"
    else:
        validos = valores[np.isfinite(valores)]
        zmin, zmax = (np.percentile(validos, [1, 99]) if validos.size else (0, 1))
        escala, titulo = "Turbo", d.NOMES_FASE[fase_m]
    valores = np.round(valores, 2)  # JSON do mapa ~2× menor
    rot_hora = {"media": "média diária", "todas": "todos os horários"}.get(hora_m, f"{hora_m} UTC")
    resol = abs(float(lons[1] - lons[0])) if len(lons) > 1 else 0.1

    fig = go.Figure(go.Heatmap(z=valores, x=lons, y=lats, colorscale=escala, zmin=float(zmin), zmax=float(zmax),
                               colorbar=dict(title=dict(text=unidade, side="right"), orientation="h", thickness=12, len=0.9,
                                             x=0.5, xanchor="center", y=-0.09, yanchor="top"),
                               hoverinfo="skip"))
    # Heatmap não é selecionável no Streamlit: uma camada invisível de pontos (scatter SVG, sem WebGL;
    # só onde há dado, no máximo MAX_CLICAVEIS) recebe hover e clique. Com zoom, fica mais densa.
    ii, jj = np.nonzero(np.isfinite(valores))
    passo = max(1, int(np.ceil(np.sqrt(len(ii) / MAX_CLICAVEIS))))
    manter = (ii % passo == 0) & (jj % passo == 0)
    ii, jj = ii[manter], jj[manter]
    fig.add_scatter(x=lons[jj], y=lats[ii], customdata=valores[ii, jj], mode="markers",
                    marker=dict(size=6, opacity=0, symbol="x-thin", line=dict(width=3, color="black")),
                    showlegend=False, name="",
                    # o ponto clicado vira um × pela própria seleção do Plotly, sem alterar a figura
                    selected=dict(marker=dict(opacity=1, size=14)),
                    unselected=dict(marker=dict(opacity=0)),
                    hovertemplate="lat %{y:.2f}<br>lon %{x:.2f}<br>%{customdata:.2f} " + unidade
                                  + "<extra>clique para escolher</extra>")
    # × desenhado na figura: só muda quando o ponto NÃO veio de um clique no mapa. Assim, clicar não altera
    # a figura e o Streamlit (cujo id do gráfico inclui o JSON da figura) não remonta o mapa.
    if not st.session_state.pop("veio_do_clique", False) or "marcador" not in st.session_state:
        st.session_state["marcador"] = (lat, lon)
    m_lat, m_lon = st.session_state["marcador"]
    fig.add_scatter(x=[m_lon], y=[m_lat], mode="markers", name="ponto", hoverinfo="skip", showlegend=False,
                    marker=dict(symbol="x-thin", size=14, line=dict(width=3, color="black")),
                    unselected=dict(marker=dict(opacity=0)))  # com um ponto clicado, o × antigo some
    # contornos: recortados à vista; costa em 1:10 mi com zoom (vista ≤ 30° de largura), senão 1:50 mi
    vista = (float(lons[0]), float(lons[-1]), float(lats[-1]), float(lats[0]))
    largura_vista = vista[1] - vista[0]
    camada_arq = {"Costa": "costa_10m" if largura_vista <= 30 else "costa_50m", "Países": "paises",
                  "Estados do Brasil": "estados_br"}
    for nome in camadas:
        cx, cy = d.recortar_linhas(contornos()[camada_arq[nome]], vista if zoom is not None else None,
                                   passo=2 if (nome == "Estados do Brasil" and largura_vista > 60) else 1)
        cx, cy = so_onde_ha_dado(cx, cy, valores, lats, lons)
        fig.add_scatter(x=cx, y=cy, mode="lines", line=ESTILO_CONTORNO[nome], name=nome,
                        hoverinfo="skip", showlegend=False, connectgaps=False)
    fig.update_layout(title=dict(text=f"{titulo} · {banda_nome} · {NOMES_PERIODO[periodo]} · {rot_hora}",
                                 font=dict(size=13), y=0.995, yanchor="top"),
                      height=ALTURA_PAINEL, margin=dict(MARGEM_PAINEL, b=MARGEM_PAINEL["b"] + 45),  # barra de cores embaixo
                      xaxis=dict(title="lon", range=[float(lons[0]), float(lons[-1])], fixedrange=True,
                                 constrain="domain"),
                      yaxis=dict(title="lat", range=[float(lats[-1]), float(lats[0])], fixedrange=True,
                                 scaleanchor="x", constrain="domain", constraintoward="bottom"))
    config = {"displaylogo": False,
              "modeBarButtonsToRemove": ["zoom2d", "pan2d", "zoomIn2d", "zoomOut2d", "autoScale2d",
                                         "resetScale2d", "lasso2d"]}

    # resumo do ponto (acima das duas colunas)
    r = consulta_ponto(RAIZ, lat, lon, periodo, hora_d)
    plat, plon = r["ponto"]
    sem_dado = r["diurno"].isna().all().all()
    rot_hd = "todos os horários" if hora_d == "todas" else f"{hora_d} UTC"
    partes = [f"<span>📍 <b>lat {plat:.2f}, lon {plon:.2f}</b> · {NOMES_PERIODO[periodo]} · média de {rot_hd}:</span>"]
    if sem_dado:
        partes.append("<span>sem dados neste ponto da grade</span>")
    else:
        md = r["media_desvio"].loc[fases_sel]
        for f in fases_sel:
            dif = "" if f == "todos" else f" <span class='dif'>({md.loc[f, 'media'] - md.loc['todos', 'media']:+.2f} K)</span>"
            partes.append(f"<span class='fase' title='desvio-padrão {md.loc[f, 'desvio']:.2f} K (sem ajuste de relevo)'>"
                          f"<b style='color:{CORES_FASE[f]}'>{d.NOMES_FASE[f]}</b> {md.loc[f, 'media']:.2f} °C{dif}</span>")
    st.markdown(f"<div class='medias'>{''.join(partes)}</div>", unsafe_allow_html=True)

    # duas colunas com a mesma altura: mapa | gráficos
    col_mapa, col_graf = st.columns([3, 2], gap="medium")  # mapa 60% | gráficos 40%
    with col_mapa:
        st.plotly_chart(fig, width="stretch", key="mapa", on_select=ao_selecionar_mapa,
                        selection_mode=["points", "box"], config=config)
    with col_graf:
        fig_g = (figura_vazia("Sem dados neste ponto da grade.<br>Clique em outro lugar do mapa.",
                              ALTURA_PAINEL, MARGEM_PAINEL) if sem_dado
                 else figura_graficos(r, fases_sel, rot_hd, ALTURA_PAINEL, MARGEM_PAINEL))
        st.plotly_chart(fig_g, width="stretch", key="graficos",
                        config={"displayModeBar": False})  # a barra cobria os títulos; dados em "Tabelas e download"

    extensao = ("domínio inteiro" if zoom is None else
                f"lon {lons[0]:.1f} a {lons[-1]:.1f}, lat {lats[-1]:.1f} a {lats[0]:.1f}")
    st.caption(f"**Clique** no mapa para escolher o ponto. **Zoom**: ➕/➖/🌎 acima, ou a ferramenta *Box Select* "
               f"(□ na barra do mapa) para arrastar um retângulo. Vista: {extensao}, "
               f"resolução {resol:.1f}° (nativa 0,1°); clique a cada ~{resol * passo:.1f}°. "
               f"Arquivo: `{Path(caminho).name}` (banda {banda}).")

    if not sem_dado:
        with st.expander("Tabelas e download"):
            tabelas = {"Ciclo diurno": r["diurno"], "Ciclo anual": r["anual"], "Quantis": r["quantis"]}
            for nome, tab in tabelas.items():
                t = tab[fases_sel].rename(columns=d.NOMES_FASE).round(2)
                st.markdown(f"**{nome}**")
                st.dataframe(t, width="stretch")
                st.download_button(f"Baixar {nome.lower()} (CSV)", t.to_csv().encode(),
                                   file_name=f"t2_{nome.lower().replace(' ', '_')}_{plat:.2f}_{plon:.2f}_{periodo}.csv",
                                   mime="text/csv", key=f"dl_{nome}")


with aba_mapa:
    painel_mapa(periodo, fases_sel)
