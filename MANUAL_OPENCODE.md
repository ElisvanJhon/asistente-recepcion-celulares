# Manual de construcción: asistente de catalogación por voz con LLM de Hugging Face

> **Para el agente (OpenCode):** este documento es la especificación completa del proyecto. Constrúyelo **fase a fase y en orden**. No pases a la siguiente fase hasta que se cumplan los criterios de aceptación de la actual y sus tests estén en verde. Si algo no está especificado, elige la opción más simple y anótala en `DECISIONES.md`. Todo el texto visible para el usuario (interfaz, mensajes, prompts, README) debe estar en **español**.

---

## 0. Objetivo

Construir en Python una aplicación con **interfaz gráfica** en la que el usuario:

1. Pulsa un **botón para grabar** su voz y describe un producto (o lo que defina el formulario).
2. La voz se **transcribe** a texto con Whisper.
3. Un **LLM de Hugging Face** interpreta el texto y **cataloga los datos** en los campos de un **formulario predefinido en JSON** (nombre, categoría, marca, precio, moneda, estado, cantidad, ubicación…). El LLM no conversa: es un extractor de información estructurada.
4. Los datos se **validan** según su tipo y se muestran en campos **editables**. Se indica qué se ha catalogado, qué valores no son válidos y qué campos obligatorios faltan.
5. El usuario puede grabar de nuevo para **añadir o corregir** datos, o editar a mano.
6. Al pulsar **Guardar**, se valida todo y el registro se añade a CSV y JSONL. Una tabla muestra los registros guardados.

**El asistente NO habla.** No hay síntesis de voz (TTS); toda la respuesta es visual.

### Ejemplo de uso esperado

| Acción | Resultado en la interfaz |
|---|---|
| Graba: *"Tengo un iPhone 13 de 128 gigas usado, lo vendo a 450 dólares"* | Nombre = iPhone 13 128 GB, Categoría = telefonía, Marca = Apple, Precio = 450, Moneda = USD, Estado = usado. Estado: "✅ Catalogado: Nombre, Categoría, Marca, Precio, Moneda, Estado. Formulario completo: revisa y pulsa Guardar." |
| Graba: *"hay tres en el almacén B, la pantalla tiene un arañazo y trae cargador"* | Cantidad = 3, Ubicación = Almacén B, Descripción = "Pantalla con un arañazo, incluye cargador". El resto se mantiene. |
| Pulsa **Guardar** | "💾 Guardado con id 9557e95cf85d." Los campos se vacían y aparece una fila nueva en la tabla y en `data/catalogo_productos.csv`. |
| Pulsa **Guardar** con el formulario vacío | "No se ha guardado. Faltan campos obligatorios: Nombre, Categoría, Precio, Estado." |

---

## 1. Requisitos y decisiones técnicas fijas

| Aspecto | Decisión |
|---|---|
| Lenguaje | Python ≥ 3.10, con *type hints* y `from __future__ import annotations` |
| Interfaz gráfica | **Gradio ≥ 5** (aplicación web local que se abre en el navegador) |
| Grabación | Componente `gr.Audio(sources=["microphone", "upload"], type="filepath")` |
| STT | `faster-whisper`, modelo `small`; `int8` en CPU y `float16` en GPU |
| LLM local | `transformers` (`AutoModelForCausalLM`), por defecto `Qwen/Qwen2.5-1.5B-Instruct` |
| LLM remoto | `huggingface_hub.InferenceClient.chat_completion` (requiere `HF_TOKEN`) |
| TTS | **Ninguno** |
| Configuración | Variables de entorno + `.env` (`python-dotenv`, opcional) |
| Persistencia | `data/<id_formulario>.csv` (UTF-8 con BOM) + `data/<id_formulario>.jsonl` |
| Tests | `pytest`. **Ningún test puede descargar modelos ni usar micrófono** (usar LLM simulado) |

`requirements.txt`:

