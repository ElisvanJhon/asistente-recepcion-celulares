# 📘 Guía Maestra Detallada del Proyecto: Asistente de Catalogación por Voz

**Ubicación del proyecto:** `C:\Users\Elisvan\Documents\asistente-de-voz`  
**Entorno virtual Python:** `C:\Users\Elisvan\.gemini\antigravity\scratch\asistente-voz\.venv\Scripts\python.exe`  
**Estado actual:** Sistema operativo completo, responsivo, conectado a **Google Gemini (`gemini-flash-lite-latest`)**, con edición/anulación lógica, historial append-only, tabla ordenada y espejo diario automático en **Google Sheets (`Registros_AAAA-MM-DD`)**.

---

## 1. Visión General y Evolución Completa del Sistema

Este proyecto nació siguiendo la especificación de `MANUAL_OPENCODE.md` para construir un **asistente de catalogación por voz sin síntesis de voz (sin TTS)**, donde el usuario habla o escribe en español, el sistema transcribe el audio, extrae datos estructurados mediante un modelo de lenguaje y los guarda validados en CSV y JSONL.

Resumen cronológico y detallado de todo lo implementado y corregido:

1. **Arquitectura base desacoplada:** Configuración (`config.py`), reconocimiento de voz (`stt.py`), backends de IA (`llm.py`), validación y formularios (`form.py`), persistencia (`storage.py`), interfaz Gradio (`ui.py`), CLI (`app.py`) y 23 pruebas unitarias base (`tests/test_form.py`).
2. **Especialización para taller de celulares (`forms/recepcion_equipos.json`):**
   - Creación del formulario **"Recepción de Equipos y Lista de Espera"**.
   - Restricción de `tipo_equipo` exclusivamente a **`"teléfono celular"`** (opción única y preseleccionada por defecto).
3. **Compatibilidad Windows y PyAV:**
   - Scripts [`iniciar.bat`](iniciar.bat) y [`descargar_modelo.bat`](descargar_modelo.bat) escritos en ASCII puro con `PYTHONUTF8=1`, `PYTHONIOENCODING=utf-8` y `PYTHONUNBUFFERED=1` para evitar errores de offset en `cmd.exe`.
   - Reconfiguración de `sys.stdout` y `sys.stderr` a UTF-8 al inicio de `app.py`.
   - Implementación de `_decode_audio_pyav` en `asistente/stt.py` para decodificar y remuestrear audio a **16 kHz mono `float32`** directamente con `av.open(..., mode="r")`, resolviendo el error `TypeError: open() got an unexpected keyword argument 'metadata_errors'` entre `faster-whisper` y `av 19.0.2`.
4. **Edición, anulación lógica, historial y migración (`storage.py` y `form.py`):**
   - Borrado lógico únicamente (nunca físico): anular exige un motivo obligatorio.
   - Edición siempre por `id`, nunca por número de fila.
   - Escritura atómica del CSV (`tempfile.mkstemp` en `data_dir` + `fsync` + `os.replace`) bajo lock de archivo (`_FileLock` con `*.lock`).
   - Migración automática si existe un CSV antiguo sin columnas de ciclo de vida, creando copia de respaldo `data/<archivo>.bak-AAAAMMDD-HHMMSS`.
   - Historial append-only en `data/<formulario>_historial.jsonl` registrando `creado`, `editado`, `anulado` y `restaurado` con `campos_modificados {antes, despues}`, `motivo` y `snapshot` (conservando siempre el presupuesto anterior).
   - Ordenamiento estricto descendente por `fecha_registro` en `FormStorage.load()` para mostrar siempre lo más reciente arriba.
