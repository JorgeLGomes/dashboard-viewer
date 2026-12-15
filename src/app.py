"""Dashboard Streamlit das climatologias de T2 por fase ENSO (SisMOM/Eta 10 km).

Rodar:  .venv/bin/streamlit run src/app.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dados as d  # noqa: E402

st.set_page_config(page_title="Climatologias T2 × ENSO", layout="wide")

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


@st.cache_data(show_spinner="Lendo mapa…", max_entries=32)
def mapa(caminho: str, banda: int, caixa: tuple | None = None):
    return d.ler_cog(caminho, banda, caixa=caixa)


@st.cache_data(show_spinner="Consultando ponto…", max_entries=256)
def consulta_ponto(raiz: str, lat: float, lon: float, periodo: str, hora_dist: str):
    cd, dist = cubo(raiz, "t2_ciclo_diurno"), cubo(raiz, "t2_distribuicao")
    return {
        "ponto": d.ponto_mais_proximo(cd, lat, lon),
        "diurno": d.serie_ciclo_diurno(cd, lat, lon, periodo),
        "anual": d.serie_ciclo_anual(cd, lat, lon),
        "quantis": d.serie_quantis(dist, lat, lon, periodo, hora_dist),
        "media_desvio": d.media_desvio(dist, lat, lon, periodo, hora_dist),
    }


def linhas_por_fase(df: pd.DataFrame, titulo: str, eixo_x: str, fases: list[str], eixo_y: str = "T2 (°C)",
                    rotulos_x=None) -> go.Figure:
    fig = go.Figure()
    for f in fases:
        fig.add_scatter(x=rotulos_x if rotulos_x is not None else df.index, y=df[f], name=d.NOMES_FASE[f],
                        mode="lines+markers", line=dict(color=CORES_FASE[f], width=2.5 if f == "todos" else 2))
    fig.update_layout(title=titulo, xaxis_title=eixo_x, yaxis_title=eixo_y, hovermode="x unified",
                      height=380, margin=dict(l=10, r=10, t=50, b=10), legend=dict(orientation="h", y=-0.2))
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
st.session_state.setdefault("lat", -15.8)
st.session_state.setdefault("lon", -47.9)
st.session_state.setdefault("zoom", None)  # None = domínio inteiro; senão (lon_min, lon_max, lat_min, lat_max)


def _limitar(v: float, lim: tuple[float, float]) -> float:
    return round(min(max(float(v), lim[0]), lim[1]), 2)


def _caixa_centrada(lon: float, lat: float, larg: float, alt: float):
    larg, alt = max(larg, ZOOM_MIN), max(alt, ZOOM_MIN)
    if larg >= DOMINIO[1] - DOMINIO[0] and alt >= DOMINIO[3] - DOMINIO[2]:
        return None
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

st.title("Climatologias da T2 por fase ENSO — SisMOM/Eta 10 km")
st.caption("ERA5 1940–2025 interpolada para a grade do Eta e ajustada ao relevo (6,5 K/km). "
           "Fases pelo ONI (CPC) desde 1950 e Niño 3.4 da ERA5 antes.")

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
with aba_mapa:
    # controles do mapa
    c1, c2, c3, c4 = st.columns(4)
    colecao = c1.selectbox("Produto do mapa", list(d.COLECOES), format_func=d.COLECOES.get, key="produto")
    if colecao == "t2_ciclo_diurno":
        hora_m = c2.selectbox("Hora do mapa", ["media"] + d.HORAS,
                              format_func=lambda h: "média diária" if h == "media" else f"{h} UTC")
        banda_nome, banda = "T2 média", 1
    else:
        hora_m = c2.selectbox("Hora do mapa", ["todas"] + d.HORAS,
                              format_func=lambda h: "todos os horários" if h == "todas" else f"{h} UTC")
        banda_nome = c3.selectbox("Variável", d.BANDAS_DIST, index=d.BANDAS_DIST.index("media"))
        banda = d.BANDAS_DIST.index(banda_nome) + 1
    fase_m = c4.selectbox("Fase do mapa", fases_sel, format_func=d.NOMES_FASE.get, key="fase_mapa")

    # ponto e zoom
    c1, c2, c3, c4, c5, c6, c7 = st.columns([2, 2, 2, 1, 1, 1, 3], vertical_alignment="bottom")
    lat = c1.number_input("Latitude", *LIM_LAT, step=0.1, format="%.2f", key="lat")
    lon = c2.number_input("Longitude", *LIM_LON, step=0.1, format="%.2f", key="lon")
    hora_d = c3.selectbox("Hora da distribuição", ["todas"] + d.HORAS,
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
    rot_hora = {"media": "média diária", "todas": "todos os horários"}.get(hora_m, f"{hora_m} UTC")
    resol = abs(float(lons[1] - lons[0])) if len(lons) > 1 else 0.1

    # altura acompanha a proporção da vista (largura útil do mapa ≈ 560 px), sem sobrar espaço
    proporcao = abs(float(lats[0] - lats[-1])) / max(abs(float(lons[-1] - lons[0])), 1e-6)
    altura_mapa = int(min(max(560 * proporcao + 70, 320), 650))
    fig = go.Figure(go.Heatmap(z=valores, x=lons, y=lats, colorscale=escala, zmin=float(zmin), zmax=float(zmax),
                               colorbar=dict(title=unidade), hoverinfo="skip"))
    # Heatmap não é selecionável no Streamlit: uma camada invisível de pontos (scatter SVG, sem WebGL;
    # só onde há dado, no máximo MAX_CLICAVEIS) recebe hover e clique. Com zoom, fica mais densa.
    ii, jj = np.nonzero(np.isfinite(valores))
    passo = max(1, int(np.ceil(np.sqrt(len(ii) / MAX_CLICAVEIS))))
    manter = (ii % passo == 0) & (jj % passo == 0)
    ii, jj = ii[manter], jj[manter]
    fig.add_scatter(x=lons[jj], y=lats[ii], customdata=valores[ii, jj], mode="markers",
                    marker=dict(size=6, opacity=0), showlegend=False, name="",
                    hovertemplate="lat %{y:.2f}<br>lon %{x:.2f}<br>%{customdata:.2f} " + unidade
                                  + "<extra>clique para escolher</extra>")
    fig.add_scatter(x=[lon], y=[lat], mode="markers", name="ponto", hoverinfo="skip", showlegend=False,
                    marker=dict(symbol="x-thin", size=14, line=dict(width=3, color="black")))
    fig.update_layout(title=dict(text=f"{titulo} · {banda_nome} · {NOMES_PERIODO[periodo]} · {rot_hora}",
                                 font=dict(size=14)),
                      height=altura_mapa, margin=dict(l=10, r=10, t=40, b=10),
                      xaxis=dict(title="lon", range=[float(lons[0]), float(lons[-1])], fixedrange=True,
                                 constrain="domain"),
                      yaxis=dict(title="lat", range=[float(lats[-1]), float(lats[0])], fixedrange=True,
                                 scaleanchor="x", constrain="domain"))
    config = {"displaylogo": False,
              "modeBarButtonsToRemove": ["zoom2d", "pan2d", "zoomIn2d", "zoomOut2d", "autoScale2d",
                                         "resetScale2d", "lasso2d"]}

    col_mapa, col_info = st.columns([3, 2])
    with col_mapa:
        st.plotly_chart(fig, width="stretch", key="mapa", on_select=ao_selecionar_mapa,
                        selection_mode=["points", "box"], config=config)
        extensao = ("domínio inteiro" if zoom is None else
                    f"lon {lons[0]:.1f} a {lons[-1]:.1f}, lat {lats[-1]:.1f} a {lats[0]:.1f}")
        st.caption(f"**Clique** para escolher o ponto. **Zoom**: ➕/➖/🌎 acima, ou a ferramenta *Box Select* "
                   f"(□ na barra do mapa) para arrastar um retângulo. Vista: {extensao}, "
                   f"resolução {resol:.1f}° (nativa 0,1°); clique a cada ~{resol * passo:.1f}°.  \n"
                   f"Arquivo: `{Path(caminho).name}` (banda {banda}).")

    # informações do ponto
    r = consulta_ponto(RAIZ, lat, lon, periodo, hora_d)
    plat, plon = r["ponto"]
    sem_dado = r["diurno"].isna().all().all()
    with col_info:
        st.markdown(f"**📍 Ponto** lat {plat:.2f}, lon {plon:.2f} (grade mais próxima) · {NOMES_PERIODO[periodo]}")
        if sem_dado:
            st.warning("Sem dados neste ponto da grade. Clique em outro lugar do mapa.")
        else:
            md = r["media_desvio"].loc[fases_sel]
            rot_hd = "todos os horários" if hora_d == "todas" else f"{hora_d} UTC"
            cols = st.columns(2)
            for k, f in enumerate(fases_sel):
                delta = ("referência" if f == "todos" else
                         f"{md.loc[f, 'media'] - md.loc['todos', 'media']:+.2f} K vs todos")
                cols[k % 2].metric(d.NOMES_FASE[f], f"{md.loc[f, 'media']:.2f} °C", delta, delta_color="off",
                                   delta_arrow="off" if f == "todos" else "auto", border=True,
                                   help=f"Média ({rot_hd}). Desvio-padrão: {md.loc[f, 'desvio']:.2f} K "
                                        "(sem ajuste de relevo)")
            fd = linhas_por_fase(r["diurno"], "Ciclo diurno médio", "hora UTC", fases_sel)
            fd.update_layout(height=330)
            st.plotly_chart(fd, width="stretch")

    if not sem_dado:
        g1, g2, g3 = st.columns(3)
        g1.plotly_chart(linhas_por_fase(r["anual"], "Ciclo anual (média diária)", "mês", fases_sel,
                                        rotulos_x=[NOMES_PERIODO[m] for m in r["anual"].index]), width="stretch")
        fq = go.Figure()
        for f in fases_sel:
            fq.add_scatter(x=r["quantis"][f], y=r["quantis"].index, name=d.NOMES_FASE[f], mode="lines+markers",
                           line=dict(color=CORES_FASE[f]))
        fq.update_layout(title=f"Distribuição acumulada · {rot_hd}", xaxis_title="T2 (°C)",
                         yaxis_title="quantil (%)", height=380, hovermode="y unified",
                         margin=dict(l=10, r=10, t=50, b=10), legend=dict(orientation="h", y=-0.2))
        g2.plotly_chart(fq, width="stretch")

        fases_anom = [f for f in fases_sel if f != "todos"]
        if fases_anom:
            anom = r["quantis"][fases_anom].sub(r["quantis"]["todos"], axis=0)
            fa = go.Figure()
            for f in fases_anom:
                fa.add_bar(x=[f"p{q:g}" for q in anom.index], y=anom[f], name=d.NOMES_FASE[f],
                           marker_color=CORES_FASE[f])
            fa.update_layout(title="Quantis: diferença vs “Todos os anos”", yaxis_title="K",
                             barmode="group", height=380, margin=dict(l=10, r=10, t=50, b=10),
                             legend=dict(orientation="h", y=-0.2))
            g3.plotly_chart(fa, width="stretch")

        with st.expander("Tabelas e download"):
            tabelas = {"Ciclo diurno": r["diurno"], "Ciclo anual": r["anual"], "Quantis": r["quantis"]}
            for nome, tab in tabelas.items():
                t = tab[fases_sel].rename(columns=d.NOMES_FASE).round(2)
                st.markdown(f"**{nome}**")
                st.dataframe(t, width="stretch")
                st.download_button(f"Baixar {nome.lower()} (CSV)", t.to_csv().encode(),
                                   file_name=f"t2_{nome.lower().replace(' ', '_')}_{plat:.2f}_{plon:.2f}_{periodo}.csv",
                                   mime="text/csv", key=f"dl_{nome}")