```
torch>=2.2
transformers>=4.56
accelerate>=0.33
huggingface_hub>=0.25
faster-whisper>=1.0.3
gradio>=5.0
numpy>=1.26
python-dotenv>=1.0
pytest>=8
```

> En `transformers` ≥ 4.56 el parámetro de precisión es `dtype=` (no `torch_dtype=`).

Dependencia del sistema en Linux: `ffmpeg`.

---

## 2. Estructura del proyecto

```
asistente-voz/
├── app.py                     # CLI: carga modelos y lanza la interfaz
├── asistente/
│   ├── __init__.py
│   ├── config.py              # dataclass Config leída del entorno
│   ├── stt.py                 # SpeechToText (faster-whisper)
│   ├── llm.py                 # LocalBackend, ApiBackend, make_backend()
│   ├── form.py                # Field, FormSchema, parse_number, parse_json_object, FormExtractor, FormFiller
│   ├── storage.py             # FormStorage (CSV + JSONL, guardar y leer)
│   └── ui.py                  # build_ui() con Gradio
├── forms/
│   ├── catalogo_productos.json   # formulario por defecto
│   └── soporte_tecnico.json      # segundo ejemplo (otro dominio)
├── data/                      # se crea en ejecución (en .gitignore)
├── tests/
│   └── test_form.py
├── requirements.txt
├── .env.example
├── .gitignore                 # .venv/ __pycache__/ .env data/ .pytest_cache/
└── README.md
```

**Reglas de arquitectura:**
- Los *imports* pesados (`torch`, `transformers`, `faster_whisper`, `gradio`) se hacen **dentro** de constructores o funciones, nunca a nivel de módulo. Así `python app.py --help` es instantáneo y los tests no necesitan esas librerías.
- `form.py` y `storage.py` **no importan Gradio ni audio**. La interfaz solo llama a `FormFiller`.

---

## 3. Plan de implementación por fases

### Fase 1: Configuración (`asistente/config.py`, `.env.example`)

`@dataclass Config` con `field(default_factory=...)` que lee las variables de entorno. Llama a `load_dotenv()` dentro de un `try/except ImportError`.

| Atributo | Variable | Defecto |
|---|---|---|
| `language` | `ASSISTANT_LANGUAGE` | `es` |
| `whisper_model` | `WHISPER_MODEL` | `small` |
| `whisper_device` | `WHISPER_DEVICE` | `auto` (`auto`/`cpu`/`cuda`) |
| `whisper_compute_type` | `WHISPER_COMPUTE_TYPE` | `default` |
| `llm_backend` | `LLM_BACKEND` | `local` (`local`/`api`) |
| `llm_model` | `LLM_MODEL` | `Qwen/Qwen2.5-1.5B-Instruct` |
| `hf_token` | `HF_TOKEN` | `None` (si la cadena está vacía, también `None`) |
| `max_new_tokens` | `MAX_NEW_TOKENS` | `300` |
| `form_path` | `FORM_PATH` | `forms/catalogo_productos.json` |
| `data_dir` | `DATA_DIR` | `data` |
| `host` | `HOST` | `127.0.0.1` |
| `port` | `PORT` | `7860` |

`.env.example` lista todas las variables con comentarios. **Nunca** escribas un token real en el repositorio.

**Aceptación:** `python -c "from asistente.config import Config; print(Config())"` funciona sin `.env`.

---

### Fase 2: STT (`asistente/stt.py`)

`class SpeechToText(cfg)`:
- Si el dispositivo es `auto`, usa `cuda` cuando `torch.cuda.is_available()` y `cpu` en caso contrario (también `cpu` si torch no está instalado).
- `compute_type`: con `default`, `float16` en GPU e `int8` en CPU.
- `transcribe(audio_path: str) -> str`: devuelve `""` si la ruta está vacía. Si no, llama a `model.transcribe(audio_path, language=cfg.language, beam_size=5, vad_filter=True, condition_on_previous_text=False)` y une los textos de los segmentos. faster-whisper decodifica cualquier formato (webm/wav/mp3) con PyAV y lo remuestrea a 16 kHz, así que no hace falta convertir el audio.

