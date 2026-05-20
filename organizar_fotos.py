"""
Organizador de Google Fotos
---------------------------
Este script descarga todas las fotos y videos de Google Fotos y los organiza
automáticamente en carpetas locales por tipo (Fotos/Videos), año y mes.

Autor: Gemini CLI
Fecha: Mayo 2026
"""

import os
import io
import json
import time
import requests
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

# Carpeta donde se guardarán las fotos descargadas
CARPETA_DESTINO = str(Path.home() / "MisFotosOrganizadas")

# Si es True, también descarga videos de Google Fotos
INCLUIR_VIDEOS = True

# Máximo de fotos a descargar (0 = sin límite)
LIMITE_FOTOS = 0

# Nombres de los meses en español
MESES = {
    "01": "01 - Enero",
    "02": "02 - Febrero",
    "03": "03 - Marzo",
    "04": "04 - Abril",
    "05": "05 - Mayo",
    "06": "06 - Junio",
    "07": "07 - Julio",
    "08": "08 - Agosto",
    "09": "09 - Septiembre",
    "10": "10 - Octubre",
    "11": "11 - Noviembre",
    "12": "12 - Diciembre",
}

# ─────────────────────────────────────────
#  AUTENTICACIÓN
# ─────────────────────────────────────────

def autenticar():
    """
    Realiza la autenticación con la API de Google Photos.
    Requiere un archivo 'credentials.json' en el mismo directorio.

    Returns:
        google.oauth2.credentials.Credentials: Las credenciales de acceso.
    """
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.auth.transport.requests import Request

    SCOPES = ["https://photoslibrary.googleapis.com/auth/photoslibrary.readonly"]
    creds = None
    token_path = "token_fotos.json"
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

    return creds


# ─────────────────────────────────────────
#  LISTAR ELEMENTOS
# ─────────────────────────────────────────

def listar_fotos(creds):
    """
    Recupera la lista de todos los elementos (fotos/videos) de Google Fotos.

    Args:
        creds: Credenciales de autenticación.

    Returns:
        list: Lista de diccionarios con la información de los elementos.
    """
    fotos = []
    page_token = None
    headers = {"Authorization": f"Bearer {creds.token}"}
    url = "https://photoslibrary.googleapis.com/v1/mediaItems"

    logging.info("Consultando biblioteca de Google Fotos...")

    while True:
        params = {"pageSize": 100}
        if page_token:
            params["pageToken"] = page_token

        response = requests.get(url, headers=headers, params=params)

        if response.status_code == 401:
            from google.auth.transport.requests import Request
            creds.refresh(Request())
            headers = {"Authorization": f"Bearer {creds.token}"}
            response = requests.get(url, headers=headers, params=params)

        if response.status_code != 200:
            logging.error(f"Error al listar fotos: {response.status_code} - {response.text}")
            break

        data = response.json()
        items = data.get("mediaItems", [])

        if not INCLUIR_VIDEOS:
            items = [i for i in items if not i.get("mediaMetadata", {}).get("video")]

        fotos.extend(items)
        print(f"   Encontrados hasta ahora: {len(fotos)} elementos...", end="\r")

        page_token = data.get("nextPageToken")
        if not page_token:
            break

    print(f"\n✅ Total de elementos encontrados: {len(fotos)}")
    return fotos


# ─────────────────────────────────────────
#  DESCARGAR ELEMENTO
# ─────────────────────────────────────────

def obtener_carpeta_destino(item, carpeta_base):
    """
    Determina la ruta de la carpeta de destino basada en la fecha del elemento.

    Args:
        item (dict): Metadatos del elemento.
        carpeta_base (str): Ruta base de descarga.

    Returns:
        Path: Objeto Path con la ruta de destino.
    """
    metadata = item.get("mediaMetadata", {})
    fecha_str = metadata.get("creationTime", "")

    try:
        fecha = datetime.fromisoformat(fecha_str.replace("Z", "+00:00"))
        anio = fecha.strftime("%Y")
        mes_num = fecha.strftime("%m")
        mes = MESES.get(mes_num, mes_num)
    except Exception:
        anio = "Sin_fecha"
        mes = "Sin_mes"

    tipo = "Videos" if metadata.get("video") else "Fotos"

    carpeta = Path(carpeta_base) / tipo / anio / mes
    carpeta.mkdir(parents=True, exist_ok=True)
    return carpeta


