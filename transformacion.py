"""PC 2: limpieza, filtrado y numeracion de registros."""
import argparse
from comun import HOST, PUERTO_TRANSFORMACION, PUERTO_CARGA, servir, solicitar


def limpiar(valor):
    if isinstance(valor, str):
        return valor.strip()
    if isinstance(valor, list):
        return [limpiar(elemento) for elemento in valor]
    if isinstance(valor, dict):
        return {clave: limpiar(dato) for clave, dato in valor.items()}
    return valor


def vacio(valor):
    return valor is None or valor == "" or valor == [] or valor == {}


def transformar(registros):
    resultado = []
    claves = {clave for fila in registros for clave in fila}
    campo = "fila_etl"
    while campo in claves:
        campo = "_" + campo
    for fila in registros:
        limpia = limpiar(fila)
        if all(vacio(valor) for valor in limpia.values()):
            continue
        limpia[campo] = len(resultado) + 1
        resultado.append(limpia)
    return resultado, campo


def main():
    parser = argparse.ArgumentParser(description="Segunda etapa: transformacion")
    parser.add_argument("--escuchar", default=HOST)
    parser.add_argument("--destino", default=HOST, help="IP de carga")
    args = parser.parse_args()

    def procesar(mensaje):
        registros = mensaje["registros"]
        print(f"[TRANSFORMACION] Recibidos: {len(registros)} registros", flush=True)
        resultado, campo = transformar(registros)
        print(f"[TRANSFORMACION] Espacios limpiados; filas vacias eliminadas: {len(registros)-len(resultado)}", flush=True)
        print(f"[TRANSFORMACION] Campo agregado: {campo}. Enviando {len(resultado)} registros a {args.destino}:{PUERTO_CARGA}", flush=True)
        respuesta = solicitar(args.destino, PUERTO_CARGA, {"archivo": mensaje["archivo"], "registros": resultado, "campo": campo})
        print("[OK] Carga confirmada.", flush=True)
        return {"cantidad": respuesta["cantidad"], "destino": respuesta["destino"]}

    print("=== PC 2 | TRANSFORMACION ===", flush=True)
    servir(args.escuchar, PUERTO_TRANSFORMACION, procesar)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nEtapa detenida.")
