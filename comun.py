"""Protocolo de mensajes JSON sobre sockets TCP/IP."""
import json
import struct
import socket
import time

HOST = "127.0.0.1"
PUERTO_TRANSFORMACION = 5051
PUERTO_CARGA = 5052
MAX_BYTES = 100 * 1024 * 1024


def recibir_exactamente(sock, cantidad):
    datos = bytearray()
    while len(datos) < cantidad:
        bloque = sock.recv(min(65536, cantidad - len(datos)))
        if not bloque:
            raise ConnectionError("Conexion cerrada antes de recibir el mensaje.")
        datos.extend(bloque)
    return bytes(datos)


def enviar(sock, mensaje):
    datos = json.dumps(mensaje, ensure_ascii=False, allow_nan=False).encode("utf-8")
    if len(datos) > MAX_BYTES:
        raise ValueError("El mensaje supera los 100 MB.")
    sock.sendall(struct.pack("!I", len(datos)) + datos)


def recibir(sock):
    longitud = struct.unpack("!I", recibir_exactamente(sock, 4))[0]
    if longitud > MAX_BYTES:
        raise ValueError("Mensaje demasiado grande.")
    return json.loads(recibir_exactamente(sock, longitud).decode("utf-8"))


def solicitar(host, puerto, mensaje):
    # Permite iniciar las etapas casi simultaneamente.
    for intento in range(10):
        try:
            conexion = socket.create_connection((host, puerto), timeout=5)
            break
        except OSError:
            if intento == 9:
                raise
            time.sleep(0.5)
    with conexion:
        conexion.settimeout(120)
        enviar(conexion, mensaje)
        respuesta = recibir(conexion)
    if not respuesta.get("ok"):
        raise RuntimeError(respuesta.get("error", "La etapa siguiente fallo."))
    return respuesta


def servir(host, puerto, procesar):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as servidor:
        servidor.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        servidor.bind((host, puerto))
        servidor.listen(5)
        print(f"Escuchando en {host}:{puerto}", flush=True)
        while True:
            conexion, direccion = servidor.accept()
            with conexion:
                conexion.settimeout(120)
                try:
                    print(f"Conexion recibida desde {direccion[0]}:{direccion[1]}", flush=True)
                    respuesta = procesar(recibir(conexion))
                    enviar(conexion, {"ok": True, **respuesta})
                except Exception as error:
                    print(f"ERROR: {error}", flush=True)
                    try:
                        enviar(conexion, {"ok": False, "error": str(error)})
                    except OSError:
                        pass