5. **Espejo unidireccional en Google Sheets con pestañas diarias (`asistente/sheets.py`):**
   - Instalación de `gspread` (`6.2.1`) y `google-auth` (`2.63.1`) en `.venv` y añadido a `requirements.txt`.
   - Conexión por cuenta de servicio (`credentials_sheets.json`, protegido en `.gitignore`).
   - Sincronización `app -> Sheet` (solo lectura para recepción), excluyendo `observaciones` por defecto (claves de desbloqueo), números como números y fechas `AAAA-MM-DD`.
   - **Pestañas diarias automáticas (`SHEET_DAILY_TABS=true`):** Crea automáticamente una pestaña `Registros_AAAA-MM-DD` por cada día; las ediciones y anulaciones de días anteriores se actualizan en la pestaña de su `fecha_registro` original sin duplicarse.
   - Resiliencia: reintentos exponenciales ante `429`/`5xx` y cola de contingencia `data/pendientes_sheet.jsonl` si falla la red (el guardado local nunca falla ni se bloquea).
   - Validación de cabeceras existentes (nunca sobrescribe una hoja ajena con cabeceras distintas).
6. **Multi-LLM con Google Gemini (`asistente/llm.py`):**
   - `GeminiBackend` vía API REST sin dependencias adicionales, con `responseMimeType: "application/json"` y reintentos automáticos ante `429`/`5xx`, configurado con `gemini-flash-lite-latest` (~2.35 s de respuesta).
   - `LocalBackend` (`Qwen/Qwen2.5-1.5B-Instruct`, descargado en caché local), `ApiBackend` (Hugging Face Hub) y `DemoBackend` (reglas locales mejoradas para nombres, teléfonos con espacios, 20+ marcas, modelos y precios, respetando ediciones parciales).
7. **Interfaz UI/UX limpia, ordenada y responsiva (`asistente/ui.py`):**
   - Vista orientada al taller sin textos técnicos internos ni acordeón JSON visible.
   - Selección de fila por `id` corregida (`on_select_row.__annotations__["evt"] = gr.SelectData` para compatibilidad con `from __future__ import annotations` y carga perezosa de Gradio).
   - Modo **EDITANDO registro `<id>`** con edición parcial por voz/texto/manual, **💾 Guardar cambios**, **✖️ Cancelar edición**, confirmación inline para **🚫 Anular**, **♻️ Restaurar** y acordeón **📜 Historial de cambios**.
   - Tabla `#registros` limpia con 11 columnas legibles (`_format_table_data`: `ID`, `Fecha`, `Cliente`, `Teléfono`, `Marca`, `Modelo`, `Falla`, `Prioridad`, `Estado`, `Presupuesto`, `Registro`, y `Motivo anulación` al marcar *Mostrar anulados*).
   - Avisos flotantes (`gr.Info`/`gr.Warning`) al guardar, editar, anular o sincronizar.
   - Diseño responsivo sin desplazamiento horizontal (`overflow-x: hidden`, `min-width: 0`, apilamiento vertical en `<= 1024px` y `<= 640px`).

---

## 2. Estructura Completa del Proyecto

