"""PC 3: recibe los datos transformados y los guarda en CSV."""
import argparse
import csv
import json
import re
from pathlib import Path
from comun import HOST, PUERTO_CARGA, servir

CARPETA = Path(__file__).resolve().parent / "resultados"


def guardar(mensaje):
    registros = mensaje["registros"]
    campo = mensaje["campo"]
    print(f"[CARGA] Recibidos: {len(registros)} registros transformados", flush=True)
    CARPETA.mkdir(exist_ok=True)
    nombre = re.sub(r"[^\w.-]", "_", Path(mensaje["archivo"]).stem).strip(".") or "datos"
    ruta = CARPETA / f"{nombre}_transformado.csv"
    columnas = list(dict.fromkeys(clave for fila in registros for clave in fila if clave != campo)) + [campo]
    temporal = ruta.with_suffix(".tmp")
    with temporal.open("w", encoding="utf-8-sig", newline="") as archivo:
        writer = csv.DictWriter(archivo, fieldnames=columnas, delimiter=";")
        writer.writeheader()
        for fila in registros:
            writer.writerow({clave: json.dumps(valor, ensure_ascii=False) if isinstance(valor, (dict, list)) else valor for clave, valor in fila.items()})
    temporal.replace(ruta)
    print(f"[OK] Archivo guardado: {ruta}", flush=True)
    return {"cantidad": len(registros), "destino": str(ruta)}


def main():
    parser = argparse.ArgumentParser(description="Tercera etapa: carga")
    parser.add_argument("--escuchar", default=HOST)
    args = parser.parse_args()
    print("=== PC 3 | CARGA ===", flush=True)
    servir(args.escuchar, PUERTO_CARGA, guardar)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nEtapa detenida.")
