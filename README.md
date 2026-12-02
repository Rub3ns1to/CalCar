# AutoJusto · Tasador de coches entre particulares (España)

Aplicación web orientada a portfolio (**ASIR + Máster en IA y Big Data**) para estimar el **precio justo de venta entre particulares** en el mercado español (Wallapop, Coches.net), evitando los precios a la baja de los tasadores de compraventa profesional.

---

## Estado del proyecto (Roadmap incremental)

- [x] **Fase 1 · Base del proyecto**: estructura de carpetas, configuración segura BYOK, servicio oficial de etiqueta DGT, API inicial con FastAPI y tests unitarios.
- [ ] **Fase 2 · Dataset y Machine Learning**: generador sintético realista de España, cargador compatible con CSV de Kaggle y entrenamiento LightGBM (`car_price_pipeline.joblib` + métricas MAE/RMSE/R²).
- [ ] **Fase 3 · Motor de tasación e IA opcional**: rangos P2P, comparativa compraventa, explicabilidad (TreeSHAP), curva a 3 años, análisis estético de hasta 20 fotos y redacción de anuncios (OpenRouter + modo local sin API).
- [ ] **Fase 4 · Frontend automotriz/fintech**: formulario responsive (HTML + Tailwind CSS + Chart.js), selector de modelo OpenRouter, carga de ejemplo y dashboard interactivo.
- [ ] **Fase 5 · Contenerización ASIR**: `Dockerfile` endurecido y `docker-compose.yml` para despliegue en un comando.
- [ ] **Fase 6 · Pruebas end-to-end y pulido final**.

---

## Arquitectura de seguridad BYOK (Bring Your Own Key)

Para poder publicar la web en internet sin exponer ni consumir saldo de una clave del propietario:

- Por defecto, `ALLOW_SERVER_API_KEY=false` y el servidor **no utiliza ninguna clave propia** aunque exista una variable `OPENROUTER_API_KEY` en el entorno.
- El usuario final puede introducir opcionalmente su propia API key de **OpenRouter** desde el navegador (`sessionStorage`, enviada por cabecera HTTP) y elegir modelo (`google/gemini-2.5-flash` por defecto).
- **Sin API key**, la tasación con Machine Learning tabular, la etiqueta DGT, los gráficos y el redactor local de anuncios seguirán funcionando al 100 %.

---

## Arranque en local (Fase 1)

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

### 2. Ejecutar el servidor FastAPI

```bash
uvicorn app.main:app --reload
```

Endpoints disponibles en esta fase:
- `GET /` — Información básica del servicio
- `GET /docs` — Documentación interactiva Swagger UI
- `GET /api/v1/health` — Estado del servicio, modelo ML y política BYOK
- `GET /api/v1/dgt-label?year=2019&fuel=Gasolina` — Cálculo automático de distintivo ambiental DGT

### 3. Ejecutar los tests

```bash
pytest -v
```
