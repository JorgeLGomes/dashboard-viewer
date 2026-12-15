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
def mapa(caminho: str, banda: int):
    return d.ler_cog(caminho, banda)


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

# ponto escolhido: compartilhado entre o clique no mapa e os campos da aba Ponto
LIM_LAT, LIM_LON = (-66.5, 39.5), (-135.3, 45.1)
PASSO_CLIQUE = 3  # pixels do mapa (~0,3° cada) entre pontos clicáveis: ~0,9°; menor = mais lento sem WebGL
st.session_state.setdefault("lat", -15.8)
st.session_state.setdefault("lon", -47.9)


def ao_clicar_mapa():
    """Callback do mapa: roda antes do próximo rerun, então pode alterar lat/lon dos number_input."""
    pontos = st.session_state["mapa"].selection.points
    if not pontos:
        return
    p = next((p for p in pontos if p.get("curve_number", p.get("curveNumber")) == 1), pontos[0])  # 1 = camada clicável
    if p.get("x") is None or p.get("y") is None:
        return
    st.session_state["lat"] = round(min(max(float(p["y"]), LIM_LAT[0]), LIM_LAT[1]), 2)
    st.session_state["lon"] = round(min(max(float(p["x"]), LIM_LON[0]), LIM_LON[1]), 2)
    st.session_state["clicou_mapa"] = True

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

aba_cat, aba_mapa, aba_ponto = st.tabs(["📋 Catálogo", "🗺️ Mapa", "📍 Ponto"])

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

# ---------------------------------------------------------------- mapa
with aba_mapa:
    c1, c2, c3, c4 = st.columns(4)
    colecao = c1.selectbox("Produto", list(d.COLECOES), format_func=d.COLECOES.get, key="produto")
    if colecao == "t2_ciclo_diurno":
        horas = ["media"] + d.HORAS
        hora_m = c2.selectbox("Hora UTC", horas, format_func=lambda h: "média diária" if h == "media" else f"{h} UTC")
        banda_nome, banda = "T2 média", 1
    else:
        horas = ["todas"] + d.HORAS
        hora_m = c2.selectbox("Hora UTC", horas, format_func=lambda h: "todos os horários" if h == "todas" else f"{h} UTC")
        banda_nome = c3.selectbox("Variável", d.BANDAS_DIST, index=d.BANDAS_DIST.index("media"))
        banda = d.BANDAS_DIST.index(banda_nome) + 1
    fase_m = c4.selectbox("Fase", fases_sel, format_func=d.NOMES_FASE.get, key="fase_mapa")
    anomalia = st.toggle("Anomalia em relação a “Todos os anos”", value=False, disabled=fase_m == "todos", key="anomalia")

    caminho = d.caminho_cog(cat, colecao, fase_m, periodo, hora_m)
    valores, lats, lons = mapa(caminho, banda)
    unidade = "K" if banda_nome == "desvio" else "°C"
    if anomalia and fase_m != "todos":
        base, _, _ = mapa(d.caminho_cog(cat, colecao, "todos", periodo, hora_m), banda)
        valores = valores - base
        lim = float(np.nanpercentile(np.abs(valores), 99)) or 1.0
        escala, zmin, zmax, unidade = "RdBu_r", -lim, lim, "K"
        titulo = f"Anomalia {d.NOMES_FASE[fase_m]} − Todos"
    else:
        escala, zmin, zmax = "Turbo", float(np.nanpercentile(valores, 1)), float(np.nanpercentile(valores, 99))
        titulo = d.NOMES_FASE[fase_m]
    rot_hora = {"media": "média diária", "todas": "todos os horários"}.get(hora_m, f"{hora_m} UTC")

    fig = go.Figure(go.Heatmap(z=valores, x=lons, y=lats, colorscale=escala, zmin=zmin, zmax=zmax,
                               colorbar=dict(title=unidade), hoverinfo="skip"))
    # Heatmap não é selecionável no Streamlit: uma camada invisível de pontos (scatter SVG, sem WebGL;
    # grade de PASSO_CLIQUE pixels do mapa, só onde há dado) recebe o hover e o clique (callback ao_clicar_mapa).
    sub_v, sub_la, sub_lo = valores[::PASSO_CLIQUE, ::PASSO_CLIQUE], lats[::PASSO_CLIQUE], lons[::PASSO_CLIQUE]
    ii, jj = np.nonzero(np.isfinite(sub_v))
    fig.add_scatter(x=sub_lo[jj], y=sub_la[ii], customdata=sub_v[ii, jj], mode="markers",
                    marker=dict(size=6, opacity=0), showlegend=False, name="",
                    hovertemplate="lat %{y:.2f}<br>lon %{x:.2f}<br>%{customdata:.2f} " + unidade
                                  + "<extra>clique para escolher</extra>")
    lat_p, lon_p = st.session_state["lat"], st.session_state["lon"]
    fig.add_scatter(x=[lon_p], y=[lat_p], mode="markers", marker=dict(symbol="x", size=10, color="black"),
                    name="ponto", hoverinfo="skip", showlegend=False)
    fig.update_layout(title=f"{titulo} · {banda_nome} · {NOMES_PERIODO[periodo]} · {rot_hora}",
                      height=620, margin=dict(l=10, r=10, t=50, b=10),
                      yaxis=dict(scaleanchor="x", title="lat"), xaxis=dict(title="lon"))
    st.plotly_chart(fig, width="stretch", key="mapa", on_select=ao_clicar_mapa, selection_mode="points")
    if st.session_state.pop("clicou_mapa", False):
        st.success(f"Ponto escolhido no mapa: lat {lat_p:.2f}, lon {lon_p:.2f}. Veja os gráficos na aba 📍 Ponto.")
    st.caption(f"Clique no mapa para escolher o ponto (×) da aba Ponto. "
               f"Arquivo: `{caminho}` (banda {banda}, lido pela overview do COG).")