---

### Fase 3: LLM (`asistente/llm.py`)

`Protocol ChatBackend`:

```python
def generate(self, messages: list[dict[str, str]], temperature: float = 0.0,
             max_new_tokens: int | None = None) -> str: ...
```

1. `LocalBackend(cfg)`:
   - `AutoTokenizer.from_pretrained(model, token=hf_token)` y `AutoModelForCausalLM.from_pretrained(model, token=..., dtype=float16 si hay CUDA si no float32, device_map="auto" si hay CUDA si no None)`, seguido de `.eval()`.
   - `generate`: `tokenizer.apply_chat_template(messages, add_generation_prompt=True, return_tensors="pt", return_dict=True).to(model.device)`. Dentro de `torch.inference_mode()` llama a `model.generate(**inputs, max_new_tokens=..., do_sample=temperature > 0, temperature=... o None, top_p=0.9 o None, top_k=None, pad_token_id=pad or eos)`.
   - Decodifica **solo los tokens nuevos** (`out[0, input_len:]`) con `skip_special_tokens=True`.
2. `ApiBackend(cfg)`: si falta `HF_TOKEN`, lanza `RuntimeError` con un mensaje claro. Usa `InferenceClient(model=..., token=...)` y `chat_completion(messages=..., max_tokens=..., temperature=max(t, 0.01))`, y devuelve `choices[0].message.content`.
3. `make_backend(cfg)` elige el backend y lanza `ValueError` si el valor no es válido.

---

### Fase 4: Formulario y catalogación (núcleo, `asistente/form.py`)

#### 4.1 Formato del esquema (`forms/*.json`)

```json
{
  "id": "catalogo_productos",
  "title": "Catálogo de productos",
  "description": "Describe uno o varios datos del producto en una frase: qué es, precio, estado, marca, cantidad...",
  "fields": [
    {"name": "nombre", "label": "Nombre", "type": "string", "required": true,
     "description": "nombre corto del producto, sin precio ni estado (p. ej. 'iPhone 13 128 GB')"},
    {"name": "categoria", "label": "Categoría", "type": "enum", "required": true,
     "options": ["electrónica", "informática", "telefonía", "hogar", "ropa", "calzado", "alimentación",
                 "herramientas", "deportes", "juguetes", "libros", "vehículos", "otro"],
     "description": "dedúcela del tipo de producto aunque el usuario no la diga"},
    {"name": "marca", "label": "Marca", "type": "string"},
    {"name": "modelo", "label": "Modelo", "type": "string"},
    {"name": "precio", "label": "Precio", "type": "number", "required": true,
     "description": "precio unitario como número"},
    {"name": "moneda", "label": "Moneda", "type": "enum",
     "options": ["USD", "EUR", "MXN", "COP", "PEN", "ARS", "CLP", "BOB", "GTQ"],
     "description": "dólares=USD, euros=EUR, pesos mexicanos=MXN, soles=PEN, bolivianos=BOB, quetzales=GTQ; solo si se menciona"},
    {"name": "estado", "label": "Estado", "type": "enum", "required": true,
     "options": ["nuevo", "como nuevo", "usado", "reacondicionado", "dañado"],
     "description": "condición física del producto"},
    {"name": "cantidad", "label": "Cantidad", "type": "integer", "default": 1,
     "description": "unidades disponibles"},
    {"name": "color", "label": "Color", "type": "string"},
    {"name": "ubicacion", "label": "Ubicación", "type": "string",
     "description": "almacén, estantería, tienda o ciudad donde está"},
    {"name": "proveedor", "label": "Proveedor", "type": "string"},
    {"name": "fecha_adquisicion", "label": "Fecha de adquisición", "type": "date"},
    {"name": "descripcion", "label": "Descripción", "type": "text",
     "description": "resumen breve en una o dos frases con los detalles que no encajan en otros campos (defectos, accesorios, características)"}
  ]
}
```