```text
C:\Users\Elisvan\Documents\asistente-de-voz\
├── app.py                          # Punto de entrada CLI, configuración UTF-8 y lanzador Gradio
├── iniciar.bat                     # Lanzador en 1 clic para Windows
├── descargar_modelo.bat            # Descarga previa opcional de Qwen local
├── credentials_sheets.json         # Clave privada de cuenta de servicio Google (ignorada por Git)
├── requirements.txt                # Dependencias (incluye gspread y google-auth)
├── .env                            # Configuración activa (Gemini + Google Sheets diario)
├── .env.example                    # Plantilla de variables de entorno
├── .gitignore                      # Exclusiones (.venv/, __pycache__/, .env, data/, credenciales JSON)
│
├── asistente/
│   ├── __init__.py                 # Marcador del paquete
│   ├── config.py                   # Dataclass Config (STT, LLM, Gemini, Sheets, daily tabs)
│   ├── stt.py                      # SpeechToText (faster-whisper) + _decode_audio_pyav
│   ├── llm.py                      # ChatBackend, LocalBackend, ApiBackend, GeminiBackend, DemoBackend
│   ├── form.py                     # Field, FormSchema, FormExtractor, FormFiller (save, update, annul, restore)
│   ├── storage.py                  # FormStorage (CSV atómico utf-8-sig, lock, migración, historial JSONL)
│   ├── sheets.py                   # SheetsMirror + make_mirror (pestañas diarias, cola pendientes, sync_all)
│   └── ui.py                       # build_ui() en Gradio 6.31.0 (limpia, ordenada y responsiva)
│
├── forms/
│   ├── recepcion_equipos.json      # Formulario activo (solo "teléfono celular")
│   ├── catalogo_productos.json     # Formulario de ejemplo (catálogo general)
│   └── soporte_tecnico.json        # Formulario de ejemplo (soporte técnico)
│
├── data/                           # Datos generados (recepcion_equipos.csv, .jsonl, _historial.jsonl, cola)
├── tests/
│   ├── test_form.py                # 23 pruebas unitarias de formularios y extracción
│   ├── test_storage_lifecycle.py   # 7 pruebas de ciclo de vida, migración y escritura atómica
│   └── test_sheets_mirror.py       # 7 pruebas de espejo en Sheets y pestañas diarias (gspread mockeado)
│
└── Documentación e informes:
    ├── GUIA_MAESTRA.md             # Esta guía maestra detallada
    ├── ESTADO_FUNCIONAL.md         # Resumen de qué funciona y qué no
    ├── SHEETS_SETUP.md             # Guía de configuración de Google Cloud + Google Sheets
    ├── README.md                   # Documentación general del repositorio
    ├── DECISIONES.md               # Registro de decisiones técnicas
    ├── LLM_SETUP.md                # Guía para Qwen local / Hugging Face API
    ├── INFORME_SISTEMA.md / .html / .doc
    ├── ARQUITECTURA_SISTEMA.doc
    └── MANUAL_OPENCODE.md
```

---

## 3. Detalle Técnico por Módulo

### 3.1. Configuración y Arranque (`asistente/config.py`, `app.py`, `iniciar.bat`)
- **`Config`:** Lee `.env` y expone:
  - STT: `language="es"`, `whisper_model="small"`, `whisper_device="auto"`, `whisper_compute_type="default"`.
  - LLM: `llm_backend`, `llm_model`, `hf_token`, `gemini_api_key`, `gemini_model="gemini-flash-lite-latest"`, `max_new_tokens=300`.
  - Formularios y datos: `form_path`, `data_dir="data"`, `host="127.0.0.1"`, `port=7860`.
  - Espejo Sheets: `storage_mirror="none"`, `google_credentials_path`, `sheet_id`, `sheet_exclude_fields=["observaciones"]`, `sheet_daily_tabs=False`.
- **`app.py`:** Valida el esquema JSON antes de cargar modelos, conecta `make_mirror(cfg)` en `FormStorage`, soporta `--show-prompt` y `--llm-backend {local,api,demo,gemini}`, y lanza Gradio con `queue(default_concurrency_limit=1)`.

### 3.2. Reconocimiento de Voz (`asistente/stt.py`)
- **`_decode_audio_pyav(audio_path, sampling_rate=16000)`:** Abre cualquier archivo grabado/subido (`webm`, `wav`, `mp3`, etc.) con `av.open(audio_path, mode="r")` (evitando `metadata_errors`), remuestrea a mono `s16` a `16000` Hz con `AudioResampler` y devuelve un arreglo `float32` normalizado.
- **`SpeechToText`:** Carga `faster_whisper.WhisperModel` perezosamente (`cuda`/`float16` si hay GPU o `cpu`/`int8` en CPU) y transcribe con `beam_size=5`, `vad_filter=True` y `condition_on_previous_text=False`.

### 3.3. Extracción con IA (`asistente/llm.py`)
- **`GeminiBackend`:** Invoca `https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent` con `systemInstruction`, `temperature`, `maxOutputTokens` y `responseMimeType: "application/json"`, más 3 intentos con backoff exponencial ante `429`/`5xx`.
- **`LocalBackend`:** Carga `Qwen/Qwen2.5-1.5B-Instruct` con `transformers` y PyTorch (en CPU sin GPU demora ~1–2+ min).
- **`ApiBackend`:** Usa `huggingface_hub.InferenceClient.chat_completion` (requiere `HF_TOKEN`).
- **`DemoBackend`:** Extractor por reglas y regex para pruebas sin red; detecta contexto parcial (`has_current`) para no sobrescribir campos en ediciones.

