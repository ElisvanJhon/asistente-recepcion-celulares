# 📋 Estado Funcional del Sistema: Qué Funciona y Qué No

**Proyecto:** Asistente de Catalogación por Voz — Taller de Celulares  
**Ruta:** `C:\Users\Elisvan\Documents\asistente-de-voz`  
**Configuración activa en `.env`:** `LLM_BACKEND=gemini`, `GEMINI_MODEL=gemini-flash-lite-latest`, `FORM_PATH=forms/recepcion_equipos.json`, `STORAGE_MIRROR=none`

---

## 1. ✅ Lo que SÍ está funcionando

### 1.1. Arranque y Entorno en Windows
- **`iniciar.bat` y `app.py`:** Arrancan el servidor Gradio en `http://127.0.0.1:7860` sin errores de consola UTF-8 en Windows (`PYTHONUTF8=1`).
- **Comandos CLI:** `app.py --help` y `app.py --show-prompt` funcionan al instante sin cargar modelos pesados.

### 1.2. Transcripción de Voz (STT)
- **`asistente/stt.py` (`faster-whisper` + `_decode_audio_pyav`):** Decodifica y remuestrea audio a 16 kHz mono `float32` con PyAV evitando el error de `metadata_errors` en `av 19.0.2`.

### 1.3. Extracción con Inteligencia Artificial (LLM)
- **Google Gemini (`LLM_BACKEND=gemini`, activo en `.env`):** Probado en vivo con `gemini-flash-lite-latest` (~2.35 s de respuesta), extrayendo correctamente cliente, teléfono, marca, modelo de celular, falla y presupuesto incluso con números hablados (*"ciento ochenta soles"* → `180`).
- **Modo Demo (`--llm-backend demo`):** Funciona instantáneamente sin internet ni API keys con reglas adaptadas a celulares, marcas, modelos, precios y ediciones parciales.
- **Qwen Local (`--llm-backend local`):** `Qwen/Qwen2.5-1.5B-Instruct` ya está descargado en la caché local y carga desde disco en ~9.5 s.

### 1.4. Validación, Edición, Anulación e Historial
- **Validación (`asistente/form.py`):** Coerción estricta de tipos (`Field.coerce`, `parse_number`, `parse_json_object`) y validación de campos obligatorios (`*`) en [`forms/recepcion_equipos.json`](forms/recepcion_equipos.json) (solo `"teléfono celular"`).
- **Ciclo de vida (`asistente/storage.py`):**
  - Guardado atómico (`tempfile` + `os.replace`) con lock de archivo (`*.lock`) en `data/recepcion_equipos.csv` (`utf-8-sig`, compatible con Excel) y `data/recepcion_equipos.jsonl`.
  - Edición siempre por `id` (si no hay cambios reales no escribe), anulación lógica con motivo obligatorio, restauración, migración automática con respaldo `.bak-AAAAMMDD-HHMMSS` e historial append-only en `data/recepcion_equipos_historial.jsonl`.

### 1.5. Interfaz Gráfica (`asistente/ui.py`)
- Vista limpia sin textos técnicos internos, con diseño **responsivo** (`overflow-x: hidden`, apilamiento vertical en `<= 1024px` y `<= 640px`).
- Selección de filas por `id` en la tabla inferior (`gr.SelectData` corregido), modo **EDITANDO registro `<id>`**, cambios parciales por voz/texto, panel inline de confirmación para anular, botón restaurar, checkbox **Mostrar anulados**, acordeón **📜 Historial de cambios** y avisos flotantes (`gr.Info`/`gr.Warning`).

### 1.6. Pruebas Automatizadas (`pytest`)
- **36 tests pasando en verde (`36 passed`):**
  - 23 tests de formularios, coerción y extracción (`tests/test_form.py`).
  - 7 tests de edición, anulación, restauración, migración y escritura atómica (`tests/test_storage_lifecycle.py`).
  - 6 tests del espejo de Google Sheets con `gspread` mockeado (`tests/test_sheets_mirror.py`).

---

## 2. ❌ Lo que NO está funcionando todavía / Pendiente / Fuera de Alcance

### 2.1. Espejo real con Google Sheets (desactivado y sin librerías instaladas en `.venv`)
- El módulo `asistente/sheets.py` y sus 6 tests mockeados funcionan en pruebas, **pero la conexión real con Google Sheets NO está activa todavía** porque:
  1. En `.env` está `STORAGE_MIRROR=none` (sin `GOOGLE_CREDENTIALS_PATH` ni `SHEET_ID`).
  2. Las librerías `gspread` y `google-auth` están añadidas en `requirements.txt`, pero **aún no se han instalado en el `.venv`** (por lo que al activar `STORAGE_MIRROR=sheets` o pulsar **🔄 Sincronizar con Google Sheets** mientras esté en `none`, solo mostrará el aviso informativo de que está desactivado, y si se activa sin instalar `gspread` fallará hasta instalarlas).

### 2.2. Rendimiento / Disponibilidad de otros modos LLM
- **Qwen local en CPU (`LLM_BACKEND=local`):** Funciona, pero al no haber GPU NVIDIA (`CUDA: False`) tarda más de 1–2 minutos por cada consulta en CPU (`float32`), por lo que no es práctico para atención rápida en mostrador.
- **Hugging Face API (`LLM_BACKEND=api`):** No está configurado (`HF_TOKEN=` vacío en `.env`).
- **Modelo `gemini-3.8-flash`:** Al probarlo devolvió error temporal `503 Service Unavailable` por alta demanda (por eso se dejó `gemini-flash-lite-latest`).

### 2.3. Seguridad pendiente de la clave Gemini
- La clave `GEMINI_API_KEY` actual fue compartida en el historial del chat durante la configuración; se recomienda generar una nueva en Google AI Studio y reemplazarla en `.env`.

### 2.4. Funcionalidades fuera del alcance del proyecto (no implementadas)
- **No tiene síntesis de voz (TTS):** El asistente no habla.
- **No es un chatbot conversacional:** Solo extrae datos para el formulario.
- **No emite facturación electrónica, boletas ni procesa pagos.**
- **No envía mensajes automáticos** por WhatsApp, SMS o correo.
- **No usa base de datos SQL cliente-servidor** ni tiene login/roles de usuario.
