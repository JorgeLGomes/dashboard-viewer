# dashboard-viewer

Visualizador (Streamlit) das climatologias de T2 por fase ENSO geradas pelo projeto
principal SisMOM/Eta 10 km: catálogo STAC + cubos Zarr + COGs em `DATA_DIR`
(`catalog.json`, `t2_ciclo_diurno/`, `t2_distribuicao/`).

## Regras

- **Somente LEITURA dos dados**: nunca escrever, mover, renomear ou apagar nada na pasta de dados (`DATA_DIR`). Saídas, caches e arquivos temporários ficam dentro deste repositório (ex.: `data/`, ignorado pelo git) ou em memória.
- **Caminho dos dados**: vem da variável `DATA_DIR` do arquivo `.env` (modelo em `.env.example`). Nunca fixar o caminho no código.
- **Ambiente Python próprio**: dependências em `requirements.txt`, ambiente virtual em `.venv/`. Não importar módulos nem depender de ambiente, código ou configuração do projeto principal.

## Como rodar

```bash
cp .env.example .env                 # ajuste DATA_DIR se preciso
python3 -m venv .venv                # use um Python com ensurepip (ex.: anaconda3/bin/python3)
.venv/bin/pip install -r requirements.txt
.venv/bin/streamlit run src/app.py   # http://localhost:8501
```

Teste sem navegador: `streamlit.testing.v1.AppTest.from_file("src/app.py").run()`.

## Estrutura

- `src/dados.py`: leitura de `DATA_DIR` (catálogo STAC → DataFrame; Zarr via `xr.open_zarr`; COGs via rasterio usando overviews). Sem Streamlit.
- `src/app.py`: interface; cache só em memória (`st.cache_data`/`st.cache_resource`), limpo pelo botão Recarregar.
- Aba "Mapa e ponto" (função `painel_mapa`, um `st.fragment`): médias do ponto numa linha compacta; abaixo, duas colunas com a mesma altura (`ALTURA_PAINEL`): mapa | figura 2×2 com os gráficos do ponto. As caixas de zoom seguem `PROPORCAO_PAINEL` para o mapa preencher a coluna. Heatmap não é selecionável no Streamlit, então uma camada `scatter` SVG invisível (até `MAX_CLICAVEIS` pontos; sem `scattergl` porque há navegadores sem WebGL) recebe hover/clique. O callback `ao_selecionar_mapa` trata clique (grava `lat`/`lon` em `st.session_state`, chaves dos `number_input`) e retângulo do *Box Select* (grava `zoom`).
- Zoom: `st.session_state["zoom"]` = caixa (lon/lat) ou `None`; `dados.ler_cog(caixa=...)` relê só a janela do COG, até a resolução nativa (0,1°). Os eixos são `fixedrange` e os botões de zoom/pan do Plotly foram removidos, para não haver um zoom só no navegador sobre a imagem reduzida.
- Sem remontar o mapa ao clicar: o id do `plotly_chart` inclui o JSON da figura, então qualquer mudança recria o mapa do zero (~1,5 s). Por isso o clique não altera a figura: o ponto clicado aparece pela seleção do Plotly (`selected` da camada clicável), e o marcador fixo (`st.session_state["marcador"]`) só se move quando o ponto vem de outra origem (campos, zoom etc.; flag `veio_do_clique`). O CSS desliga o esmaecimento só do contêiner `[data-stale]` (aplicá-lo aos descendentes tornava visíveis os pontos invisíveis), os caches não mostram spinner e o painel roda como fragment.
- Contornos: `src/contornos.npz` (Natural Earth, domínio público: costa 1:50 mi e 1:10 mi, fronteiras de países 1:50 mi, divisas dos estados do Brasil 1:10 mi), gerado por `tools/preparar_contornos.py` a partir de `/usr/share/magics` (precisa de `requirements-dev.txt`). No mapa, as linhas são recortadas à vista e cortadas onde não há dado (`so_onde_ha_dado`); costa em 1:10 mi só com vista ≤ 30°. Ficam depois do × na figura, para manter os índices 0/1/2 (heatmap, camada clicável, ×) usados pelo callback.
- Marcador do ponto: o mesmo 📍 da linha de médias, com a ponta sobre o ponto. O Plotly não tem esse símbolo; o CSS troca o desenho (`d: path(...)`) dos `path.point` dentro de `.st-key-mapa` por um retângulo preenchido com o padrão SVG `#pin-emoji` (o emoji como texto), sem mudar a figura. Sem suporte à propriedade `d`, aparece o × (`x-thin`) do Plotly.
- A barra lateral pode ser recolhida pelo botão do próprio Streamlit, que o CSS deixa sempre visível.
- `.streamlit/config.toml`: servidor só em `localhost`, sem estatísticas de uso.

## Notas sobre os dados

- Dimensões: fase (`todos`, `neutro`, `el_nino`, `la_nina`) × período (`01`–`12`, `djf`, `mam`, `jja`, `son`) × hora UTC × grade 1061×1806 (0,1°, EPSG:4326).
- Horas (desde dez/2026, dados horários): ciclo diurno com 00–23 UTC no Zarr e nos COGs; distribuição com 00–23 + `todas` no Zarr, mas COGs só de 3 em 3 h (summaries `hora` × `hora_zarr` da coleção). O app não fixa as horas: lê `summaries` da coleção (`dados.horas_cog`, para os mapas) e a coordenada `hora` do Zarr (`dados.horas_zarr`, para a distribuição no ponto).
- `t2_distribuicao.zarr` é int16 com `scale_factor` 0,01 (o xarray decodifica); COGs têm 25 bandas: 23 quantis, `media`, `desvio`.
- Desvio-padrão não tem ajuste de relevo; `n_meses` varia muito por fase (El Niño abr/mai ≈ 14).
- O xarray atual exige zarr 3 (lê o formato v2 dos cubos).