### 3.4. Validación y Ciclo de Vida (`asistente/form.py`, `asistente/storage.py`)
- **`form.py`:** No importa Gradio ni librerías de audio. Incluye `normalize`, `parse_number`, `parse_json_object`, `Field.coerce`, `FormSchema`, `FormExtractor` y `FormFiller` (`process`, `save`, `update`, `annul`, `restore`, `clean`, `missing`).
- **`storage.py`:**
  - Columnas de ciclo de vida en CSV: `estado_registro`, `fecha_modificacion`, `fecha_anulacion`, `motivo_anulacion`.
  - `_atomic_write_csv` + `_FileLock` protegen contra truncamiento o concurrencia.
  - `_read_all_dicts_unlocked` migra CSV antiguos creando respaldo `.bak-AAAAMMDD-HHMMSS`.
  - `load(schema, incluir_anulados=False)` ordena estrictamente por `fecha_registro` descendente.
  - `_append_history` escribe eventos JSON en `data/<formulario>_historial.jsonl`.

### 3.5. Espejo en Google Sheets (`asistente/sheets.py`)
- **`SheetsMirror`:**
  - Importa `gspread` y `google.oauth2.service_account` de forma perezosa (si `STORAGE_MIRROR=none`, nunca se importan).
  - `tab_name_for_record(record)`: devuelve `"Registros"` si `daily_tabs=False` o `"Registros_AAAA-MM-DD"` según `fecha_registro` si `daily_tabs=True`.
  - `_get_or_create_worksheet`: crea la pestaña si no existe y valida cabeceras si ya existe (nunca sobrescribe pestañas con cabeceras distintas).
  - `upsert_record`: drena primero `pendientes_sheet.jsonl` y hace upsert por `id` (inserta nuevos en fila 2 para mantener orden más reciente arriba; actualiza existentes en su fila). Ante error, encola en `pendientes_sheet.jsonl` sin afectar al guardado local.
  - `sync_all`: reconstruye todas las pestañas diarias desde el CSV local y limpia la cola.

### 3.6. Interfaz Gráfica (`asistente/ui.py`)
- **Tabla `_format_table_data`:** Muestra 11 columnas limpias (`ID`, `Fecha`, `Cliente`, `Teléfono`, `Marca`, `Modelo`, `Falla`, `Prioridad`, `Estado`, `Presupuesto`, `Registro`, más `Motivo anulación` cuando se marca *Mostrar anulados*).
- **Flujo de edición/anulación/restauración:** Clic en fila → `on_select_row` carga el registro por `id` en modo `EDITANDO registro <id>` → edición parcial por voz/texto o manual → **💾 Guardar cambios** / **✖️ Cancelar edición** / **🚫 Anular** (con confirmación y motivo obligatorio) / **♻️ Restaurar** / **📜 Historial de cambios**.
- **Notificaciones y responsividad:** `gr.Info` / `gr.Warning` en operaciones críticas y CSS con `overflow-x: hidden`, `min-width: 0` y apilamiento en `<= 1024px` y `<= 640px`.

---

## 4. Formulario Activo: Recepción de Celulares (`forms/recepcion_equipos.json`)

| Campo | Tipo | Obligatorio | Valores / Detalle |
|---|---|:---:|---|
| `cliente_nombre` | `string` | Sí | Nombre y apellido del cliente |
| `cliente_telefono` | `phone` | Sí | Teléfono o WhatsApp (mín. 6 dígitos) |
| `tipo_equipo` | `enum` | Sí | Única opción: `"teléfono celular"` (por defecto) |
| `marca` | `string` | Sí | Apple, Samsung, Xiaomi, Motorola, Honor, Huawei, Realme, etc. |
| `modelo` | `string` | No | Modelo específico o Nro. de serie (ej. `iPhone 13 Pro Max`) |
| `falla_reportada` | `text` | Sí | Daño o síntoma indicado |
| `estado_fisico` | `enum` | No | `bueno`, `rayado`, `golpeado / roto`, `incompleto`, `mojado / sulfatado`, `desarmado` |
| `accesorios` | `string` | No | Cargador, funda, cable, etc. |
| `prioridad` | `enum` | Sí | `normal` (defecto), `alta`, `urgente` |
| `estado_atencion` | `enum` | Sí | `en espera` (defecto), `en revisión`, `esperando repuesto`, `reparado`, `entregado` |
| `presupuesto_estimado` | `number` | No | Costo estimado o adelanto |
| `fecha_ingreso` | `date` | No | Fecha en formato `AAAA-MM-DD` |
| `observaciones` | `text` | No | Notas técnicas o claves de desbloqueo (excluida del Sheet por defecto) |

