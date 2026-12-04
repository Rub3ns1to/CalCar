# CalCar · Tasador de coches entre particulares (España)

Aplicación web orientada a portfolio (**ASIR + Máster en IA y Big Data**) para estimar el **precio justo de venta entre particulares** en el mercado español (Wallapop, Coches.net), evitando los precios a la baja de los tasadores de compraventa profesional.

---

## Estado del proyecto (Roadmap incremental)

- [x] **Fase 1 · Base del proyecto**: estructura de carpetas, configuración limpia 100 % local, servicio oficial de etiqueta DGT, API inicial con FastAPI y tests unitarios.
- [x] **Fase 2 · Dataset y Machine Learning**: generador sintético realista de España, cargador compatible con CSV de Kaggle y entrenamiento LightGBM (`car_price_pipeline.joblib` + métricas MAE/RMSE/R²).
- [x] **Fase 3 · Motor de tasación local**: rangos P2P, comparativa compraventa, explicabilidad (TreeSHAP), curva a 3 años, checklist guiado de estado y redactor local de anuncios para Wallapop/Coches.net.
- [x] **Fase 4 · Frontend deportivo/agresivo**: interfaz responsive (HTML + Tailwind CSS + Chart.js), carga de coche de ejemplo y dashboard interactivo.
- [x] **Fase 5 · Contenerización ASIR**: `Dockerfile` endurecido y `docker-compose.yml` para despliegue en un comando.
- [ ] **Fase 6 · Pruebas end-to-end y pulido final**.

---

## Arquitectura 100 % local (sin APIs externas)

**CalCar** funciona de extremo a extremo sin depender de claves ni APIs externas de pago:

- **Machine Learning tabular propio (LightGBM + TreeSHAP):** inferencia local determinista, rápida y a coste 0 € para estimar el precio justo entre particulares, los rangos de negociación, la comparativa frente a compraventa y la depreciación a 3 años.
- **Checklist guiado de estado estético y mantenimiento:** evalúa chapa/pintura, desgaste interior, neumáticos e ITV/mantenimiento al día sin requerir APIs de visión ni subida de fotos.
- **Redactor local inteligente de anuncios:** genera anuncios listos para copiar y pegar en Wallapop o Coches.net destacando automáticamente los puntos fuertes reales del vehículo.

---

## Arranque en local

### 1. Crear entorno virtual e instalar dependencias

**Windows (PowerShell):**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**Linux / macOS:**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Ejecutar la aplicación web (puerto 8002)

```bash
uvicorn app.main:app --reload --port 8002
```

Abre en tu navegador: **http://127.0.0.1:8002**

Endpoints disponibles (API v1):
- `GET /` — Interfaz web CalCar (`index.html`)
- `GET /docs` — Documentación interactiva Swagger UI
- `GET /api/v1/health` — Estado del servicio y disponibilidad del modelo ML
- `GET /api/v1/dgt-label?year=2019&fuel=Gasolina` — Cálculo automático de distintivo ambiental DGT
- `GET /api/v1/catalog` — Marcas, modelos, provincias y coches de ejemplo
- `GET /api/v1/model-info` — Métricas e importancia de variables del modelo LightGBM
- `POST /api/v1/valuate` — Tasación P2P, comparativa compraventa (15–25 %), factores TreeSHAP y depreciación a 3 años
- `POST /api/v1/generate-ad` — Redactor local de anuncios listos para Wallapop o Coches.net

### 3. Ejecutar los tests

```bash
pytest -v
```

---

## Arranque en 1 comando con Docker Compose (puerto 8002)

Levanta la pila completa (**Nginx** como reverse proxy con caché/Gzip y cabeceras de seguridad → **FastAPI + LightGBM** en red interna):

```bash
docker compose up --build
```

Abre en tu navegador: **http://127.0.0.1:8002**

- **Arquitectura de contenedores:**
  - `calcar-proxy` (`nginx:1.27-alpine`): único servicio expuesto al host en el puerto `8002`, sirve `/static/` con caché y reenvía la API a `api:8002`.
  - `calcar-api` (`Dockerfile` multi-stage, usuario no-root `UID 1000`, `HEALTHCHECK`): ejecuta FastAPI y monta `./models` y `./data`. Si no encuentra `.joblib` en disco (por ejemplo al desplegar en Render), entrena un modelo inicial automáticamente al arrancar.
- **Reentrenar el modelo desde Docker (perfil `train`):**
  ```bash
  docker compose --profile train run --rm trainer
  ```
- **Despliegue en Render (Web Service Docker):** el `Dockerfile` respeta automáticamente la variable `${PORT}` asignada por Render y auto-entrena el modelo si el repositorio no incluye `.joblib`.

---

## Dataset y entrenamiento del modelo (Fase 2)

El módulo `ml/` entrena un modelo **LightGBM** (`models/car_price_pipeline.joblib`) y guarda sus métricas de evaluación en `models/metrics.json`:

1. **Con un CSV real de Kaggle (recomendado):**
   - Coloca cualquier archivo `.csv` de coches de segunda mano en España dentro de `data/raw/`.
   - Inspecciona cómo se mapean sus columnas automáticamente:
     ```bash
     python -m ml.data_loader --inspect data/raw/tu_dataset.csv
     ```
   - Entrena el modelo (detecta automáticamente el CSV de `data/raw/`):
     ```bash
     python -m ml.train
     ```

2. **Sin CSV descargado (fallback sintético realista):**
   - Si `data/raw/` está vacío (o ejecutando `python -m ml.train --force-synthetic`), se genera automáticamente un dataset calibrado de 20.000 vehículos del mercado español en `data/processed/synthetic_spain_cars.csv`.

### Pipeline y métricas con dataset real de España

Entrenado sobre **`coches-de-segunda-mano-sample.csv`** (`50.000` anuncios de España → **`47.921` registros limpios** tras filtrar anomalías y eliminar `319` duplicados):

- **Mitigación de *temporal drift*:** se entrena con `car_age` relativa a la fecha de publicación del anuncio (`snapshot_year = 2021`) en lugar de `year` absoluto, permitiendo tasar vehículos matriculados hasta `2026`.
- **Calibración a particulares (P2P):** ajuste empírico de anuncios profesionales frente a particulares (`ratio = 0.9124`) y actualización de mercado `2021 → 2026` (`×1.10`).
- **Resultados en test intacto (`9.585` vehículos):**
  - **R²:** `0.9352`
  - **MAE:** `1.811,45 €` | **Mediana AE:** `1.028,16 €`
  - **RMSE:** `3.517,40 €` | **MAPE:** `15.02 %`