Claves de cada campo: `name` y `label` (obligatorias), `type` (por defecto `string`), `required` (por defecto `false`), `description`, `options` y `default`.

Tipos válidos: `string`, `text` (multilínea), `integer`, `number`, `date`, `email`, `phone`, `enum`, `boolean`.

Crea también `forms/soporte_tecnico.json` como segundo ejemplo, con estos campos: nombre (string, req), email (email, req), telefono (phone), tipo_problema (enum hardware/software/red/cuenta/otro, req), descripcion (text, req), prioridad (enum baja/media/alta, req, default media) y fecha_incidente (date).

#### 4.2 Utilidades
- `normalize(text)`: pasa a minúsculas, **quita tildes** (NFD sin categoría `Mn`) y elimina todo lo que no sea `\w` o espacio.
- `parse_number(value) -> float`: rechaza `bool`; devuelve `int`/`float` tal cual. En cadenas, elimina todo salvo dígitos, `,`, `.` y `-`, y lanza `ValueError` si no queda ningún dígito. Reglas para los separadores:
  - Hay `,` y `.`: el que aparece **último** es el decimal y el otro se elimina.
  - Solo `,`: si aparece una vez con ≤ 2 dígitos detrás, es decimal; si no, es separador de miles.
  - Solo `.`: si aparece más de una vez, o el valor coincide con `-?\d{1,3}\.\d{3}` (p. ej. "1.500"), es separador de miles; si no, es decimal.
  - Casos que deben cumplirse: `1500→1500`, `"1.500"→1500`, `"1.500,50"→1500.5`, `"$ 1,299.99"→1299.99`, `"12,5 €"→12.5`, `"1,000,000"→1000000`, `"99.90"→99.9`.

#### 4.3 `@dataclass Field`
En `__post_init__`, valida el tipo y que un `enum` tenga `options`. `is_empty(v)` es `True` para `None` o una cadena en blanco.

`coerce(value)` convierte el valor o lanza `ValueError`. **La salida del LLM y lo que escribe el usuario siempre pasan por aquí antes de guardarse.**

| Tipo | Regla |
|---|---|
| cualquiera | vacío → `ValueError` |
| `string`, `text` | `str(v).strip()` |
| `integer` | `parse_number`; si no es entero → error |
| `number` | `round(parse_number(v), 2)` |
| `boolean` | `bool`; `si/true/verdadero/1/yes` → `True`; `no/false/falso/0` → `False` |
| `date` | `date.fromisoformat(str(v)[:10]).isoformat()` (solo ISO) |
| `email` | minúsculas, `" arroba "`→`@`, `" punto "`→`.`, quitar espacios y validar con `[^@\s]+@[^@\s]+\.[a-z]{2,}` |
| `phone` | conservar dígitos y `+`; al menos 6 dígitos |
| `enum` | coincidencia normalizada con una opción (sin tildes ni mayúsculas, devolviendo la opción original); si no, una opción que aparezca como palabra dentro del valor; si no, error con las opciones válidas |

#### 4.4 `FormSchema`
`load(path)` lee el JSON (UTF-8), construye los `Field` y lanza `ValueError` si hay nombres repetidos. `get(name)` devuelve el campo o `None`.

#### 4.5 Prompt de extracción (texto exacto)

