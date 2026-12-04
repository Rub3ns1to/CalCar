"""Script de arranque en contenedor para CalCar (inmune a CRLF y auto-entrenamiento)."""

import os
from pathlib import Path
import sys

# Garantiza que el root `/app` esté en sys.path al ejecutarse como `python scripts/docker_entrypoint.py`.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ml.train import train_and_save


def ensure_model_exists(model_path: Path, metrics_path: Path) -> bool:
    """Reutiliza el modelo existente o entrena automáticamente si no está en disco."""
    if model_path.exists():
        print(f"[CalCar] Modelo listo encontrado en {model_path}. Reutilizando artefacto.", flush=True)
        return False

    print(
        f"[CalCar] No se encontró modelo en {model_path}. Entrenando modelo inicial...",
        flush=True,
    )
    train_and_save(output_model=model_path, output_metrics=metrics_path)
    print("[CalCar] Modelo inicial entrenado correctamente.", flush=True)
    return True


def main() -> None:
    port = os.environ.get("PORT", "8002")
    model_path = Path(os.environ.get("MODEL_PATH", "models/car_price_pipeline.joblib"))
    metrics_path = Path(os.environ.get("METRICS_PATH", "models/metrics.json"))

    ensure_model_exists(model_path=model_path, metrics_path=metrics_path)

    os.execvp(
        "uvicorn",
        [
            "uvicorn",
            "app.main:app",
            "--host",
            "0.0.0.0",
            "--port",
            port,
            "--proxy-headers",
            "--forwarded-allow-ips",
            "*",
        ],
    )


if __name__ == "__main__":
    main()