# ---------------------------------------------------------------- ponto
with aba_ponto:
    c1, c2, c3 = st.columns(3)
    lat = c1.number_input("Latitude", *LIM_LAT, step=0.1, format="%.2f", key="lat")
    lon = c2.number_input("Longitude", *LIM_LON, step=0.1, format="%.2f", key="lon")
    hora_d = c3.selectbox("Hora (distribuição)", ["todas"] + d.HORAS,
                          format_func=lambda h: "todos os horários" if h == "todas" else f"{h} UTC")

    r = consulta_ponto(RAIZ, lat, lon, periodo, hora_d)
    plat, plon = r["ponto"]
    if r["diurno"].isna().all().all():
        st.warning(f"Sem dados no ponto da grade mais próximo ({plat:.2f}, {plon:.2f}).")
        st.stop()
    st.caption(f"Ponto da grade mais próximo: lat {plat:.2f}, lon {plon:.2f}")

    md = r["media_desvio"].loc[fases_sel]
    cols = st.columns(len(fases_sel))
    for col, f in zip(cols, fases_sel):
        delta = None if f == "todos" else f"{md.loc[f, 'media'] - md.loc['todos', 'media']:+.2f} K vs todos"
        col.metric(f"{d.NOMES_FASE[f]} · {NOMES_PERIODO[periodo]}", f"{md.loc[f, 'media']:.2f} °C", delta,
                   delta_color="off", help=f"Desvio-padrão: {md.loc[f, 'desvio']:.2f} K (sem ajuste de relevo)")

    g1, g2 = st.columns(2)
    g1.plotly_chart(linhas_por_fase(r["diurno"], f"Ciclo diurno médio · {NOMES_PERIODO[periodo]}",
                                    "hora UTC", fases_sel), width="stretch")
    g2.plotly_chart(linhas_por_fase(r["anual"], "Ciclo anual (média diária)", "mês", fases_sel,
                                    rotulos_x=[NOMES_PERIODO[m] for m in r["anual"].index]), width="stretch")

    rot_hd = "todos os horários" if hora_d == "todas" else f"{hora_d} UTC"
    g3, g4 = st.columns(2)
    fq = go.Figure()
    for f in fases_sel:
        fq.add_scatter(x=r["quantis"][f], y=r["quantis"].index, name=d.NOMES_FASE[f], mode="lines+markers",
                       line=dict(color=CORES_FASE[f]))
    fq.update_layout(title=f"Distribuição acumulada · {NOMES_PERIODO[periodo]} · {rot_hd}",
                     xaxis_title="T2 (°C)", yaxis_title="quantil (%)", height=380, hovermode="y unified",
                     margin=dict(l=10, r=10, t=50, b=10), legend=dict(orientation="h", y=-0.2))
    g3.plotly_chart(fq, width="stretch")

    fases_anom = [f for f in fases_sel if f != "todos"]
    if fases_anom:
        anom = r["quantis"][fases_anom].sub(r["quantis"]["todos"], axis=0)
        fa = go.Figure()
        for f in fases_anom:
            fa.add_bar(x=[f"p{q:g}" for q in anom.index], y=anom[f], name=d.NOMES_FASE[f], marker_color=CORES_FASE[f])
        fa.update_layout(title="Diferença dos quantis em relação a “Todos os anos”", yaxis_title="K",
                         barmode="group", height=380, margin=dict(l=10, r=10, t=50, b=10),
                         legend=dict(orientation="h", y=-0.2))
        g4.plotly_chart(fa, width="stretch")

    with st.expander("Tabelas e download"):
        tabelas = {"Ciclo diurno": r["diurno"], "Ciclo anual": r["anual"], "Quantis": r["quantis"]}
        for nome, tab in tabelas.items():
            t = tab[fases_sel].rename(columns=d.NOMES_FASE).round(2)
            st.markdown(f"**{nome}**")
            st.dataframe(t, width="stretch")
            st.download_button(f"Baixar {nome.lower()} (CSV)", t.to_csv().encode(),
                               file_name=f"t2_{nome.lower().replace(' ', '_')}_{plat:.2f}_{plon:.2f}_{periodo}.csv",
                               mime="text/csv", key=f"dl_{nome}")
