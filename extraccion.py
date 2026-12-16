"""PC 1: lectura del archivo y envio de registros a la PC 2."""
import argparse
import csv
import io
import json
import re
import posixpath
from pathlib import Path
from zipfile import ZipFile
from xml.etree import ElementTree as ET
from comun import HOST, PUERTO_TRANSFORMACION, solicitar


def leer_texto(ruta):
    contenido = ruta.read_bytes()
    if contenido.startswith((b"\xff\xfe", b"\xfe\xff")):
        return contenido.decode("utf-16")
    try:
        return contenido.decode("utf-8-sig")
    except UnicodeDecodeError:
        return contenido.decode("cp1252")


def nombre_unico(nombre, usados):
    base = nombre or "columna"
    candidato = base
    numero = 2
    while candidato in usados:
        candidato = f"{base}_{numero}"
        numero += 1
    usados.add(candidato)
    return candidato


def convertir_tabla(filas):
    filas = list(filas)
    while filas and not any(str(v).strip() for v in filas[0] if v is not None):
        filas.pop(0)
    if not filas:
        return []
    ancho = max(map(len, filas))
    usados = set()
    encabezados = []
    for i in range(ancho):
        valor = filas[0][i] if i < len(filas[0]) else None
        nombre = str(valor).strip() if valor is not None else ""
        encabezados.append(nombre_unico(nombre or f"columna_{i+1}", usados))
    return [dict(zip(encabezados, list(fila) + [""] * (ancho-len(fila)))) for fila in filas[1:]]


def leer_delimitado(texto, extension):
    if extension == ".tsv":
        return convertir_tabla(csv.reader(io.StringIO(texto), delimiter="\t"))
    try:
        dialecto = csv.Sniffer().sniff(texto[:8192], delimiters=",;\t|")
    except csv.Error:
        if extension == ".txt":
            return [{"texto": linea} for linea in texto.splitlines()]
        # CSV de una columna o formato irregular.
        primera = texto.splitlines()[0] if texto.splitlines() else ""
        delimitador = max([",", ";", "\t", "|"], key=primera.count)
        return convertir_tabla(csv.reader(io.StringIO(texto), delimiter=delimitador))
    return convertir_tabla(csv.reader(io.StringIO(texto), dialecto))


def leer_json(texto):
    datos = json.loads(texto)
    if isinstance(datos, list):
        return [fila if isinstance(fila, dict) else {"valor": fila} for fila in datos]
    if isinstance(datos, dict):
        for clave in ("datos", "registros", "records", "data", "items"):
            if isinstance(datos.get(clave), list):
                return [fila if isinstance(fila, dict) else {"valor": fila} for fila in datos[clave]]
        return [datos]
    return [{"valor": datos}]


def leer_excel(ruta):
    # Lectura de XLSX sin instalar librerias externas.
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    rel = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
    with ZipFile(ruta) as libro:
        compartidas = []
        if "xl/sharedStrings.xml" in libro.namelist():
            raiz = ET.fromstring(libro.read("xl/sharedStrings.xml"))
            compartidas = ["".join(t.text or "" for t in si.findall(".//m:t", ns))
                           for si in raiz.findall("m:si", ns)]
        workbook = ET.fromstring(libro.read("xl/workbook.xml"))
        relaciones = ET.fromstring(libro.read("xl/_rels/workbook.xml.rels"))
        destinos = {r.attrib["Id"]: r.attrib["Target"] for r in relaciones}
        hojas = workbook.findall("m:sheets/m:sheet", ns)
        resultado = []
        for hoja in hojas:
            destino = destinos[hoja.attrib[rel]]
            archivo = destino.lstrip("/") if destino.startswith("/") else posixpath.normpath("xl/" + destino)
            raiz = ET.fromstring(libro.read(archivo))
            filas = []
            for fila_xml in raiz.findall("m:sheetData/m:row", ns):
                fila = []
                for celda in fila_xml.findall("m:c", ns):
                    letras = re.match(r"[A-Z]+", celda.get("r", "A")).group()
                    indice = 0
                    for letra in letras:
                        indice = indice * 26 + ord(letra) - 64
                    valor = celda.find("m:v", ns)
                    texto = valor.text if valor is not None and valor.text is not None else ""
                    tipo = celda.get("t")
                    if tipo == "s" and texto:
                        texto = compartidas[int(texto)]
                    elif tipo == "inlineStr":
                        texto = "".join(t.text or "" for t in celda.findall(".//m:t", ns))
                    while len(fila) < indice:
                        fila.append("")
                    fila[indice-1] = texto
                filas.append(fila)
            registros = convertir_tabla(filas)
            if len(hojas) > 1:
                claves = {clave for registro in registros for clave in registro}
                nombre_hoja = nombre_unico("_hoja", claves)
                for registro in registros:
                    if any(str(valor).strip() for valor in registro.values() if valor is not None):
                        registro[nombre_hoja] = hoja.get("name", "")
            resultado.extend(registros)
        return resultado


def extraer(ruta):
    extension = ruta.suffix.lower()
    if extension == ".xlsx":
        return leer_excel(ruta)
    if extension == ".json":
        return leer_json(leer_texto(ruta))
    if extension in (".csv", ".tsv", ".txt"):
        return leer_delimitado(leer_texto(ruta), extension)
    raise ValueError("Formato no admitido. Use CSV, TSV, TXT, JSON o XLSX.")


def ejecutar(archivo, host):
    ruta = Path(archivo.strip().strip('"').strip("'")).expanduser()
    if not ruta.is_file():
        raise FileNotFoundError(f"No se encontro el archivo: {ruta}")
    registros = extraer(ruta)
    print(f"[EXTRACCION] Archivo: {ruta.name} | Registros leidos: {len(registros)}", flush=True)
    print(f"[EXTRACCION] Enviando a {host}:{PUERTO_TRANSFORMACION}...", flush=True)
    respuesta = solicitar(host, PUERTO_TRANSFORMACION, {"archivo": ruta.name, "registros": registros})
    print(f"[OK] Flujo completo. Registros guardados: {respuesta['cantidad']}", flush=True)
    print(f"Resultado en CARGA: {respuesta['destino']}", flush=True)


def main():
    parser = argparse.ArgumentParser(description="Primera etapa: extraccion")
    parser.add_argument("archivo", nargs="?")
    parser.add_argument("--destino", default=HOST, help="IP de transformacion")
    args = parser.parse_args()
    print("=== PC 1 | EXTRACCION ===", flush=True)
    if args.archivo:
        ejecutar(args.archivo, args.destino)
        return
    print("Escriba o arrastre un archivo CSV, TSV, TXT, JSON o XLSX.")
    while True:
        archivo = input("\nRuta del archivo (Enter para salir): ").strip()
        if not archivo:
            break
        try:
            ejecutar(archivo, args.destino)
        except Exception as error:
            print(f"[ERROR] {error}")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"[ERROR] {error}", flush=True)
        raise SystemExit(1)
