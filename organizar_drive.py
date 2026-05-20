"""
Organizador de Google Drive
---------------------------
Este script descarga todos los archivos de Google Drive y los organiza 
automáticamente en carpetas locales por categoría (Documentos, Imágenes, 
Videos, etc.) y por año de creación/modificación.

Autor: Gemini CLI
Fecha: Mayo 2026
"""

import os
import io
import json
import time
import mimetypes
import logging
from datetime import datetime
from pathlib import Path

# Configuración de logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

# ─────────────────────────────────────────
#  CONFIGURACIÓN
# ─────────────────────────────────────────

# Carpeta donde se van a guardar todos los archivos descargados
CARPETA_DESTINO = str(Path.home() / "MiDriveOrganizado")

# Si es True, descarga también archivos en subcarpetas de Drive
INCLUIR_SUBCARPETAS = True

# Máximo de archivos a descargar (0 = sin límite)
LIMITE_ARCHIVOS = 0

# ─────────────────────────────────────────
#  CATEGORÍAS POR TIPO DE ARCHIVO
# ─────────────────────────────────────────

CATEGORIAS = {
    "Documentos": [
        "application/vnd.google-apps.document",
        "application/msword",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "text/plain",
        "application/rtf",
        "text/rtf",
    ],
    "Planillas": [
        "application/vnd.google-apps.spreadsheet",
        "application/vnd.ms-excel",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "text/csv",
    ],
    "Presentaciones": [
        "application/vnd.google-apps.presentation",
        "application/vnd.ms-powerpoint",
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ],
    "PDFs": [
        "application/pdf",
    ],
    "Imagenes": [
        "image/jpeg",
        "image/png",
        "image/gif",
        "image/webp",
        "image/svg+xml",
        "image/bmp",
        "image/tiff",
    ],
    "Videos": [
        "video/mp4",
        "video/mpeg",
        "video/quicktime",
        "video/x-msvideo",
        "video/x-ms-wmv",
        "video/webm",
        "video/3gpp",
    ],
    "Audio": [
        "audio/mpeg",
        "audio/wav",
        "audio/ogg",
        "audio/mp4",
        "audio/flac",
        "audio/aac",
    ],
    "Comprimidos": [
        "application/zip",
        "application/x-rar-compressed",
        "application/x-7z-compressed",
        "application/gzip",
        "application/x-tar",
    ],
    "Codigo": [
        "text/html",
        "text/css",
        "text/javascript",
        "application/javascript",
        "application/json",
        "application/xml",
        "text/xml",
        "text/x-python",
        "text/x-java-source",
    ],
    "Formularios": [
        "application/vnd.google-apps.form",
    ],
}

# Tipos de Google Docs y su extensión de exportación
GOOGLE_EXPORT = {
    "application/vnd.google-apps.document":     ("application/vnd.openxmlformats-officedocument.wordprocessingml.document", ".docx"),
    "application/vnd.google-apps.spreadsheet":  ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", ".xlsx"),
    "application/vnd.google-apps.presentation": ("application/vnd.openxmlformats-officedocument.presentationml.presentation", ".pptx"),
    "application/vnd.google-apps.form":         ("application/pdf", ".pdf"),
    "application/vnd.google-apps.drawing":      ("image/png", ".png"),
}

# ─────────────────────────────────────────
#  FUNCIONES PRINCIPALES
# ─────────────────────────────────────────

def obtener_categoria(mime_type):
    """
    Determina la categoría de un archivo basándose en su tipo MIME.

    Args:
        mime_type (str): El tipo MIME del archivo.

    Returns:
        str: El nombre de la categoría (e.g., 'Documentos', 'Imagenes') o 'Otros'.
    """
    for categoria, tipos in CATEGORIAS.items():
        if mime_type in tipos:
            return categoria
    return "Otros"


def limpiar_nombre(nombre):
    """
    Elimina caracteres no permitidos en nombres de archivo de Windows.

    Args:
        nombre (str): Nombre original del archivo.

    Returns:
        str: Nombre saneado.
    """
    caracteres_invalidos = r'\/:*?"<>|'
    for char in caracteres_invalidos:
        nombre = nombre.replace(char, "_")
    return nombre.strip()


