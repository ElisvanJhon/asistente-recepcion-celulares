# Registro de Decisiones de Diseño y Arquitectura (DECISIONES.md)

Este documento registra las decisiones técnicas tomadas durante el desarrollo del **Asistente de Catalogación por Voz**, complementando la especificación de `MANUAL_OPENCODE.md`.

---

### 1. Componentes de entrada numérica en Gradio (`gr.Textbox` vs `gr.Number`)
* **Decisión:** Se utiliza `gr.Textbox(placeholder="número")` para los campos de tipo `integer` y `number` en lugar de `gr.Number`.
* **Razón:** `gr.Number` asigna `0` por defecto cuando el usuario no ha ingresado ningún valor, lo que provocaría que campos obligatorios (como `precio`) parezcan completados indebidamente y se guarden con valor 0. `gr.Textbox` permite detectar con precisión si el campo está vacío y aplicar la función `parse_number` con soporte para múltiples formatos y monedas (p. ej. "1.500,50", "$ 1,299.99", "12,5 €").

---

### 2. Soporte de backend `demo` para prototipado y presentaciones inmediatas
* **Decisión:** Además de los backends requeridos `local` (`transformers` con `Qwen/Qwen2.5-1.5B-Instruct`) y `api` (`huggingface_hub.InferenceClient`), se agregó un backend `demo`.
* **Razón:** Permite presentar y demostrar la aplicación de forma inmediata y 100% fiable en cualquier máquina, sin necesidad de descargar modelos pesados de varios gigabytes ni depender de claves API o conexión a internet inestable. Si se configura `local` o `api`, la aplicación usa los modelos de Hugging Face tal como especifica el manual.

---

### 3. Persistencia en CSV con BOM (`utf-8-sig`)
* **Decisión:** Los archivos CSV en `data/<id_formulario>.csv` se escriben con codificación `utf-8-sig`.
* **Razón:** Garantiza que programas como Microsoft Excel en Windows abran automáticamente los datos con tildes, símbolos de moneda (€, $) y caracteres especiales en español sin requerir configuración manual de codificación.

---

### 4. Disposición en cuadrícula de dos columnas en la interfaz
* **Decisión:** Los campos del formulario en la columna derecha de Gradio se organizan en pares (dos por fila).
* **Razón:** Mejora significativamente la ergonomía visual en formularios con muchos campos (como `catalogo_productos`), evitando scroll excesivo y manteniendo todos los controles a la vista junto al grabador de audio.

---

### 5. Carga perezosa (*lazy loading*) de librerías pesadas
* **Decisión:** Librerías como `torch`, `transformers`, `faster_whisper`, `gradio` y `gspread`/`google-auth` se importan únicamente dentro de las funciones o constructores correspondientes.
* **Razón:** Permite que comandos como `python app.py --help` o `python app.py --show-prompt` y los tests unitarios (`pytest`) respondan de forma instantánea sin gastar memoria innecesaria, y garantiza que con `STORAGE_MIRROR=none` nunca se importe `gspread`.

---

### 6. Edición, anulación lógica e historial en JSONL
* **Decisión:** El CSV local (`data/<id>.csv`) incorpora las columnas `estado_registro`, `fecha_modificacion`, `fecha_anulacion` y `motivo_anulacion`, se reescribe de forma atómica (`tempfile` + `os.replace`) bajo lock de archivo (`*.lock`) y migra CSV antiguos creando respaldo `.bak-AAAAMMDD-HHMMSS`. El historial detallado queda append-only en `data/<id>_historial.jsonl`.
* **Razón:** Evita borrados físicos irreversibles, conserva el valor anterior de `presupuesto_estimado` y los cambios de diagnóstico (`antes`/`despues`), y protege el CSV ante cortes durante la escritura.

---

### 7. Espejo unidireccional en Google Sheets (`asistente/sheets.py`)
* **Decisión:** La sincronización hacia Google Sheets se encapsula en `SheetsMirror` (conectado opcionalmente a `FormStorage`) con cola local `data/pendientes_sheet.jsonl` y exclusión por defecto del campo `observaciones`.
* **Razón:** El guardado local nunca falla ni se bloquea si Google no responde; los cambios pendientes se reintentan en el siguiente guardado o con el botón **Sincronizar con Google Sheets**, y las claves de desbloqueo en `observaciones` no salen a la hoja compartida.
