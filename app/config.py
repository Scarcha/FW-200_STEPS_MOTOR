import os
import tomllib
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def cargar_env(ruta: Path) -> None:
    """Lee KEY=VALUE de un .env sin pisar variables que ya existan."""
    if not ruta.exists():
        return
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        clave, valor = linea.split("=", 1)
        clave = clave.strip().removeprefix("export ").strip()
        valor = valor.strip().strip('"').strip("'")
        os.environ.setdefault(clave, valor)


def cargar_config(ruta=None) -> dict:
    ruta = Path(ruta) if ruta else RAIZ / "config.toml"
    with open(ruta, "rb") as f:
        cfg = tomllib.load(f)
    cargar_env(RAIZ / ".env")
    cfg["datos"]["carpeta"] = os.path.expanduser(cfg["datos"]["carpeta"])
    os.makedirs(cfg["datos"]["carpeta"], exist_ok=True)
    return cfg