---

## 5. Configuración Activa (`.env`) y Dónde Ver los Datos

### Variables clave en `.env`
```dotenv
LLM_BACKEND=gemini
GEMINI_MODEL=gemini-flash-lite-latest
FORM_PATH=forms/recepcion_equipos.json
STORAGE_MIRROR=sheets
GOOGLE_CREDENTIALS_PATH=C:\Users\Elisvan\Documents\asistente-de-voz\credentials_sheets.json
SHEET_ID=1BJ7kXB0D8BQd9EDFmtWCVTyJ4iDt5CZ49bn9LSakLZ4
SHEET_EXCLUDE_FIELDS=observaciones
SHEET_DAILY_TABS=true
```
*(Nota de seguridad: rota `GEMINI_API_KEY` y la clave de `credentials_sheets.json` si las compartiste durante pruebas).*

### Archivos de datos locales (`C:\Users\Elisvan\Documents\asistente-de-voz\data\`)
- **`recepcion_equipos.csv`:** Archivo maestro compatible con **Microsoft Excel** (`UTF-8 con BOM`).
- **`recepcion_equipos.jsonl`:** Copia de creaciones con transcripción de voz.
- **`recepcion_equipos_historial.jsonl`:** Auditoría completa (`creado`, `editado`, `anulado`, `restaurado`).
- **`pendientes_sheet.jsonl`:** Cola temporal si falla la conexión con Google Sheets.

---

## 6. Alcance y Verificación

### Qué SÍ hace
- Transcripción local con Whisper, extracción con Gemini / Qwen / HF API / Demo, edición por `id`, anulación lógica con motivo, restauración, historial, CSV para Excel y espejo diario en Google Sheets (solo lectura para recepción).
- **37 pruebas unitarias en verde** (`python -m pytest -q`) cubriendo formularios, ciclo de vida, atomicidad, migración, espejo y pestañas diarias.

### Qué NO hace (fuera de alcance)
- No tiene síntesis de voz (TTS), no es un chatbot conversacional, no emite boletas/facturas ni procesa cobros, no envía mensajes automáticos por WhatsApp/SMS y no usa base de datos SQL ni login de usuarios.

### Comandos útiles
```powershell
# Arrancar aplicación
.\iniciar.bat

# Ejecutar los 37 tests unitarios
& "C:\Users\Elisvan\.gemini\antigravity\scratch\asistente-voz\.venv\Scripts\python.exe" -m pytest -q

# Ver prompt generado sin cargar modelos
& "C:\Users\Elisvan\.gemini\antigravity\scratch\asistente-voz\.venv\Scripts\python.exe" -X utf8 app.py --show-prompt
```

---

## 7. Comparativa de Backends LLM (¿Solo Funciona con Gemini?)

**No.** El sistema no depende exclusivamente de la API key de Gemini. El parámetro `LLM_BACKEND` en `.env` (o `--llm-backend` en consola) permite elegir entre **4 backends intercambiables**:

| Backend | ¿Requiere API Key? | ¿Requiere Internet? | Ventajas y limitaciones en este equipo |
|---|---|---|---|
| **`gemini`** *(activo en `.env`)* | **Sí** (`GEMINI_API_KEY`) | Sí | Usa `gemini-flash-lite-latest`. Responde en ~2.35 s con alta precisión en español y números hablados. |
| **`local`** | **No** | Solo la 1.ª descarga | Usa `Qwen/Qwen2.5-1.5B-Instruct` ya cacheado en disco. 100% offline, pero al no tener GPU NVIDIA (`CUDA: False`), en CPU (`float32`) demora ~1–2+ min por consulta. |
| **`api`** | **Sí** (`HF_TOKEN`) | Sí | Usa la nube de Hugging Face (`InferenceClient`). Rápido, dentro de su cuota gratuita mensual. |
| **`demo`** | **No** | **No** | Reglas y regex locales (sin IA real). Respuesta instantánea, pero menos flexible ante frases muy libres o números dichos en palabras. |

---

## 8. Registro de Fallos Encontrados y Soluciones Aplicadas

Durante la construcción, pruebas en Windows y actualizaciones del sistema surgieron los siguientes fallos reales, todos resueltos:

1. **Error en `iniciar.bat` con emojis y `chcp 65001` (`cmd.exe`):**
   - *Fallo:* Al incluir emojis y UTF-8 en el `.bat`, Windows desplazaba la lectura de comandos, no encontraba el `.venv` y ejecutaba el Python global sin `gradio` (`ModuleNotFoundError: No module named 'gradio'`).
   - *Solución:* Reescritura de `iniciar.bat` (y creación de `descargar_modelo.bat`) en ASCII puro con `PYTHONUTF8=1`, `PYTHONIOENCODING=utf-8` y ruta directa al `.venv`.

2. **`UnicodeEncodeError` en consola Windows (`cp1252`):**
   - *Fallo:* Al imprimir caracteres como `✅` o `💾` en consola Windows sin UTF-8 se producía `charmap codec can't encode character`.
   - *Solución:* Reconfiguración explícita de `sys.stdout` y `sys.stderr` a UTF-8 al inicio de `app.py`.

3. **Incompatibilidad de `faster-whisper` con `PyAV` (`av 19.0.2`):**
   - *Fallo:* Al transcribir audio en `stt.py`, `faster_whisper.audio.decode_audio` fallaba con `TypeError: open() got an unexpected keyword argument 'metadata_errors'`.
   - *Solución:* Se implementó `_decode_audio_pyav` en `asistente/stt.py`, que abre el audio con `av.open(..., mode="r")`, remuestrea a 16 kHz mono `float32` y entrega el arreglo directamente a `model.transcribe`.

4. **Extracción incompleta y pérdida de campos en `DemoBackend`:**
   - *Fallo:* En modo `demo`, frases naturales como *"Juan Perez trajo..."*, *"...de Maria Lopez"*, *"iPhone 13"* en modelo, *"precio 180"* o marcas como Honor/Huawei no se extraían (bloqueando el guardado por campos obligatorios faltantes), y las ediciones parciales sobrescribían `prioridad` o `estado_atencion`.
   - *Solución:* Se ampliaron las reglas de nombres, teléfonos con espacios, 20+ marcas, modelos y precios, y se añadió detección de contexto previo (`has_current`) para respetar campos ya cargados.

5. **Lentitud de `LocalBackend` (`Qwen2.5-1.5B-Instruct`) en CPU:**
   - *Fallo:* Aunque el modelo se descargó correctamente y carga en ~9.5 s, al ejecutarse en CPU sin GPU NVIDIA (`float32`), cada consulta demoraba más de 1–2 minutos.
   - *Solución:* Se integró `GeminiBackend` vía API REST sin dependencias adicionales para obtener respuestas en ~2 s.

6. **Errores `404` y `503` al configurar modelos de Gemini:**
   - *Fallo:* `gemini-2.5-flash` devolvió `404` (retirado para cuentas nuevas), `gemini-3.8-flash-lite` devolvió `404` (no encontrado en `v1beta`), y `gemini-3.8-flash` devolvió `503 UNAVAILABLE` temporal por alta demanda.
   - *Solución:* Se consultó `ListModels` con la clave activa, se seleccionó `gemini-flash-lite-latest` (probado en vivo en 2.35 s) y se añadieron reintentos automáticos con espera exponencial ante `429`/`5xx`.

