# dashboard-viewer

Dashboard Streamlit para explorar as climatologias da temperatura a 2 m (T2) por fase ENSO
do SisMOM/Eta 10 km (ERA5 1940–2025 na grade do Eta). Lê os dados de `DATA_DIR` sem
alterá-los.

- **Catálogo**: tabela filtrável dos itens STAC e número de meses por fase × período.
- **Mapa**: T2 média, quantis ou desvio por fase/período/hora, com anomalia em relação a todos os anos.
- **Ponto**: ciclo diurno, ciclo anual e distribuição (quantis) por fase, com download em CSV.

```bash
cp .env.example .env
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/streamlit run src/app.py
```