```
Eres un sistema de catalogación de datos. Tu tarea es rellenar el formulario "{title}" a partir de lo que dice el usuario.

Campos del formulario:
{fields}

Valores ya rellenados: {current}
Fecha de hoy: {today}

Reglas:
- Responde SOLO con un objeto JSON, sin texto adicional ni markdown.
- Incluye únicamente los campos que se mencionan o se deducen claramente del mensaje (nuevos o corregidos).
- No inventes datos. Si un campo no se menciona, no lo incluyas.
- Precios y cantidades como números JSON sin símbolos ni unidades ("mil quinientos" -> 1500, "doce con cincuenta" -> 12.5).
- Fechas en formato AAAA-MM-DD (convierte "ayer", "el lunes", etc. usando la fecha de hoy).
- Para campos con opciones, usa exactamente una de las opciones.
- Emails sin espacios.
```

- `{fields}`: una línea por campo, `- "name" (Label; tipo X; obligatorio|opcional). Descripción. Opciones: a, b, c.`
- `{current}`: `json.dumps(values, ensure_ascii=False)`, o `ninguno` si está vacío.
- `{today}`: `AAAA-MM-DD (día de la semana en español)`. Usa una lista propia `["lunes", …, "domingo"]`, no `%A`, porque depende del *locale*.
- El mensaje `user` es `"Mensaje del usuario: {texto}"`.

#### 4.6 `parse_json_object(text) -> dict`
Elimina las vallas ```` ``` ````/```` ```json ````, busca la primera `{` y recorre el texto contando la profundidad de llaves, **ignorando las que estén dentro de cadenas** y gestionando los escapes `\"`. Cuando la profundidad vuelve a 0, aplica `json.loads`. Si falla o no es un `dict`, devuelve `{}`. Nunca lanza excepciones.

#### 4.7 `FormExtractor(backend, schema)`
- `build_messages(utterance, current) -> list[dict]`: el mensaje `system` con el prompt de 4.5 y el mensaje `user`.
- `extract(utterance, current) -> (dict, raw)`: llama a `backend.generate(messages, temperature=0.0, max_new_tokens=300)` y devuelve `(parse_json_object(raw), raw)`. La respuesta cruda se muestra en la interfaz para depurar.

#### 4.8 `FormFiller(schema, extractor, storage)`: lógica sin interfaz

Resultados:
- `FillResult(values, updated, errors, raw_llm, status)`
- `SaveResult(ok, record, errors, missing, status)`

Métodos:
- `empty_values()`: `{name: default}` para todos los campos.
- `clean(raw) -> (values, errors)`: aplica `coerce` a cada valor no vacío de la interfaz.
- `missing(values) -> list[label]`: labels de los campos `required` que no están en `values`, en el orden del esquema.
- `process(utterance, raw) -> FillResult`:
  1. `current, _ = clean(raw)`, para enviar al LLM solo valores válidos, incluidas las ediciones manuales.
  2. `proposed, raw_llm = extractor.extract(utterance, current)`.
  3. Partiendo de `ui = dict(raw)`, por cada par propuesto: ignora claves que no existan y valores `None`. Si `coerce` funciona, el valor va a `ui` y a `updated`; si falla, va a `errors` y **no** sobrescribe `ui`.
  4. `status`:
     - `"✅ Catalogado: {labels actualizados}."` o `"⚠️ No he encontrado datos del formulario en lo que has dicho."`
     - `"❌ {label}: {error}."` por cada error
     - `"Faltan: {labels}."` o `"Formulario completo: revisa y pulsa Guardar."`
- `save(raw, transcript="") -> SaveResult`: hace `clean` y `missing`. Si hay errores o faltan campos, **no guarda** y devuelve `"No se ha guardado. ❌ … Faltan campos obligatorios: …"`. Si todo está bien, llama a `storage.save(schema, values, transcript)` y devuelve `"💾 Guardado con id {id}."`.

---

### Fase 5: Persistencia (`asistente/storage.py`)

