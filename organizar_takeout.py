"""
Organizador de Google Takeout
-----------------------------
Este script procesa una carpeta local que contiene archivos de Google Takeout
y los organiza automáticamente en carpetas por tipo (Fotos/Videos), año y mes,
utilizando metadatos EXIF, archivos JSON complementarios o el nombre del archivo.

Autor: Gemini CLI
Fecha: Mayo 2026
"""

import os
import re
import json
import shutil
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

# Carpeta donde descomprimiste el Takeout de Google Fotos
CARPETA_TAKEOUT = r"C:\Users\avtov\Downloads\Takeout"

# Carpeta donde se van a guardar las fotos organizadas
CARPETA_DESTINO = str(Path.home() / "MisFotosOrganizadas")

# Si es True, copia los archivos (el original queda en Takeout)
# Si es False, mueve los archivos (más rápido, libera espacio)
COPIAR_EN_VEZ_DE_MOVER = True

# Nombres de los meses en español
MESES = {
    1:  "01 - Enero",
    2:  "02 - Febrero",
    3:  "03 - Marzo",
    4:  "04 - Abril",
    5:  "05 - Mayo",
    6:  "06 - Junio",
    7:  "07 - Julio",
    8:  "08 - Agosto",
    9:  "09 - Septiembre",
    10: "10 - Octubre",
    11: "11 - Noviembre",
    12: "12 - Diciembre",
}

# Extensiones a procesar
EXTENSIONES_FOTO = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".tiff", ".tif", ".heic", ".raw", ".cr2", ".nef"}
EXTENSIONES_VIDEO = {".mp4", ".mov", ".avi", ".mkv", ".wmv", ".3gp", ".m4v", ".mpg", ".mpeg", ".webm"}

# ─────────────────────────────────────────
#  FUNCIONES DE EXTRACCIÓN DE FECHA
# ─────────────────────────────────────────

def obtener_fecha_exif(ruta_archivo):
    """
    Intenta extraer la fecha desde los metadatos EXIF de la imagen.

    Args:
        ruta_archivo (Path): Ruta al archivo de imagen.

    Returns:
        datetime: Objeto datetime o None si no se encuentra.
    """
    try:
        from PIL import Image
        from PIL.ExifTags import TAGS
        with Image.open(ruta_archivo) as img:
            exif_data = img._getexif()
            if exif_data:
                for tag_id, valor in exif_data.items():
                    tag = TAGS.get(tag_id, tag_id)
                    if tag in ("DateTimeOriginal", "DateTime", "DateTimeDigitized"):
                        return datetime.strptime(valor, "%Y:%m:%d %H:%M:%S")
    except Exception:
        pass
    return None


