# Asistente de Catalogación por Voz con LLM y Whisper

Sistema interactivo en Python con interfaz gráfica web (Gradio) que transcribe voz con **faster-whisper** y utiliza un **LLM de Hugging Face** (por defecto `Qwen/Qwen2.5-1.5B-Instruct`) como extractor estructurado para rellenar, validar y registrar formularios predefinidos en JSON en archivos CSV y JSONL.

El asistente **no habla** (no utiliza TTS); toda la interacción y retroalimentación es visual e interactiva.

---

## 🚀 Flujo de Trabajo

```mermaid
flowchart TD
    A[Usuario habla o escribe] --> B[Whisper STT / Transcripción]
    B --> C[LLM Hugging Face / Extractor JSON]
    C --> D[Validación y Coerción de Tipos: Field.coerce]
    D --> E[Interfaz Gradio: Formulario Editable y Estado]
    E -->|Corrección por voz o manual| D
    E -->|Pulsar Guardar| F[FormStorage: CSV utf-8-sig + JSONL]
    F --> G[Tabla de Registros Actualizada]
```

---

## 🛠️ Tecnologías

| Componente | Tecnología Seleccionada | Alternativas consideradas |
|---|---|---|
| **Interfaz de Usuario** | **Gradio ≥ 5.0** (Web local en navegador) | Streamlit, PyQt, Tkinter |
| **Transcripción (STT)** | **faster-whisper** (`small`, int8 en CPU, float16 en GPU) | whisper.cpp, Whisper OpenAI original |
| **LLM Local** | **transformers** (`Qwen/Qwen2.5-1.5B-Instruct`) | Ollama, vLLM, llama.cpp |
| **LLM Remoto (API)** | **huggingface_hub.InferenceClient** | OpenAI API, Groq |
| **Persistencia** | **CSV con BOM (utf-8-sig)** + **JSONL** | SQLite, PostgreSQL |
| **Validación y Tests** | **pytest** (sin dependencias de red ni micrófono) | unittest |

---

## 📁 Estructura del Proyecto

```
asistente-de-voz/
├── app.py                     # Punto de entrada CLI y ejecutor de la interfaz
├── asistente/
│   ├── __init__.py
│   ├── config.py              # Clase Config leída de variables de entorno y .env
│   ├── stt.py                 # SpeechToText (faster-whisper) con carga perezosa
│   ├── llm.py                 # Backends: LocalBackend, ApiBackend, DemoBackend
│   ├── form.py                # Field, FormSchema, parse_number, FormExtractor, FormFiller
│   ├── storage.py             # FormStorage (CSV utf-8-sig + JSONL)
│   └── ui.py                  # Interfaz gráfica en Gradio
├── forms/
│   ├── catalogo_productos.json# Formulario por defecto (productos de inventario)
│   └── soporte_tecnico.json   # Formulario secundario (tickets de soporte)
├── data/                      # Archivos CSV y JSONL generados (en .gitignore)
├── tests/
│   └── test_form.py           # Batería de pruebas unitarias
├── requirements.txt
├── .env.example
├── .gitignore
├── DECISIONES.md              # Registro de decisiones de arquitectura
└── README.md
```

---

## ⚙️ Instalación

### 1. Requisitos previos
- **Python 3.10 o superior** (probado y verificado en Python 3.12).
- En Linux: `sudo apt install ffmpeg`

### 2. Clonar / Preparar el entorno virtual
En Windows (PowerShell):
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

En Linux / macOS:
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 3. Configurar variables de entorno
Copia la plantilla:
```bash
cp .env.example .env
```
Si deseas usar el backend API de Hugging Face, agrega tu token en `.env`:
```dotenv
HF_TOKEN=hf_XXXXXXXXXXXXXXXXXXXXXXXX
LLM_BACKEND=api
```

---

## 💻 Modos de Uso y Ejecución

### 1. Modo Prototipo / Demostración Inmediata (Recomendado para presentaciones)
Permite probar la aplicación al instante sin requerir descarga de modelos ni claves API:
```bash
python app.py --llm-backend demo
```

### 2. Modo con LLM Local (Qwen 1.5B)
Descarga y corre el modelo en tu máquina (usa CUDA si hay GPU disponible, o CPU):
```bash
python app.py --llm-backend local
```

### 3. Modo con API Remota de Hugging Face
Utiliza los servidores de inferencia de Hugging Face:
```bash
python app.py --llm-backend api
```

### 4. Opciones de la CLI
```text
  --form FORM             Ruta al archivo JSON del formulario
  --data-dir DATA_DIR     Directorio donde se guardan CSV/JSONL (data)
  --llm-backend {local,api,demo}
  --model MODEL           Modelo de Hugging Face a utilizar
  --whisper WHISPER       Modelo Whisper (tiny, base, small, medium, large-v3)
  --host HOST             Host (default: 127.0.0.1)
  --port PORT             Puerto (default: 7860)
  --share                 Crea enlace público de Gradio
  --show-prompt           Imprime el prompt del sistema y sale
  -v, --verbose           Muestra logs de nivel INFO
```

Para ver el prompt generado sin descargar modelos:
```bash
python app.py --show-prompt
```

---

## 🧪 Ejecutar Tests

Los tests unitarios se ejecutan de forma instantánea y no descargan modelos ni utilizan micrófono:
```bash
python -m pytest -q
```
Resultado esperado: **23 tests en verde**.

---

## 📝 Cómo Crear un Formulario Propio

Puedes agregar cualquier archivo `.json` en `forms/` sin modificar una sola línea de código Python.

Ejemplo: `forms/libros.json`:
```json
{
  "id": "inventario_libros",
  "title": "Inventario de Biblioteca",
  "description": "Indica el título, autor, año y estado del libro.",
  "fields": [
    {"name": "titulo", "label": "Título", "type": "string", "required": true},
    {"name": "autor", "label": "Autor", "type": "string", "required": true},
    {"name": "anio", "label": "Año", "type": "integer"},
    {"name": "genero", "label": "Género", "type": "enum", "options": ["ficción", "historia", "ciencia", "tecnología", "otro"]},
    {"name": "precio", "label": "Precio", "type": "number", "required": true},
    {"name": "disponible", "label": "Disponible", "type": "boolean", "default": true}
  ]
}
```
Para ejecutarlo:
```bash
python app.py --form forms/libros.json
```

---

## 💡 Detalles Técnicos Relevantes

1. **La interfaz web es la fuente de verdad:** Todo dato propuesto por el LLM se vuelca a los componentes de la interfaz. Si el usuario modifica un campo manualmente, ese valor prevalece y se envía en las siguientes tomas como contexto actual.
2. **Temperatura 0 y parseo tolerante:** El LLM genera respuestas con `temperature=0.0` para máxima predictibilidad. La función `parse_json_object` detecta el JSON incluso si viene rodeado de texto explicativo o fences de Markdown, y cuenta profundidad de llaves ignorando llaves dentro de cadenas de texto y comillas escapadas.
3. **Validación y Coerción de Tipos (`Field.coerce`):** Ningún dato se guarda sin ser validado y transformado:
   - Detección de emails hablados (`"juan arroba gmail punto com"` → `"juan@gmail.com"`).
   - Coincidencias de `enum` insensibles a mayúsculas, minúsculas y tildes.
   - Parseo tolerante de formatos numéricos en monedas internacionales (`$ 1,299.99`, `1.500,50`, `12,5 €`).
4. **Persistencia UTF-8 con BOM (`utf-8-sig`):** Garantiza compatibilidad automática al abrir el archivo CSV resultante en Excel en Windows.