`FormStorage(data_dir)` crea la carpeta si no existe.
- `csv_path(schema)` → `data_dir/<schema.id>.csv`.
- `save(schema, values, transcript) -> dict`: crea `record = {"id": uuid4().hex[:12], "fecha_registro": ISO con segundos, **{campo: valor o ""} en el orden del esquema}`. Añade una fila al CSV con `encoding="utf-8-sig"`, escribiendo la cabecera solo si el archivo es nuevo, y una línea al JSONL con `{**record, "transcripcion": transcript}` y `ensure_ascii=False`. Devuelve `record`.
- `load(schema) -> (headers, rows)`: lee el CSV (`utf-8-sig`) y devuelve las filas en orden inverso, las más recientes primero. Si el archivo no existe, devuelve `(headers, [])`.

---

### Fase 6: Tests (`tests/test_form.py`)

Con `pytest`, sin red, modelos ni micrófono. Añade la raíz del proyecto a `sys.path`. Usa un `ScriptedLLM` que devuelve respuestas predefinidas y guarda las llamadas (mensajes y kwargs). Usa `tmp_path` para los datos.

Casos mínimos:
1. Todos los JSON de `forms/` cargan sin error.
2. `parse_json_object`: texto alrededor con vallas ```` ```json ````, `}` dentro de una cadena, comillas escapadas, sin JSON y JSON roto (`{}` en los dos últimos casos).
3. `parse_number`: los 8 casos de 4.2 (con `parametrize`).
4. `Field.coerce`: email dictado → `juanperez@gmail.com`; `enum` con mayúsculas, como palabra dentro del texto y sin tilde (`"electronica"` → `"electrónica"`); fecha ISO; `3.0` → `3` como entero. `ValueError` con email inválido, opción inexistente, `"ayer"` como fecha, `"2,5"` como entero y `"gratis"` como número.
5. El prompt contiene `"precio" (Precio; tipo number; obligatorio)`, las opciones de estado y los valores actuales.
6. **Flujo completo**:
   - LLM 1 (envuelto en ```` ```json ````): `{"nombre": "iPhone 13 128 GB", "categoria": "telefonía", "marca": "Apple", "precio": "450", "moneda": "dolares", "estado": "usado", "campo_inventado": 1}` → `updated` tiene 5 campos con `precio=450.0`, `moneda` está en `errors`, se ignora `campo_inventado` y el estado dice "Formulario completo".
   - El usuario cambia a mano `cantidad=2`.
   - LLM 2: `{"precio": 420.5, "moneda": "USD", "descripcion": "..."}` → precio 420.5, moneda USD y cantidad sigue en 2. El prompt de la segunda llamada contiene `"cantidad": 2`.
   - Todas las llamadas usaron `temperature=0.0`.
   - `save` → `ok`. El CSV (leído con `utf-8-sig`) tiene la fila con `cantidad="2"`, el JSONL tiene la transcripción y `load` devuelve una fila con cabeceras `id, fecha_registro, nombre, …`.
7. `save` con `{"nombre": "Silla", "precio": "abc"}` → `ok=False`, `precio` en `errors`, Categoría y Estado en `missing`, y no se crea ningún CSV.
8. Un LLM que responde "Lo siento, no entiendo." → `updated == {}` y el estado contiene "No he encontrado".

**Aceptación:** `python -m pytest -q` en verde (15 tests o más).

---

### Fase 7: Interfaz gráfica (`asistente/ui.py`)

`build_ui(schema, filler, stt) -> gr.Blocks`. Importa `gradio` dentro de la función.

**Componentes por campo** (`_component`; añade `" *"` al label de los obligatorios):

| Tipo | Componente |
|---|---|
| `enum` | `gr.Dropdown(choices=options, value=default, allow_custom_value=False)` |
| `text` | `gr.Textbox(lines=3, info=descripción recortada)` |
| `boolean` | `gr.Checkbox` |
| `integer`, `number` | `gr.Textbox(placeholder="número")`. **No uses `gr.Number`**: devuelve 0 cuando está vacío y un precio obligatorio parecería rellenado |
| `date` | `gr.Textbox(placeholder="AAAA-MM-DD")` |
| resto | `gr.Textbox` |

