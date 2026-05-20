# Organizador de Google Drive y Fotos 📂📸

Este proyecto contiene una suite de herramientas en Python diseñadas para descargar, organizar y respaldar tus archivos de Google Drive y Google Fotos de manera automática y ordenada.

## 🚀 Características

- **Organización Automática:** Clasifica archivos por tipo (Documentos, Imágenes, Videos, etc.) y por fecha (Año/Mes).
- **Soporte para Google Takeout:** Procesa descargas masivas de Google Takeout recuperando metadatos de archivos JSON y EXIF.
- **Seguridad:** Manejo de autenticación OAuth2 oficial de Google.
- **Reportes:** Genera un resumen detallado después de cada operación.

## 🛠️ Herramientas Incluidas

1.  **`organizar_drive.py`**: Descarga archivos de Google Drive y los organiza por categoría y año.
2.  **`organizar_fotos.py`**: Descarga la biblioteca de Google Fotos organizada por tipo, año y mes.
3.  **`organizar_takeout.py`**: Organiza localmente los archivos extraídos de un ZIP de Google Takeout.

## 📋 Requisitos Previos

- Python 3.8 o superior.
- Una cuenta de Google con acceso a Drive/Fotos.
- Credenciales de API de Google Cloud (archivo `credentials.json`).

### Instalación de Dependencias

Ejecuta el siguiente comando para instalar las librerías necesarias:

```bash
pip install google-auth google-auth-oauthlib google-auth-httplib2 google-api-python-client requests pillow
```

## ⚙️ Configuración

### 1. Obtener `credentials.json`
1. Ve a [Google Cloud Console](https://console.cloud.google.com/).
2. Crea un proyecto nuevo.
3. Habilita las APIs: **Google Drive API** y **Photos Library API**.
4. En "Credenciales", crea un **ID de cliente de OAuth 2.0** de tipo "Aplicación de escritorio".
5. Descarga el JSON, renómbralo a `credentials.json` y colócalo en la raíz de este proyecto.

### 2. Configuración de Carpetas
Cada script tiene una variable `CARPETA_DESTINO` al inicio que puedes modificar para elegir dónde se guardarán tus archivos.

## 📖 Uso

### Organizar Google Drive
```bash
python organizar_drive.py
```

### Organizar Google Fotos (API)
```bash
python organizar_fotos.py
```

### Organizar Google Takeout (Local)
1. Descomprime tu Takeout en una carpeta.
2. Edita `organizar_takeout.py` y cambia `CARPETA_TAKEOUT` por tu ruta local.
3. Ejecuta:
```bash
python organizar_takeout.py
```

## 🔒 Seguridad
Este repositorio incluye un archivo `.gitignore` para evitar que tus credenciales (`credentials.json`, `token.json`) se suban accidentalmente a la nube. **Nunca compartas tus archivos de token o credenciales.**

---
*Desarrollado con ❤️ para organizar tu vida digital.*