def obtener_fecha_json(ruta_archivo):
    """
    Busca y procesa el archivo .json de metadatos de Google Takeout.

    Args:
        ruta_archivo (Path): Ruta al archivo de media.

    Returns:
        datetime: Objeto datetime o None si no se encuentra.
    """
    posibles = [
        Path(str(ruta_archivo) + ".json"),
        ruta_archivo.with_suffix(".json"),
        ruta_archivo.parent / (ruta_archivo.name + ".json"),
    ]
    for json_path in posibles:
        if json_path.exists():
            try:
                with open(json_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                for campo in ("photoTakenTime", "creationTime"):
                    if campo in data:
                        timestamp = int(data[campo].get("timestamp", 0))
                        if timestamp > 0:
                            return datetime.fromtimestamp(timestamp)
            except Exception:
                pass
    return None


def obtener_fecha_nombre(nombre_archivo):
    """
    Intenta extraer la fecha basándose en patrones comunes de nombres de archivo.

    Args:
        nombre_archivo (str): Nombre del archivo.

    Returns:
        datetime: Objeto datetime o None.
    """
    patrones = [
        r"(\d{4})[-_](\d{2})[-_](\d{2})",
        r"(\d{4})(\d{2})(\d{2})_\d{6}",
        r"IMG-(\d{4})(\d{2})(\d{2})-",
        r"VID-(\d{4})(\d{2})(\d{2})-",
        r"(\d{4})(\d{2})(\d{2})\d{6}",
    ]
    for patron in patrones:
        match = re.search(patron, nombre_archivo)
        if match:
            try:
                anio, mes, dia = int(match.group(1)), int(match.group(2)), int(match.group(3))
                if 1990 <= anio <= 2030 and 1 <= mes <= 12 and 1 <= dia <= 31:
                    return datetime(anio, mes, dia)
            except Exception:
                pass
    return None


def obtener_fecha_modificacion(ruta_archivo):
    """
    Obtiene la fecha de modificación del sistema de archivos.

    Args:
        ruta_archivo (Path): Ruta al archivo.

    Returns:
        datetime: Objeto datetime.
    """
    try:
        return datetime.fromtimestamp(ruta_archivo.stat().st_mtime)
    except Exception:
        return None


def obtener_fecha(ruta_archivo):
    """
    Intenta obtener la fecha por varios métodos en orden de confiabilidad.

    Args:
        ruta_archivo (Path): Ruta al archivo.

    Returns:
        tuple: (datetime, str) La fecha y el método utilizado.
    """
    ext = ruta_archivo.suffix.lower()
    if ext in EXTENSIONES_FOTO:
        fecha = obtener_fecha_exif(ruta_archivo)
        if fecha:
            return fecha, "EXIF"

    fecha = obtener_fecha_json(ruta_archivo)
    if fecha:
        return fecha, "JSON"

    fecha = obtener_fecha_nombre(ruta_archivo.name)
    if fecha:
        return fecha, "nombre"

    fecha = obtener_fecha_modificacion(ruta_archivo)
    if fecha:
        return fecha, "modificación"

    return None, "sin fecha"


# ─────────────────────────────────────────
#  PROCESAMIENTO DE ARCHIVOS
# ─────────────────────────────────────────

def obtener_carpeta_destino(fecha, es_video, carpeta_base):
    """Determina la carpeta destino basada en fecha y tipo."""
    anio = str(fecha.year) if fecha else "Sin_fecha"
    mes = MESES.get(fecha.month, f"{fecha.month:02d}") if fecha else ""
    tipo = "Videos" if es_video else "Fotos"

    carpeta = Path(carpeta_base) / tipo / anio / mes
    carpeta.mkdir(parents=True, exist_ok=True)
    return carpeta


def limpiar_nombre(nombre):
    """Sanea el nombre del archivo."""
    for char in r'\/:*?"<>|':
        nombre = nombre.replace(char, "_")
    return nombre.strip()


def procesar_archivo(ruta_archivo, carpeta_base, copiar):
    """
    Procesa un archivo individual: detecta fecha, destino y realiza la acción.

    Args:
        ruta_archivo (Path): Ruta al archivo de origen.
        carpeta_base (str): Ruta base de destino.
        copiar (bool): Si se debe copiar o mover.

    Returns:
        tuple: (bool, str, str) Éxito, método de fecha y detalle.
    """
    ext = ruta_archivo.suffix.lower()
    es_video = ext in EXTENSIONES_VIDEO

    fecha, metodo = obtener_fecha(ruta_archivo)
    carpeta_destino = obtener_carpeta_destino(fecha, es_video, carpeta_base)

    nombre = limpiar_nombre(ruta_archivo.name)
    ruta_destino = carpeta_destino / nombre

    # Evitar sobreescribir
    contador = 1
    while ruta_destino.exists():
        stem = Path(nombre).stem
        sufijo = Path(nombre).suffix
        ruta_destino = carpeta_destino / f"{stem}_{contador}{sufijo}"
        contador += 1

    try:
        if copiar:
            shutil.copy2(str(ruta_archivo), str(ruta_destino))
        else:
            shutil.move(str(ruta_archivo), str(ruta_destino))
        return True, metodo, str(ruta_destino)
    except Exception as e:
        return False, metodo, str(e)


def listar_archivos_media(carpeta_takeout):
    """Lista recursivamente todos los archivos de media en el Takeout."""
    archivos = []
    todas_ext = EXTENSIONES_FOTO | EXTENSIONES_VIDEO
    carpeta = Path(carpeta_takeout)

    for ruta in carpeta.rglob("*"):
        if ruta.is_file() and ruta.suffix.lower() in todas_ext:
            archivos.append(ruta)

    return archivos


def generar_reporte(resultados, carpeta_destino):
    """Genera un reporte detallado de la organización."""
    reporte_path = Path(carpeta_destino) / "reporte_organizacion.txt"
    exitosos = [r for r in resultados if r["ok"]]
    fallidos  = [r for r in resultados if not r["ok"]]

    metodos = {}
    for r in exitosos:
        metodos[r["metodo"]] = metodos.get(r["metodo"], 0) + 1

    with open(reporte_path, "w", encoding="utf-8") as f:
        f.write("=" * 60 + "\n")
        f.write("  REPORTE DE ORGANIZACION - GOOGLE TAKEOUT\n")
        f.write(f"  Fecha: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}\n")
        f.write("=" * 60 + "\n\n")
        f.write(f"✅ Archivos organizados: {len(exitosos)}\n")
        f.write(f"❌ Con errores:          {len(fallidos)}\n\n")
        f.write("Fuente de fecha usada:\n")
        for metodo, cantidad in metodos.items():
            f.write(f"  • {metodo}: {cantidad} archivos\n")

        if fallidos:
            f.write("\n" + "─" * 60 + "\n")
            f.write("ARCHIVOS CON ERROR:\n")
            f.write("─" * 60 + "\n")
            for r in fallidos:
                f.write(f"  • {r['nombre']}\n    Error: {r['detalle']}\n")

    logging.info(f"Reporte guardado en: {reporte_path}")


def main():
    """Función principal que orquesta la organización."""
    print("=" * 60)
    print("  ORGANIZADOR DE GOOGLE TAKEOUT")
    print("=" * 60)

    try:
        carpeta_takeout = Path(CARPETA_TAKEOUT)
        if not carpeta_takeout.exists():
            logging.error(f"No se encontró la carpeta del Takeout: {CARPETA_TAKEOUT}")
            return

        print(f"\n📂 Carpeta Takeout:  {CARPETA_TAKEOUT}")
        print(f"📂 Carpeta destino:  {CARPETA_DESTINO}")
        accion = "Copiando" if COPIAR_EN_VEZ_DE_MOVER else "Moviendo"
        
        logging.info(f"{accion} archivos...")
        archivos = listar_archivos_media(CARPETA_TAKEOUT)
        print(f"✅ Encontrados: {len(archivos)} archivos\n")

        if not archivos:
            logging.warning("No se encontraron archivos para procesar.")
            return

        input("Presioná Enter para comenzar la organización... ")

        resultados = []
        total = len(archivos)

        for i, ruta in enumerate(archivos, 1):
            print(f"[{i}/{total}] Procesando: {ruta.name[:60]}", end="\r")
            ok, metodo, detalle = procesar_archivo(ruta, CARPETA_DESTINO, COPIAR_EN_VEZ_DE_MOVER)
            resultados.append({
                "nombre": ruta.name,
                "ok": ok,
                "metodo": metodo,
                "detalle": detalle
            })

        exitosos = sum(1 for r in resultados if r["ok"])
        print(f"\n\n{'=' * 60}")
        print(f"  ¡Proceso completado!")
        print(f"  ✅ {exitosos} archivos organizados")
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