def limpiar_nombre(nombre):
    """Sanea el nombre del archivo para Windows."""
    for char in r'\/:*?"<>|':
        nombre = nombre.replace(char, "_")
    return nombre.strip()


def descargar_foto(item, carpeta_base, creds):
    """
    Descarga una foto o video individual desde Google Fotos.

    Args:
        item (dict): Metadatos del elemento.
        carpeta_base (str): Ruta base.
        creds: Credenciales de autenticación.

    Returns:
        tuple: (bool, str) Éxito y detalle del resultado.
    """
    nombre_original = limpiar_nombre(item.get("filename", "sin_nombre"))
    base_url = item.get("baseUrl", "")

    if not base_url:
        return False, "Sin URL de descarga"

    metadata = item.get("mediaMetadata", {})
    download_url = base_url + ("=dv" if metadata.get("video") else "=d")

    carpeta = obtener_carpeta_destino(item, carpeta_base)
    ruta_destino = carpeta / nombre_original

    # Evitar sobreescribir
    if ruta_destino.exists():
        stem = Path(nombre_original).stem
        ext = Path(nombre_original).suffix
        contador = 1
        while ruta_destino.exists():
            ruta_destino = carpeta / f"{stem}_{contador}{ext}"
            contador += 1

    try:
        headers = {"Authorization": f"Bearer {creds.token}"}
        response = requests.get(download_url, headers=headers, stream=True, timeout=60)

        if response.status_code == 401:
            from google.auth.transport.requests import Request
            creds.refresh(Request())
            headers = {"Authorization": f"Bearer {creds.token}"}
            response = requests.get(download_url, headers=headers, stream=True, timeout=60)

        if response.status_code != 200:
            return False, f"HTTP {response.status_code}"

        with open(ruta_destino, "wb") as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)

        return True, str(ruta_destino)

    except Exception as e:
        return False, str(e)


def generar_reporte(resultados, carpeta_destino):
    """Genera un resumen de la operación en un archivo TXT."""
    reporte_path = Path(carpeta_destino) / "reporte_fotos.txt"
    exitosos = [r for r in resultados if r["ok"]]
    fallidos = [r for r in resultados if not r["ok"]]

    with open(reporte_path, "w", encoding="utf-8") as f:
        f.write("=" * 60 + "\n")
        f.write("  REPORTE DE DESCARGA - GOOGLE FOTOS\n")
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
    """Función principal."""
    print("=" * 60)
    print("  ORGANIZADOR DE GOOGLE FOTOS")
    print("=" * 60)

    try:
        creds = autenticar()
        logging.info("Autenticación exitosa con Google Fotos.")

        elementos = listar_fotos(creds)

        if LIMITE_FOTOS > 0:
            elementos = elementos[:LIMITE_FOTOS]
            logging.warning(f"Modo limitado: se descargarán solo {LIMITE_FOTOS} elementos.")

        print(f"\n📂 Carpeta de destino: {CARPETA_DESTINO}")
        print(f"   Estructura: Fotos/Videos -> Año -> Mes\n")
        input("Presioná Enter para comenzar la descarga... ")

        resultados = []
        total = len(elementos)

        for i, item in enumerate(elementos, 1):
            nombre = item.get("filename", "sin_nombre")
            print(f"[{i}/{total}] Descargando: {nombre[:55]}...", end="\r")

            ok, detalle = descargar_foto(item, CARPETA_DESTINO, creds)
            resultados.append({"nombre": nombre, "ok": ok, "detalle": detalle})

            time.sleep(0.05)

        exitosos = sum(1 for r in resultados if r["ok"])
        print(f"\n\n{'=' * 60}")
        print(f"  ¡Descarga completada!")
        print(f"  ✅ {exitosos} elementos descargados")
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