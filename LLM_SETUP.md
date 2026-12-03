# Configuración del LLM con Hugging Face

## 1. Variables de entorno necesarias

Crea (o modifica) un archivo `.env` en la raíz del proyecto `asistente-voz/` con al menos las siguientes variables:

```dotenv
# Modelo que se usará (por defecto Qwen/Qwen2.5-1.5B-Instruct)
LLM_MODEL=Qwen/Qwen2.5-1.5B-Instruct

# Backend a usar: "local" o "api"
LLM_BACKEND=api   # o local si prefieres cargar el modelo en tu máquina

# Token de Hugging Face (obligatorio para el backend API y para descargar
# modelos privados o con licencia). Obténlo en https://huggingface.co/settings/tokens
HF_TOKEN=hf_XXXXXXXXXXXXXXXXXXXXXXXX

# Opcional: número máximo de tokens generados
MAX_NEW_TOKENS=300
```

> **Nota:** Nunca subas este archivo con tu token a un repositorio público. El proyecto ya incluye `.gitignore` que excluye `.env`.

## 2. Instalación de dependencias

```powershell
cd C:\Users\Elisvan\.gemini\antigravity\scratch\asistente-voz
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

- `transformers`, `torch`, `accelerate` son necesarios para el **backend local**.
- `huggingface_hub` es necesario para el **backend API**.

## 3. Uso del backend local (opcional)

Si eliges `LLM_BACKEND=local`:
1. Asegúrate de que tu hardware tenga suficiente RAM/GPU. El modelo de ejemplo (~1.5 B parámetros) ocupa ~2 GB en FP16.
2. Ejecuta la app sin `--share` para probar localmente:
   ```powershell
   python app.py
   ```
3. El primer arranque descargará el modelo desde Hugging Face (requiere acceso a internet). El token **no es necesario** para modelos públicos, pero si el modelo tiene licencia restrictiva, deberás incluir `HF_TOKEN`.

## 4. Uso del backend API (recomendado si no tienes GPU)

1. Mantén `LLM_BACKEND=api` en tu `.env`.
2. El token `HF_TOKEN` será usado por `huggingface_hub.InferenceClient` para llamar al endpoint de inferencia.
3. Lanza la app:
   ```powershell
   python app.py
   ```
   La primera llamada hará una petición HTTP a Hugging Face; el tiempo de respuesta dependerá de la carga del servicio.

## 5. Ver el prompt sin cargar el modelo

Para depurar rápidamente el prompt que se envía al LLM sin descargar nada:

```powershell
python app.py --show-prompt
```

Esto imprimirá en consola el JSON con los mensajes `system` y `user` tal como los genera `FormExtractor.build_messages`.

## 6. Verificar que funciona

Ejecuta los tests (ya creados en `tests/` una vez los añadas) o simplemente prueba la UI:

1. Graba una frase como: **"Tengo un iPhone 13 de 128 GB, lo vendo a 450 dólares"**.
2. El LLM rellenará los campos del formulario. Si todo está bien, deberías ver el estado `✅ Catalogado` y poder guardar.

---

### Resumen rápido de lo que debes proporcionar
- **HF_TOKEN** (token personal de Hugging Face) → variable `HF_TOKEN` en `.env`.
- **Nombre del modelo** (ej. `Qwen/Qwen2.5-1.5B-Instruct`) → variable `LLM_MODEL`.
- Elegir el **backend** (`local` o `api`) → variable `LLM_BACKEND`.
- (Opcional) Ajustar `MAX_NEW_TOKENS`.

Con esas tres variables el proyecto podrá conectar con Hugging Face y usar el LLM según la fase 3 del manual.
