"""Crear el ZIP que carga el notebook con los archivos del repo local."""
import argparse
from pathlib import Path
import subprocess
from zipfile import ZIP_DEFLATED, ZipFile

RAIZ = Path(__file__).resolve().parent


def empaquetar(destino):
    destino = Path(destino).resolve()
    raw = subprocess.check_output(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"], cwd=RAIZ
    )
    paths = sorted({RAIZ / name for name in raw.decode("utf-8").split("\0") if name})
    if any(p.is_symlink() or not p.resolve().is_relative_to(RAIZ) for p in paths):
        raise ValueError("El repo contiene enlaces fuera del proyecto o enlaces simbólicos")
    paths = [p for p in paths if p.is_file() and p.resolve() != destino]
    required = {RAIZ / name for name in ("agente.py", "pyproject.toml", "uv.lock", "colab/proyecto_final.ipynb")}
    if not required.issubset(paths):
        raise ValueError("Faltan archivos de arranque. Revisá el estado de Git")
    with ZipFile(destino, "w", ZIP_DEFLATED) as zip_:
        for path in paths:
            zip_.write(path, path.relative_to(RAIZ).as_posix())
    with ZipFile(destino) as zip_:
        if zip_.testzip() is not None:
            raise ValueError("No se pudo verificar el ZIP generado")
    return len(paths)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--salida", type=Path, default=RAIZ / "proyecto_final_colab.zip")
    args = parser.parse_args()
    print(f"{args.salida}: {empaquetar(args.salida)} archivos")


if __name__ == "__main__":
    main()