Función `_fmt(v)`: muestra `450.0` como `"450"` y convierte los números a `str` antes de enviarlos a los `Textbox`.

**Diseño** (`gr.Blocks(title="Asistente de catalogación por voz")`):
- Cabecera `gr.Markdown` con el título, la descripción del formulario y las instrucciones: "Pulsa el botón de grabar, habla y pulsa Stop/Detener. El LLM catalogará los datos…; revísalos, corrígelos y pulsa Guardar. Los campos con * son obligatorios."
- `gr.Row`:
  - Columna izquierda (`scale=1`):
    - `gr.Audio(sources=["microphone", "upload"], type="filepath", label="🎤 Grabar descripción", elem_id="grabador")`
    - Fila con `gr.Textbox(label="…o escríbelo", elem_id="texto")` y `gr.Button("Procesar", elem_id="procesar")`
    - `gr.Markdown` de estado (`elem_id="estado"`)
    - `gr.Textbox("Transcripción acumulada", lines=4, elem_id="transcripcion")`
    - `gr.Accordion("Salida cruda del LLM (JSON)", open=False)` con un `gr.Code(language="json")` dentro
  - Columna derecha (`scale=2`): los campos de dos en dos por fila, y debajo `gr.Button("💾 Guardar", variant="primary", elem_id="guardar")` y `gr.Button("🧹 Limpiar", elem_id="limpiar")`.
- Debajo: el título "Registros guardados (ruta del CSV)" y `gr.Dataframe(interactive=False, wrap=True, elem_id="registros")`.

**Eventos** (los valores actuales de los campos se pasan siempre como `*inputs`; **la interfaz es la fuente de verdad**):
- `audio.stop_recording` y `audio.upload` llaman a `on_audio(path, transcript, *vals)`: transcribe con `stt`. Si el texto está vacío, muestra "⚠️ No se ha entendido nada. Vuelve a grabar.". Si no, llama a `filler.process(texto, dict(vals))`. Devuelve la transcripción acumulada (añade una línea), el estado `"🗣️ «texto»\n\n{status}"`, el JSON crudo, los valores de los campos y `None` para el audio, que limpia el grabador para la siguiente toma.
- `procesar.click` y `texto.submit` llaman a `on_text`: igual que `on_audio`, pero sin STT, y vacían la caja de texto.
- `guardar.click` llama a `on_save(transcript, *vals)`: `filler.save`. Si funciona, vacía la transcripción y devuelve los campos a `empty_values()`. En ambos casos actualiza la tabla con `storage.load`.
- `limpiar.click`: deja el formulario y la transcripción vacíos.
- `demo.load` carga la tabla al abrir la página.
- Envuelve el STT y el LLM en `try/except Exception`: registra el error con `logging` y muestra "❌ Error: …" en el estado. **Un fallo nunca rompe la interfaz.**
- Registra con `logging` el tiempo de STT y LLM (`time.perf_counter()`).

**Aceptación (prueba de interfaz sin modelos):** escribe un script fuera de `tests/` que construya `build_ui` con un LLM y un STT falsos y lo lance en un puerto libre. Con Playwright y Chromium lanzado con `--use-fake-ui-for-media-stream --use-fake-device-for-media-stream` y permiso `microphone`, comprueba que:
1. Escribir una frase y pulsar `#procesar` rellena los campos y el estado contiene "Catalogado".
2. Pulsar el botón *Record* del `#grabador`, esperar 2 s y pulsar *Stop* dispara el STT falso, y la transcripción acumulada tiene dos líneas.
3. `#guardar` muestra "Guardado" y la tabla `#registros` contiene la fila.
4. `#guardar` con el formulario vacío muestra "Faltan campos obligatorios".

---

### Fase 8: Punto de entrada (`app.py`)

Argumentos de `argparse` (los valores por defecto salen de `Config`): `--form`, `--data-dir`, `--llm-backend {local,api}`, `--model`, `--whisper`, `--host`, `--port`, `--share`, `--show-prompt` y `-v/--verbose`.

