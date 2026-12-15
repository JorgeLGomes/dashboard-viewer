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
- Aba "Mapa e ponto": mapa à esquerda, dados do ponto à direita, gráficos abaixo. Heatmap não é selecionável no Streamlit, então uma camada `scatter` SVG invisível (até `MAX_CLICAVEIS` pontos; sem `scattergl` porque há navegadores sem WebGL) recebe hover/clique. O callback `ao_selecionar_mapa` trata clique (grava `lat`/`lon` em `st.session_state`, chaves dos `number_input`) e retângulo do *Box Select* (grava `zoom`).
- Zoom: `st.session_state["zoom"]` = caixa (lon/lat) ou `None`; `dados.ler_cog(caixa=...)` relê só a janela do COG, até a resolução nativa (0,1°). Os eixos são `fixedrange` e os botões de zoom/pan do Plotly foram removidos, para não haver um zoom só no navegador sobre a imagem reduzida.
- `.streamlit/config.toml`: servidor só em `localhost`, sem estatísticas de uso.

## Notas sobre os dados

- Dimensões: fase (`todos`, `neutro`, `el_nino`, `la_nina`) × período (`01`–`12`, `djf`, `mam`, `jja`, `son`) × hora UTC (00–21 de 3 em 3 h; `todas` na distribuição) × grade 1061×1806 (0,1°, EPSG:4326).
- `t2_distribuicao.zarr` é int16 com `scale_factor` 0,01 (o xarray decodifica); COGs têm 25 bandas: 23 quantis, `media`, `desvio`.
- Desvio-padrão não tem ajuste de relevo; `n_meses` varia muito por fase (El Niño abr/mai ≈ 14).
- O xarray atual exige zarr 3 (lê o formato v2 dos cubos).
