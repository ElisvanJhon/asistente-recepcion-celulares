from __future__ import annotations

import argparse
import json
import logging
import sys

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
from pathlib import Path

from asistente.config import Config
from asistente.form import FormExtractor, FormFiller, FormSchema
from asistente.llm import make_backend
from asistente.sheets import make_mirror
from asistente.storage import FormStorage
from asistente.stt import SpeechToText
from asistente.ui import build_ui


def parse_args(cfg: Config, argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Asistente de catalogación por voz con LLM de Hugging Face y Whisper",
    )
    parser.add_argument(
        "--form",
        default=cfg.form_path,
        help="Ruta al archivo JSON del formulario (por defecto: %(default)s)",
    )
    parser.add_argument(
        "--data-dir",
        default=cfg.data_dir,
        help="Directorio donde se guardarán los archivos CSV y JSONL (por defecto: %(default)s)",
    )
    parser.add_argument(
        "--llm-backend",
        choices=["local", "api", "demo", "gemini"],
        default=cfg.llm_backend,
        help="Backend para el LLM: 'local' (transformers), 'api' (Hugging Face API), 'gemini' (Google Gemini API) o 'demo' (sin conexión) (por defecto: %(default)s)",
    )
    parser.add_argument(
        "--model",
        default=cfg.llm_model,
        help="Identificador del modelo en Hugging Face (por defecto: %(default)s)",
    )
    parser.add_argument(
        "--whisper",
        default=cfg.whisper_model,
        help="Modelo de faster-whisper a usar: tiny, base, small, medium, large-v3 (por defecto: %(default)s)",
    )
    parser.add_argument(
        "--host",
        default=cfg.host,
        help="Host en el que escuchará la interfaz web (por defecto: %(default)s)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=cfg.port,
        help="Puerto en el que escuchará la interfaz web (por defecto: %(default)s)",
    )
    parser.add_argument(
        "--share",
        action="store_true",
        help="Crear un enlace público compartido de Gradio",
    )
    parser.add_argument(
        "--show-prompt",
        action="store_true",
        help="Imprime el prompt del sistema que se envía al LLM y sale sin cargar modelos",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Activar modo de registro detallado (nivel INFO)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None):
    cfg = Config()
    args = parse_args(cfg, argv)

    # 1. Configurar logging
    log_level = logging.INFO if args.verbose else logging.WARNING
    logging.basicConfig(
        level=log_level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    logger = logging.getLogger("asistente")

    # Actualizar configuración con argumentos de la CLI
    cfg.form_path = args.form
    cfg.data_dir = args.data_dir
    cfg.llm_backend = args.llm_backend
    if args.llm_backend == "gemini" and args.model != cfg.llm_model:
        cfg.gemini_model = args.model
    else:
        cfg.llm_model = args.model
    cfg.whisper_model = args.whisper
    cfg.host = args.host
    cfg.port = args.port

    # 2. Cargar y validar esquema ANTES de cualquier modelo pesado
    form_file = Path(cfg.form_path)
    if not form_file.exists():
        print(f"❌ Error: El archivo de formulario '{cfg.form_path}' no existe.", file=sys.stderr)
        sys.exit(1)

    try:
        schema = FormSchema.load(str(form_file))
    except Exception as exc:
        print(f"❌ Error al cargar el esquema del formulario: {exc}", file=sys.stderr)
        sys.exit(1)

    # 3. Opción --show-prompt: imprime prompt y sale sin descargar ni inicializar modelos
    if args.show_prompt:
        extractor = FormExtractor(backend=None, schema=schema)
        messages = extractor.build_messages("<mensaje de ejemplo del usuario>", {})
        print(json.dumps(messages, indent=2, ensure_ascii=False))
        sys.exit(0)

    # 4. Cargar backends con mensajes informativos
    print("=" * 60)
    print(f"  🎙️  Asistente de Catalogación por Voz")
    print(f"  Formulario : {schema.title} ({cfg.form_path})")
    active_model = cfg.gemini_model if cfg.llm_backend == "gemini" else cfg.llm_model
    print(f"  Backend LLM: {cfg.llm_backend} ({active_model})")
    print(f"  Whisper    : {cfg.whisper_model} ({cfg.whisper_device})")
    print("=" * 60)

    try:
        backend = make_backend(cfg)
    except Exception as exc:
        print(f"❌ Error al inicializar backend LLM: {exc}", file=sys.stderr)
        sys.exit(1)

    stt = SpeechToText(cfg)
    try:
        mirror = make_mirror(cfg)
    except Exception as exc:
        print(f"❌ Error al configurar espejo de Google Sheets: {exc}", file=sys.stderr)
        sys.exit(1)

    storage = FormStorage(data_dir=cfg.data_dir, mirror=mirror)
    extractor = FormExtractor(backend=backend, schema=schema)
    filler = FormFiller(schema=schema, extractor=extractor, storage=storage)

    # 5. Construir interfaz Gradio
    demo = build_ui(schema=schema, filler=filler, stt=stt)

    # 6. Lanzar la aplicación
    print(f"\n🚀 Iniciando interfaz en http://{cfg.host}:{cfg.port}")
    demo.queue(default_concurrency_limit=1)
    demo.launch(
        server_name=cfg.host,
        server_port=cfg.port,
        share=args.share,
        inbrowser=True,
    )


if __name__ == "__main__":
    main()
