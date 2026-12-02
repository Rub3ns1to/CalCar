# CalCar · Tasador de coches entre particulares (España)

Aplicación web orientada a portfolio (**ASIR + Máster en IA y Big Data**) para estimar el **precio justo de venta entre particulares** en el mercado español (Wallapop, Coches.net), evitando los precios a la baja de los tasadores de compraventa profesional.

---

## Estado del proyecto (Roadmap incremental)

- [x] **Fase 1 · Base del proyecto**: estructura de carpetas, configuración limpia 100 % local, servicio oficial de etiqueta DGT, API inicial con FastAPI y tests unitarios.
- [ ] **Fase 2 · Dataset y Machine Learning**: generador sintético realista de España, cargador compatible con CSV de Kaggle y entrenamiento LightGBM (`car_price_pipeline.joblib` + métricas MAE/RMSE/R²).
- [ ] **Fase 3 · Motor de tasación local**: rangos P2P, comparativa compraventa, explicabilidad (TreeSHAP), curva a 3 años, checklist guiado de estado y redactor local de anuncios para Wallapop/Coches.net.
- [ ] **Fase 4 · Frontend deportivo/agresivo**: interfaz responsive (HTML + Tailwind CSS + Chart.js), carga de coche de ejemplo y dashboard interactivo.
- [ ] **Fase 5 · Contenerización ASIR**: `Dockerfile` endurecido y `docker-compose.yml` para despliegue en un comando.
- [ ] **Fase 6 · Pruebas end-to-end y pulido final**.

---

## Arquitectura 100 % local (sin APIs externas)

**CalCar** funciona de extremo a extremo sin depender de claves ni APIs externas de pago:

- **Machine Learning tabular propio (LightGBM + TreeSHAP):** inferencia local determinista, rápida y a coste 0 € para estimar el precio justo entre particulares, los rangos de negociación, la comparativa frente a compraventa y la depreciación a 3 años.
- **Checklist guiado de estado estético y mantenimiento:** evalúa chapa/pintura, desgaste interior, neumáticos e ITV/mantenimiento al día sin requerir APIs de visión ni subida de fotos.
- **Redactor local inteligente de anuncios:** genera anuncios listos para copiar y pegar en Wallapop o Coches.net destacando automáticamente los puntos fuertes reales del vehículo.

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
- `GET /api/v1/health` — Estado del servicio y disponibilidad del modelo ML
- `GET /api/v1/dgt-label?year=2019&fuel=Gasolina` — Cálculo automático de distintivo ambiental DGT

### 3. Ejecutar los tests

```bash
pytest -v
```