Orden:
1. Configura `logging` (INFO con `-v`, WARNING sin él).
2. **Carga y valida el esquema antes que los modelos**, para que un error en el JSON se vea al instante.
3. Con `--show-prompt`: imprime `build_messages("<mensaje>", {})` como JSON y sale sin cargar modelos (`FormExtractor(None, schema)`).
4. Carga `make_backend(cfg)` y `SpeechToText(cfg)`, con mensajes de progreso.
5. Crea `FormFiller(schema, FormExtractor(backend, schema), FormStorage(data_dir))` y llama a `build_ui`.
6. `demo.queue(default_concurrency_limit=1)` (un solo modelo, peticiones de una en una) y `demo.launch(server_name=host, server_port=port, share=share, inbrowser=True)`.

**Aceptación:** `python app.py --help` responde al instante; `python app.py --show-prompt` muestra el prompt sin descargar nada.

---

### Fase 9: Documentación (`README.md`)

En español, con:
1. Descripción, diagrama del flujo y captura de la interfaz (`docs/captura.png`, hecha con Playwright en la fase 7).
2. Tabla de tecnologías y alternativas, y estructura de carpetas.
3. Instalación en Linux: `apt install ffmpeg`, venv, PyTorch CPU (`--index-url https://download.pytorch.org/whl/cpu`) o CUDA, `pip install -r requirements.txt` y `cp .env.example .env`.
4. Uso: comandos de `app.py` y pasos en la interfaz (grabar, revisar, corregir grabando de nuevo o a mano, guardar, escribir o subir audio).
5. Modo API: token en <https://huggingface.co/settings/tokens> y aceptar licencias de modelos restringidos.
6. **Cómo crear un formulario propio** (tabla de claves y un ejemplo distinto, p. ej. un inventario de libros).
7. Explicación técnica: Gradio y `stop_recording`; la interfaz como fuente de verdad; Whisper (int8/float16, `vad_filter`); `apply_chat_template` y la decodificación de tokens nuevos; temperatura 0; el parseo tolerante; la validación por tipo; la separación entre lógica e interfaz; CSV con BOM y JSONL.
8. Modelos recomendados por hardware. Los de 0.5B fallan a menudo con el JSON; usa 1.5B como mínimo y 3B o más para formularios largos.
9. Problemas comunes: el micrófono solo funciona en localhost o HTTPS (usar `--share` desde otra máquina); "No he encontrado datos" (revisar la salida cruda o usar un modelo mayor); alucinaciones de Whisper; mejorar la `description` de los campos; errores 401/403 de la API; CUDA sin memoria.

---

## 4. Checklist de entrega

- [ ] `python app.py --help` y `python app.py --show-prompt` funcionan sin cargar modelos.
- [ ] `python -m pytest -q` pasa sin conexión a Internet.
- [ ] La prueba de interfaz de la fase 7 pasa (texto, grabación, guardado y guardado vacío).
- [ ] `python app.py` con modelos reales: grabar, catalogar, corregir y guardar en el CSV.
- [ ] Un formulario nuevo en `forms/` funciona sin tocar código.
- [ ] El asistente no reproduce audio en ningún momento.
- [ ] No hay tokens ni datos personales en el repositorio.
- [ ] `DECISIONES.md` recoge cualquier decisión que no esté en este manual.

## 5. Reglas para el agente

- No cambies las decisiones técnicas de la sección 1 sin anotarlo en `DECISIONES.md`.
- No añadas dependencias que no estén en `requirements.txt` sin justificarlo.
- No guardes ningún valor sin pasarlo por `Field.coerce`.
- `form.py` y `storage.py` no deben importar Gradio ni nada de audio.
- No añadas síntesis de voz.
- Después de cada fase, ejecuta los tests y corrige los fallos antes de continuar.