7. **`AttributeError: 'NoneType' object has no attribute 'index'` al seleccionar fila en Gradio:**
   - *Fallo:* Al hacer clic en una fila de la tabla `#registros`, `on_select_row` recibía `evt = None` porque `from __future__ import annotations` + `import gradio as gr` dentro de `build_ui()` impedía resolver la anotación `'gr.SelectData'`.
   - *Solución:* Se asignó `on_select_row.__annotations__["evt"] = gr.SelectData` y se añadió guarda defensiva para `evt is None`.

8. **Tabla `#registros` desordenada y desplazamiento horizontal en la vista:**
   - *Fallo:* Mostrar 19 columnas técnicas crudas comprimidas con CSS `#registros table` y `overflow-x` deformaba la tabla, desalineaba cabeceras y movía la página lateralmente.
   - *Solución:* Ordenamiento estricto descendente por `fecha_registro` en `FormStorage.load()`, tabla formateada de 11 columnas legibles (`_format_table_data` en `ui.py`), eliminación de CSS conflictivo sobre `#registros table`, `overflow-x: hidden` global y breakpoints responsivos (`1024px` y `640px`).

9. **Error `403: The caller does not have permission` en Google Sheets:**
   - *Fallo:* Al probar la conexión antes de dar permisos al correo de la cuenta de servicio, Google rechazó la escritura con `403`.
   - *Solución:* Se compartió el documento con `asistente-taller@asistente-taller-515915.iam.gserviceaccount.com` como **Editor**, se instalaron `gspread` y `google-auth`, y se validó la creación y sincronización de `Registros` y `Registros_2026-11-26`.

---

## 9. Configuración de Google Cloud y Google Sheets (Paso a Paso)

*(Resumen integrado de [`SHEETS_SETUP.md`](SHEETS_SETUP.md) para tener todo en esta guía).*

1. **Dependencias en `.venv`:** Instalar `gspread` y `google-auth` (incluidos en `requirements.txt`).
2. **Proyecto y API en Google Cloud Console:**
   - Crear un proyecto en [Google Cloud Console](https://console.cloud.google.com/) (ej. `asistente-taller`).
   - Ir a **APIs y servicios → Biblioteca**, buscar **Google Sheets API** y pulsar **Habilitar**.
3. **Cuenta de Servicio y clave JSON:**
   - Ir a **APIs y servicios → Credenciales → Crear credenciales → Cuenta de servicio**.
   - Entrar a la cuenta creada → **Claves → Agregar clave → Crear clave nueva → JSON**.
   - Guardar el archivo como `credentials_sheets.json` en la raíz del proyecto *(excluido por `.gitignore` para no subirlo al repositorio)*.
4. **Permisos en el Google Sheet:**
   - Abrir la hoja de cálculo en Google Sheets y pulsar **Compartir**:
     - Agregar el correo de la cuenta de servicio (`client_email` dentro del JSON, ej. `asistente-taller@asistente-taller-515915.iam.gserviceaccount.com`) con rol **Editor**.
     - Agregar el correo de la recepcionista con rol **Lector** (**nunca Editor**, ya que es un espejo unidireccional `app -> Sheet`).
5. **Variables en `.env`:**
   - Copiar el `SHEET_ID` de la URL (`https://docs.google.com/spreadsheets/d/<SHEET_ID>/edit`) y configurar:
     ```dotenv
     STORAGE_MIRROR=sheets
     GOOGLE_CREDENTIALS_PATH=C:\Users\Elisvan\Documents\asistente-de-voz\credentials_sheets.json
     SHEET_ID=1BJ7kXB0D8BQd9EDFmtWCVTyJ4iDt5CZ49bn9LSakLZ4
     SHEET_EXCLUDE_FIELDS=observaciones
     SHEET_DAILY_TABS=true
     ```
6. **Funcionamiento diario:**
   - Con `SHEET_DAILY_TABS=true`, el sistema crea automáticamente `Registros_AAAA-MM-DD` cada día, excluye `observaciones`, mantiene los anulados visibles como `anulado`, y ante cortes de red guarda en `data/pendientes_sheet.jsonl` para reintentar en el siguiente guardado (o reconstruir todo con **🔄 Sincronizar con Google Sheets**).