def obtener_anio(fecha_str):
    """
    Extrae el año de una cadena de fecha en formato ISO 8601.

    Args:
        fecha_str (str): Fecha en formato ISO 8601 (e.g., '2023-10-25T12:00:00Z').

    Returns:
        str: El año como cadena o 'Sin_fecha' si ocurre un error.
    """
    try:
        return datetime.fromisoformat(fecha_str.replace("Z", "+00:00")).strftime("%Y")
    except Exception:
        return "Sin_fecha"


def autenticar():
    """
    Realiza la autenticación con la API de Google Drive.
    Requiere un archivo 'credentials.json' en el mismo directorio.

    Returns:
        googleapiclient.discovery.Resource: El servicio de Google Drive.
    """
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build

    SCOPES = ["https://www.googleapis.com/auth/drive.readonly"]
    creds = None
    token_path = "token.json"
    creds_path = "credentials.json"

    if not os.path.exists(creds_path):
        logging.error("No se encontró 'credentials.json'. Por favor, sigue las instrucciones.")
        exit(1)

    if os.path.exists(token_path):
        creds = Credentials.from_authorized_user_file(token_path, SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(creds_path, SCOPES)
            creds = flow.run_local_server(port=0)
        with open(token_path, "w") as token:
            token.write(creds.to_json())

    return build("drive", "v3", credentials=creds)


def listar_archivos(service):
    """
    Recupera la lista de todos los archivos no eliminados en Drive que no sean carpetas.

    Args:
        service: El servicio de Google Drive autenticado.

    Returns:
        list: Una lista de diccionarios con la información de los archivos.
    """
    archivos = []
    page_token = None
    query = "mimeType != 'application/vnd.google-apps.folder' and trashed = false"

    logging.info("Consultando archivos en Google Drive...")

    while True:
        response = service.files().list(
            q=query,
            pageSize=1000,
            fields="nextPageToken, files(id, name, mimeType, createdTime, modifiedTime, size)",
            pageToken=page_token
        ).execute()

        lote = response.get("files", [])
        archivos.extend(lote)
        print(f"   Encontrados hasta ahora: {len(archivos)} archivos...", end="\r")

        page_token = response.get("nextPageToken")
        if not page_token:
            break

    print(f"\n✅ Total de archivos encontrados: {len(archivos)}")
    return archivos


def descargar_archivo(service, archivo, carpeta_destino):
    """
    Descarga un archivo específico de Google Drive y lo guarda en la estructura de carpetas.

    Args:
        service: El servicio de Google Drive.
        archivo (dict): Metadatos del archivo a descargar.
        carpeta_destino (str): Ruta base donde se guardará el archivo.

    Returns:
        tuple: (bool, str) Indicando si fue exitoso y la ruta final o el error.
    """
    from googleapiclient.http import MediaIoBaseDownload

    mime = archivo.get("mimeType", "")
    nombre_original = limpiar_nombre(archivo.get("name", "sin_nombre"))
    fecha = archivo.get("createdTime") or archivo.get("modifiedTime", "")
    anio = obtener_anio(fecha)
    categoria = obtener_categoria(mime)

    # Carpeta final: MiDriveOrganizado / Categoria / Año
    carpeta_final = Path(carpeta_destino) / categoria / anio
    carpeta_final.mkdir(parents=True, exist_ok=True)

    try:
        if mime in GOOGLE_EXPORT:
            # Archivo nativo de Google → exportar
            export_mime, extension = GOOGLE_EXPORT[mime]
            if not nombre_original.endswith(extension):
                nombre_archivo = nombre_original + extension
            else:
                nombre_archivo = nombre_original

            ruta_destino = carpeta_final / nombre_archivo

            # Evitar sobreescribir
            contador = 1
            while ruta_destino.exists():
                stem = Path(nombre_archivo).stem
                ruta_destino = carpeta_final / f"{stem}_{contador}{extension}"
                contador += 1

            request = service.files().export_media(
                fileId=archivo["id"],
                mimeType=export_mime
            )
        else:
            # Archivo binario normal → descargar directo
            extension = ""
            ext_guess = mimetypes.guess_extension(mime)
            if ext_guess and not nombre_original.endswith(ext_guess):
                extension = ext_guess

            nombre_archivo = nombre_original + extension
            ruta_destino = carpeta_final / nombre_archivo

            contador = 1
            while ruta_destino.exists():
                stem = Path(nombre_original).stem
                ruta_destino = carpeta_final / f"{stem}_{contador}{extension}"
                contador += 1

            request = service.files().get_media(fileId=archivo["id"])

        # Descargar con buffer
        with io.FileIO(str(ruta_destino), "wb") as fh:
            downloader = MediaIoBaseDownload(fh, request, chunksize=10 * 1024 * 1024)
            done = False
            while not done:
                status, done = downloader.next_chunk()
        return True, str(ruta_destino)

    except Exception as e:
        return False, str(e)


def generar_reporte(resultados, carpeta_destino):
    """
    Genera un archivo de texto con el resumen de la operación de descarga.

    Args:
        resultados (list): Lista de diccionarios con los resultados de cada descarga.
        carpeta_destino (str): Ruta donde se guardará el reporte.
    """
    reporte_path = Path(carpeta_destino) / "reporte_descarga.txt"
    exitosos = [r for r in resultados if r["ok"]]
    fallidos = [r for r in resultados if not r["ok"]]

    with open(reporte_path, "w", encoding="utf-8") as f:
        f.write("=" * 60 + "\n")
        f.write("  REPORTE DE DESCARGA - GOOGLE DRIVE\n")
        f.write(f"  Fecha: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}\n")
        f.write("=" * 60 + "\n\n")
        f.write(f"✅ Descargados exitosamente: {len(exitosos)}\n")
        f.write(f"❌ Con errores:              {len(fallidos)}\n")
        f.write(f"📁 Carpeta destino:          {carpeta_destino}\n\n")

        if fallidos:
            f.write("─" * 60 + "\n")
            f.write("ARCHIVOS CON ERROR:\n")
            f.write("─" * 60 + "\n")
            for r in fallidos:
                f.write(f"  • {r['nombre']}\n")
                f.write(f"    Error: {r['detalle']}\n")

    logging.info(f"Reporte guardado en: {reporte_path}")


def main():
    """Función principal que orquesta la ejecución del script."""
    print("=" * 60)
    print("  ORGANIZADOR DE GOOGLE DRIVE")
    print("=" * 60)

    try:
        service = autenticar()
        logging.info("Autenticación exitosa con Google Drive.")

        archivos = listar_archivos(service)

        if LIMITE_ARCHIVOS > 0:
            archivos = archivos[:LIMITE_ARCHIVOS]
            logging.warning(f"Modo limitado: se descargarán solo {LIMITE_ARCHIVOS} archivos.")

        print(f"\n📂 Carpeta de destino: {CARPETA_DESTINO}")
        print(f"   Se crearán subcarpetas por tipo y año automáticamente.\n")
        
        # En entornos automatizados esto podría saltarse
        input("Presioná Enter para comenzar la descarga... ")

        resultados = []
        total = len(archivos)

        for i, archivo in enumerate(archivos, 1):
            nombre = archivo.get("name", "sin_nombre")
            print(f"[{i}/{total}] Descargando: {nombre[:60]}...", end="\r")

            ok, detalle = descargar_archivo(service, archivo, CARPETA_DESTINO)
            resultados.append({"nombre": nombre, "ok": ok, "detalle": detalle})

            # Pausa pequeña para no saturar la API
            time.sleep(0.1)

        exitosos = sum(1 for r in resultados if r["ok"])
        print(f"\n\n{'=' * 60}")
        print(f"  ¡Descarga completada!")
        print(f"  ✅ {exitosos} archivos descargados")
        print(f"  ❌ {total - exitosos} con errores")
        print(f"{'=' * 60}")

        generar_reporte(resultados, CARPETA_DESTINO)
        print(f"\n📁 Archivos disponibles en:\n   {CARPETA_DESTINO}\n")
        
    except KeyboardInterrupt:
        logging.info("\nProceso interrumpido por el usuario.")
    except Exception as e:
        logging.error(f"Error inesperado: {e}")
    finally:
        input("Presioná Enter para cerrar...")


if __name__ == "__main__":
    main()