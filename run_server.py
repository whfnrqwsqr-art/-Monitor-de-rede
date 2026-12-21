"""Ponto de entrada do MonitorRede.exe (Windows).

Lê C:\\ProgramData\\MonitorRede\\config.ini (linhas CHAVE=valor), grava o banco e o log
nessa mesma pasta e sobe o servidor web.
"""
import logging
import os
import sys
from pathlib import Path

DATA_DIR = Path(os.environ.get("PROGRAMDATA", r"C:\ProgramData")) / "MonitorRede"
DATA_DIR.mkdir(parents=True, exist_ok=True)

# Sem console (--noconsole), stdout/stderr não existem; algumas bibliotecas quebram sem eles.
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w")


def load_config() -> None:
    cfg = DATA_DIR / "config.ini"
    if not cfg.exists():
        return
    for raw in cfg.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith(("#", ";", "[")) or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


load_config()
os.environ.setdefault("MONITOR_DB", str(DATA_DIR / "monitor.db"))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    handlers=[logging.FileHandler(DATA_DIR / "monitor.log", encoding="utf-8")],
)

import uvicorn  # noqa: E402  (precisa vir depois do ajuste de stdout e do log)
from app.main import app  # noqa: E402

if __name__ == "__main__":
    uvicorn.run(
        app,
        host=os.environ.get("MONITOR_HOST", "0.0.0.0"),
        port=int(os.environ.get("MONITOR_PORT", "8000")),
        log_config=None,  # usa o log configurado acima
    )
