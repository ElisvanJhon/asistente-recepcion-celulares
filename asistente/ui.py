from __future__ import annotations

import html
import logging
import time
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .form import Field, FormFiller, FormSchema
    from .stt import SpeechToText

logger = logging.getLogger(__name__)

_CUSTOM_CSS = """
<style>
:root {
    --bg-canvas: #f4f6f9;
    --bg-surface: #ffffff;
    --bg-subtle: #f8fafc;
    --border-hairline: #dde3ec;
    --border-strong: #cbd5e1;
    --text-primary: #0f172a;
    --text-secondary: #475569;
    --text-muted: #64748b;
    --accent: #1d4ed8;
    --accent-hover: #1e40af;
    --accent-soft: #eff6ff;
    --accent-border: #bfdbfe;
    --status-ok: #059669;
    --radius-lg: 12px;
    --radius-md: 8px;
    --font-sans: 'Inter', 'Segoe UI', system-ui, -apple-system, sans-serif;
    --font-mono: 'JetBrains Mono', 'IBM Plex Mono', 'Consolas', monospace;
    --shadow-card: 0 1px 2px rgba(15, 23, 42, 0.05), 0 4px 12px rgba(15, 23, 42, 0.03);
}

.dark {
    --bg-canvas: #090d16;
    --bg-surface: #111827;
    --bg-subtle: #161f30;
    --border-hairline: #1f2937;
    --border-strong: #334155;
    --text-primary: #f8fafc;
    --text-secondary: #cbd5e1;
    --text-muted: #94a3b8;
    --accent: #3b82f6;
    --accent-hover: #2563eb;
    --accent-soft: rgba(59, 130, 246, 0.12);
    --accent-border: rgba(59, 130, 246, 0.3);
    --shadow-card: 0 1px 2px rgba(0, 0, 0, 0.25);
}

html, body {
    overflow-x: hidden !important;
    max-width: 100% !important;
}

*, *::before, *::after {
    box-sizing: border-box;
}

body, .gradio-container {
    background-color: var(--bg-canvas) !important;
    background-image: radial-gradient(var(--border-hairline) 1px, transparent 1px) !important;
    background-size: 22px 22px !important;
    font-family: var(--font-sans) !important;
    color: var(--text-primary);
}

.gradio-container {
    width: 100% !important;
    max-width: 1360px !important;
    margin: 0 auto !important;
    padding: 18px 22px 36px 22px !important;
    overflow-x: hidden !important;
}

.gradio-container .panel-card,
.gradio-container .main-split-row > *,
.gradio-container .table-card {
    min-width: 0 !important;
    max-width: 100% !important;
}

/* Header arquitectónico */
.eng-header {
    background: linear-gradient(135deg, #0f172a 0%, #1e293b 65%, #1e3a8a 100%);
    border: 1px solid rgba(255, 255, 255, 0.1);
    border-radius: var(--radius-lg);
    padding: 22px 26px 18px 26px;
    margin-bottom: 18px;
    box-shadow: 0 10px 25px -8px rgba(15, 23, 42, 0.4);
    color: #f8fafc;
}

.eng-header-top {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
    padding-bottom: 16px;
    border-bottom: 1px solid rgba(255, 255, 255, 0.1);
}

.eng-brand {
    display: flex;
    align-items: center;
    gap: 14px;
}

.eng-logo {
    width: 46px;
    height: 46px;
    border-radius: 10px;
    background: linear-gradient(135deg, #2563eb, #0284c7);
    border: 1px solid rgba(255, 255, 255, 0.25);
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    box-shadow: 0 4px 12px rgba(37, 99, 235, 0.4);
}

.eng-kicker {
    font-family: var(--font-mono);
    font-size: 0.72rem;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: #93c5fd;
    margin-bottom: 3px;
}

.eng-title {
    margin: 0;
    font-size: 1.45rem;
    font-weight: 700;
    letter-spacing: -0.02em;
    color: #ffffff;
    line-height: 1.2;
}

.eng-subtitle {
    margin: 4px 0 0 0;
    font-size: 0.9rem;
    color: #cbd5e1;
    line-height: 1.4;
}

.eng-pipeline {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
}

.eng-pipe-step {
    font-family: var(--font-mono);
    font-size: 0.75rem;
    color: #e2e8f0;
    background: rgba(255, 255, 255, 0.08);
    border: 1px solid rgba(255, 255, 255, 0.14);
    padding: 5px 10px;
    border-radius: 6px;
    white-space: nowrap;
}

.eng-pipe-arrow {
    color: #64748b;
    font-size: 0.85rem;
}

/* Barra de especificaciones reales del sistema */
.eng-specs-bar {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 12px;
    padding-top: 14px;
}

.eng-spec-item {
    background: rgba(15, 23, 42, 0.45);
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 8px;
    padding: 8px 12px;
}

.eng-spec-label {
    font-size: 0.7rem;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: #94a3b8;
    margin-bottom: 2px;
}

.eng-spec-value {
    font-family: var(--font-mono);
    font-size: 0.86rem;
    font-weight: 600;
    color: #f8fafc;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
}

/* Paneles tipo estación de trabajo */
.panel-card {
    background: var(--bg-surface) !important;
    border: 1px solid var(--border-hairline) !important;
    border-radius: var(--radius-lg) !important;
    padding: 20px !important;
    box-shadow: var(--shadow-card) !important;
}

.panel-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 8px;
    padding-bottom: 12px;
    margin-bottom: 16px;
    border-bottom: 1px solid var(--border-hairline);
}

.panel-code {
    font-family: var(--font-mono);
    font-size: 0.76rem;
    font-weight: 700;
    letter-spacing: 0.05em;
    text-transform: uppercase;
    color: var(--accent);
    margin: 0;
}

.panel-heading {
    margin: 2px 0 0 0;
    font-size: 1.05rem;
    font-weight: 700;
    color: var(--text-primary);
    letter-spacing: -0.01em;
}

.panel-tag {
    font-family: var(--font-mono);
    font-size: 0.74rem;
    font-weight: 600;
    color: var(--text-secondary);
    background: var(--bg-subtle);
    border: 1px solid var(--border-hairline);
    padding: 4px 10px;
    border-radius: 6px;
}

/* Grabador de audio */
#grabador {
    border: 1px dashed var(--border-strong) !important;
    border-radius: var(--radius-md) !important;
    background: var(--bg-subtle) !important;
    padding: 6px !important;
}

/* Consola de estado */
#estado {
    background: var(--bg-subtle);
    border: 1px solid var(--border-hairline);
    border-left: 4px solid var(--accent);
    border-radius: var(--radius-md);
    padding: 12px 14px;
    margin: 8px 0;
    font-size: 0.9rem;
    line-height: 1.55;
}

#estado p {
    margin: 4px 0 !important;
    color: var(--text-primary);
}

/* Banner de modo edición */
#edit_banner {
    background: #fffbeb;
    border: 1px solid #fcd34d;
    border-left: 4px solid #d97706;
    border-radius: var(--radius-md);
    padding: 10px 14px;
    margin-bottom: 12px;
    font-size: 0.9rem;
}

.dark #edit_banner {
    background: rgba(217, 119, 6, 0.14);
    border-color: rgba(245, 158, 11, 0.35);
}

#annul_box {
    background: #fef2f2;
    border: 1px solid #fecaca;
    border-left: 4px solid #dc2626;
    border-radius: var(--radius-md);
    padding: 12px 14px;
    margin-top: 10px;
}

.dark #annul_box {
    background: rgba(220, 38, 38, 0.12);
    border-color: rgba(248, 113, 113, 0.35);
}

/* Campos de formulario */
.panel-card label span,
.panel-card .label-wrap span {
    font-size: 0.84rem !important;
    font-weight: 600 !important;
    color: var(--text-primary) !important;
}

.panel-card input[type="text"],
.panel-card textarea,
.panel-card select,
.panel-card .wrap-inner {
    border-radius: var(--radius-md) !important;
    border-color: var(--border-strong) !important;
    font-size: 0.92rem !important;
    transition: border-color 0.15s ease, box-shadow 0.15s ease !important;
}

.panel-card input[type="text"]:focus,
.panel-card textarea:focus {
    border-color: var(--accent) !important;
    box-shadow: 0 0 0 3px var(--accent-soft) !important;
}

/* Botones de ingeniería */
#guardar, #guardar_cambios {
    background: linear-gradient(180deg, #2563eb 0%, #1d4ed8 100%) !important;
    border: 1px solid #1e40af !important;
    color: #ffffff !important;
    font-weight: 600 !important;
    letter-spacing: 0.01em;
    border-radius: var(--radius-md) !important;
    min-height: 44px !important;
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.15), inset 0 1px 0 rgba(255, 255, 255, 0.18) !important;
    transition: transform 0.1s ease, filter 0.15s ease !important;
}

#guardar:hover, #guardar_cambios:hover {
    filter: brightness(1.06);
    transform: translateY(-1px);
}

#procesar {
    border-radius: var(--radius-md) !important;
    border: 1px solid var(--border-strong) !important;
    font-weight: 600 !important;
    min-height: 42px !important;
}

#limpiar, #cancelar_edicion, #sincronizar_sheets, #restaurar {
    border-radius: var(--radius-md) !important;
    border: 1px solid var(--border-strong) !important;
    font-weight: 500 !important;
    min-height: 44px !important;
}

#anular_abrir, #confirmar_anulacion {
    border-radius: var(--radius-md) !important;
    font-weight: 600 !important;
    min-height: 44px !important;
}

.actions-bar {
    margin-top: 12px;
    padding-top: 16px;
    border-top: 1px solid var(--border-hairline);
}

.table-toolbar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    margin-bottom: 10px;
}

/* Tabla de registros */
.table-card {
    margin-top: 18px;
    width: 100% !important;
    overflow: hidden !important;
}

#registros {
    border: 1px solid var(--border-hairline) !important;
    border-radius: var(--radius-md) !important;
}

/* Responsive */
@media (max-width: 1024px) {
    .main-split-row {
        flex-direction: column !important;
    }
    .main-split-row > .panel-card {
        width: 100% !important;
        flex: none !important;
    }
}

@media (max-width: 640px) {
    .gradio-container {
        padding: 10px !important;
    }
    .eng-header {
        padding: 16px;
    }
    .eng-title {
        font-size: 1.18rem;
    }
    .panel-card {
        padding: 14px !important;
    }
    .panel-card .gr-row,
    .panel-card .row,
    .table-toolbar {
        flex-direction: column !important;
        align-items: stretch !important;
    }
}
</style>
"""


def _fmt(v: Any) -> str:
    """Convierte números y valores a formato de texto limpio para los componentes."""
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    if isinstance(v, (int, float)):
        return str(v)
    if isinstance(v, bool):
        return v
    return str(v).strip()


def _create_field_component(gr: Any, field: Field):
    """Crea el componente Gradio correspondiente al tipo de campo del esquema."""
    label = f"{field.label} *" if field.required else field.label
    desc = field.description or ""

    if field.type == "enum":
        return gr.Dropdown(
            choices=field.options or [],
            value=field.default,
            allow_custom_value=False,
            label=label,
            info=desc,
        )
    if field.type == "text":
        return gr.Textbox(lines=3, label=label, info=desc)
    if field.type == "boolean":
        return gr.Checkbox(
            label=label,
            info=desc,
            value=bool(field.default) if field.default else False,
        )
    if field.type in ("integer", "number"):
        return gr.Textbox(placeholder="número", label=label, info=desc)
    if field.type == "date":
        return gr.Textbox(placeholder="AAAA-MM-DD", label=label, info=desc)
    return gr.Textbox(label=label, info=desc)


_DISPLAY_COLUMNS = [
    ("id", "ID"),
    ("fecha_registro", "Fecha"),
    ("cliente_nombre", "Cliente"),
    ("cliente_telefono", "Teléfono"),
    ("marca", "Marca"),
    ("modelo", "Modelo"),
    ("falla_reportada", "Falla"),
    ("prioridad", "Prioridad"),
    ("estado_atencion", "Estado"),
    ("presupuesto_estimado", "Presupuesto"),
    ("estado_registro", "Registro"),
]


def _format_table_data(
    headers: list[str], rows: list[list[Any]], show_annulled: bool = False
) -> tuple[list[str], list[list[Any]]]:
    """Formatea cabeceras y filas de forma limpia y ordenada para la tabla de la UI."""
    header_set = set(headers)
    if not {"cliente_nombre", "marca", "falla_reportada"}.issubset(header_set):
        return headers, rows

    cols = list(_DISPLAY_COLUMNS)
    if show_annulled and "motivo_anulacion" in header_set:
        cols.append(("motivo_anulacion", "Motivo anulación"))

    idx_map = {h: i for i, h in enumerate(headers)}
    display_headers = [label for key, label in cols if key in idx_map]
    active_keys = [key for key, _ in cols if key in idx_map]

    formatted_rows: list[list[Any]] = []
    for row in rows:
        out_row: list[Any] = []
        for key in active_keys:
            val = row[idx_map[key]] if idx_map[key] < len(row) else ""
            if key == "fecha_registro" and val:
                val = str(val).replace("T", " ")[:16]
            elif key == "presupuesto_estimado" and val != "":
                try:
                    num = float(val)
                    val = str(int(num)) if num.is_integer() else str(num)
                except Exception:
                    pass
            elif key == "estado_registro":
                val = "ANULADO" if str(val).lower() == "anulado" else "Activo"
            out_row.append(val)
        formatted_rows.append(out_row)

    return display_headers, formatted_rows


def _format_history_md(events: list[dict[str, Any]]) -> str:
    """Formatea los eventos de historial de un registro en Markdown legible."""
    if not events:
        return "No hay eventos registrados para este servicio."
    lines: list[str] = []
    for ev in reversed(events):
        ts = ev.get("fecha_hora", "")
        accion = str(ev.get("accion", "")).upper()
        motivo = ev.get("motivo", "")
        cambios = ev.get("campos_modificados", {}) or {}
        detalles = []
        for campo, diff in cambios.items():
            antes = diff.get("antes", "")
            despues = diff.get("despues", "")
            detalles.append(f"`{campo}`: `{antes}` → `{despues}`")
        det_str = "; ".join(detalles) if detalles else "Sin cambios de campos"
        motivo_str = f" | Motivo: *{motivo}*" if motivo else ""
        lines.append(f"- **{accion}** ({ts}){motivo_str}\n  - {det_str}")
    return "\n".join(lines)


def build_ui(schema: FormSchema, filler: FormFiller, stt: SpeechToText):
    """Construye la interfaz de usuario con Gradio según las especificaciones del manual."""
    import gradio as gr

    field_names = [f.name for f in schema.fields]
    components: dict[str, Any] = {}
    csv_file_path = filler.storage.csv_path(schema)
    headers_raw, raw_rows_init = filler.storage.load(schema, incluir_anulados=False)
    headers_init, rows_init = _format_table_data(headers_raw, raw_rows_init, show_annulled=False)
    required_count = sum(1 for f in schema.fields if f.required)

    safe_title = html.escape(schema.title)
    safe_desc = html.escape(schema.description)
    safe_schema_id = html.escape(schema.id)
    safe_csv = html.escape(csv_file_path)

    with gr.Blocks(title="Asistente de catalogación por voz") as demo:
        editing_id = gr.State(value=None)

        gr.HTML(_CUSTOM_CSS)
        gr.HTML(
            f"""
            <header class="eng-header">
                <div class="eng-header-top" style="border-bottom: none; padding-bottom: 0;">
                    <div class="eng-brand">
                        <div class="eng-logo" aria-hidden="true">
                            <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="white" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                                <path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z"></path>
                                <path d="M19 10v2a7 7 0 0 1-14 0v-2"></path>
                                <line x1="12" x2="12" y1="19" y2="22"></line>
                            </svg>
                        </div>
                        <div>
                            <div class="eng-kicker">TALLER DE SERVICIO TÉCNICO • RECEPCIÓN DE CELULARES</div>
                            <h1 class="eng-title">{safe_title}</h1>
                            <p class="eng-subtitle">{safe_desc}</p>
                        </div>
                    </div>
                    <div class="eng-pipeline" aria-label="Pasos de uso">
                        <span class="eng-pipe-step">1. Grabar o escribir</span>
                        <span class="eng-pipe-arrow">&rarr;</span>
                        <span class="eng-pipe-step">2. Revisar datos</span>
                        <span class="eng-pipe-arrow">&rarr;</span>
                        <span class="eng-pipe-step">3. Guardar servicio</span>
                    </div>
                </div>
            </header>
            """
        )

        with gr.Row(equal_height=False, elem_classes=["main-split-row"]):
            # Columna izquierda: captura de voz/texto y estado (scale=1)
            with gr.Column(scale=1, elem_classes=["panel-card"]):
                gr.HTML(
                    """
                    <div class="panel-header">
                        <div>
                            <h2 class="panel-heading">Captura por Voz o Texto</h2>
                        </div>
                        <span class="panel-tag">Asistente</span>
                    </div>
                    """
                )
                audio = gr.Audio(
                    sources=["microphone", "upload"],
                    type="filepath",
                    label="🎤 Grabar descripción",
                    elem_id="grabador",
                )
                with gr.Row():
                    txt_manual = gr.Textbox(
                        label="…o escríbelo",
                        placeholder="Describe el equipo, cliente, falla, prioridad...",
                        lines=1,
                        scale=3,
                        elem_id="texto",
                    )
                    btn_process = gr.Button("Procesar", scale=1, variant="secondary", elem_id="procesar")

                estado = gr.Markdown(
                    "Listo para recibir audio o texto. Pulsa **Grabar**, describe el ingreso y presiona **Stop**.",
                    elem_id="estado",
                )
                transcripcion = gr.Textbox(
                    label="Transcripción acumulada",
                    lines=4,
                    interactive=True,
                    elem_id="transcripcion",
                )
                with gr.Accordion("Salida cruda del LLM (JSON)", open=False, visible=False):
                    raw_llm = gr.Code(language="json", label="JSON recibido", lines=6)

            # Columna derecha: formulario editable (scale=2)
            with gr.Column(scale=2, elem_classes=["panel-card"]):
                gr.HTML(
                    """
                    <div class="panel-header">
                        <div>
                            <h2 class="panel-heading">Ficha de Ingreso del Celular</h2>
                        </div>
                        <span class="panel-tag">* Campos obligatorios</span>
                    </div>
                    """
                )
                edit_banner = gr.Markdown("", visible=False, elem_id="edit_banner")

                # Generar componentes de dos en dos por fila
                fields_list = schema.fields
                for idx in range(0, len(fields_list), 2):
                    with gr.Row():
                        f1 = fields_list[idx]
                        components[f1.name] = _create_field_component(gr, f1)

                        if idx + 1 < len(fields_list):
                            f2 = fields_list[idx + 1]
                            components[f2.name] = _create_field_component(gr, f2)

                txt_edit_reason = gr.Textbox(
                    label="Motivo de edición (opcional)",
                    placeholder="Ej: Diagnóstico al revisar placa",
                    visible=False,
                    elem_id="motivo_edicion",
                )

                with gr.Row(elem_classes=["actions-bar"]):
                    btn_save = gr.Button("💾 Guardar", variant="primary", scale=2, visible=True, elem_id="guardar")
                    btn_clear = gr.Button("🧹 Limpiar", variant="secondary", scale=1, visible=True, elem_id="limpiar")

                    btn_save_changes = gr.Button(
                        "💾 Guardar cambios", variant="primary", scale=2, visible=False, elem_id="guardar_cambios"
                    )
                    btn_cancel_edit = gr.Button(
                        "✖️ Cancelar edición", variant="secondary", scale=1, visible=False, elem_id="cancelar_edicion"
                    )
                    btn_annul_open = gr.Button(
                        "🚫 Anular", variant="stop", scale=1, visible=False, elem_id="anular_abrir"
                    )
                    btn_restore = gr.Button(
                        "♻️ Restaurar", variant="secondary", scale=1, visible=False, elem_id="restaurar"
                    )

                with gr.Column(visible=False, elem_id="annul_box") as annul_box:
                    txt_annul_reason = gr.Textbox(
                        label="Motivo de anulación *",
                        placeholder="Ej: servicio no cobrado, error de registro",
                        elem_id="motivo_anulacion",
                    )
                    with gr.Row():
                        btn_annul_confirm = gr.Button(
                            "Confirmar anulación", variant="stop", elem_id="confirmar_anulacion"
                        )
                        btn_annul_cancel = gr.Button(
                            "Cancelar", variant="secondary", elem_id="cancelar_anulacion"
                        )

                with gr.Accordion("📜 Historial de cambios", open=False):
                    history_md = gr.Markdown(
                        "Selecciona un registro de la tabla inferior para ver su historial.",
                        elem_id="historial_cambios",
                    )

        # Sección inferior: Tabla de registros
        with gr.Column(elem_classes=["panel-card", "table-card"]):
            gr.HTML(
                """
                <div class="panel-header">
                    <div>
                        <h2 class="panel-heading">Lista de Espera y Servicios Registrados</h2>
                    </div>
                    <span class="panel-tag">Haz clic en una fila para editar o anular</span>
                </div>
                """
            )
            with gr.Row(elem_classes=["table-toolbar"]):
                chk_show_annulled = gr.Checkbox(
                    label="Mostrar anulados",
                    value=False,
                    elem_id="mostrar_anulados",
                )
                btn_sync_sheets = gr.Button(
                    "🔄 Sincronizar con Google Sheets",
                    variant="secondary",
                    elem_id="sincronizar_sheets",
                )
            tabla = gr.Dataframe(
                headers=headers_init,
                value=rows_init,
                interactive=False,
                wrap=True,
                max_height=420,
                elem_id="registros",
            )

        input_fields = [components[name] for name in field_names]

        def _load_table(show_annulled: bool):
            headers, rows = filler.storage.load(schema, incluir_anulados=bool(show_annulled))
            disp_headers, disp_rows = _format_table_data(headers, rows, show_annulled=bool(show_annulled))
            return gr.update(value=disp_rows, headers=disp_headers)

        def _mirror_warning() -> str:
            mirror = getattr(filler.storage, "mirror", None)
            if mirror is not None and getattr(mirror, "last_warning", None):
                return f"\n\n⚠️ {mirror.last_warning}"
            return ""

        def _mode_updates(rec_id: str | None, estado_reg: str = "activo"):
            if rec_id is None:
                return (
                    gr.update(value="", visible=False),
                    gr.update(value="", visible=False),
                    gr.update(visible=True),
                    gr.update(visible=True),
                    gr.update(visible=False),
                    gr.update(visible=False),
                    gr.update(visible=False),
                    gr.update(visible=False),
                    gr.update(visible=False),
                    gr.update(value=""),
                )
            if estado_reg == "anulado":
                return (
                    gr.update(value=f"🚫 **VIENDO registro anulado `{rec_id}`** — Restáuralo para volver a editar.", visible=True),
                    gr.update(value="", visible=False),
                    gr.update(visible=False),
                    gr.update(visible=False),
                    gr.update(visible=False),
                    gr.update(visible=True),
                    gr.update(visible=False),
                    gr.update(visible=True),
                    gr.update(visible=False),
                    gr.update(value=""),
                )
            return (
                gr.update(value=f"✏️ **EDITANDO registro `{rec_id}`** — Usa voz, texto o edición manual para actualizar campos.", visible=True),
                gr.update(value="", visible=True),
                gr.update(visible=False),
                gr.update(visible=False),
                gr.update(visible=True),
                gr.update(visible=True),
                gr.update(visible=True),
                gr.update(visible=False),
                gr.update(visible=False),
                gr.update(value=""),
            )

        # Funciones de lógica de eventos
        def on_audio(audio_path, transcript, *vals):
            if not audio_path:
                return (
                    transcript or "",
                    "⚠️ No se ha detectado audio.",
                    "",
                    *vals,
                    None,
                )

            t0 = time.perf_counter()
            try:
                texto = stt.transcribe(audio_path)
            except Exception as exc:
                logger.exception("Error en SpeechToText")
                return (
                    transcript or "",
                    f"❌ Error en STT: {exc}",
                    "",
                    *vals,
                    None,
                )
            dur_stt = time.perf_counter() - t0
            logger.info("STT completado en %.2f s: '%s'", dur_stt, texto)

            if not texto.strip():
                return (
                    transcript or "",
                    "⚠️ No se ha entendido nada. Vuelve a grabar.",
                    "",
                    *vals,
                    None,
                )

            new_transcript = f"{transcript}\n{texto}".strip() if transcript else texto
            current_raw = dict(zip(field_names, vals))
            t1 = time.perf_counter()
            try:
                result = filler.process(texto, current_raw)
            except Exception as exc:
                logger.exception("Error en LLM / FormFiller")
                return (
                    new_transcript,
                    f"❌ Error al procesar datos: {exc}",
                    "",
                    *vals,
                    None,
                )
            dur_llm = time.perf_counter() - t1
            logger.info("Catalogación LLM completada en %.2f s", dur_llm)

            out_vals = [_fmt(result.values.get(name)) for name in field_names]
            status_text = f"🗣️ «{texto}»\n\n{result.status}"

            return (
                new_transcript,
                status_text,
                result.raw_llm,
                *out_vals,
                None,
            )

        def on_text(manual_text, transcript, *vals):
            if not manual_text or not manual_text.strip():
                return (
                    "",
                    transcript or "",
                    "⚠️ Escribe algo antes de pulsar Procesar.",
                    "",
                    *vals,
                )

            texto = manual_text.strip()
            new_transcript = f"{transcript}\n{texto}".strip() if transcript else texto

            current_raw = dict(zip(field_names, vals))
            t0 = time.perf_counter()
            try:
                result = filler.process(texto, current_raw)
            except Exception as exc:
                logger.exception("Error en FormFiller")
                return (
                    "",
                    new_transcript,
                    f"❌ Error al procesar: {exc}",
                    "",
                    *vals,
                )
            dur_llm = time.perf_counter() - t0
            logger.info("Catalogación texto completada en %.2f s", dur_llm)

            out_vals = [_fmt(result.values.get(name)) for name in field_names]
            status_text = f"🗣️ «{texto}»\n\n{result.status}"

            return (
                "",
                new_transcript,
                status_text,
                result.raw_llm,
                *out_vals,
            )

        def on_save(transcript, show_annulled, *vals):
            current_raw = dict(zip(field_names, vals))
            try:
                res = filler.save(current_raw, transcript=transcript or "")
            except Exception as exc:
                logger.exception("Error inesperado al guardar registro")
                rows_upd = _load_table(show_annulled)
                gr.Warning(f"Error al guardar: {exc}")
                return (
                    transcript or "",
                    f"❌ Error inesperado al guardar: {exc}",
                    "",
                    rows_upd,
                    *vals,
                )
            rows_upd = _load_table(show_annulled)

            if res.ok:
                empty = filler.empty_values()
                out_vals = [_fmt(empty.get(name)) for name in field_names]
                gr.Info(res.status)
                return (
                    "",
                    res.status + _mirror_warning(),
                    "",
                    rows_upd,
                    *out_vals,
                )
            gr.Warning(res.status)
            return (
                transcript or "",
                res.status,
                "",
                rows_upd,
                *vals,
            )

        def on_clear(show_annulled):
            empty = filler.empty_values()
            out_vals = [_fmt(empty.get(name)) for name in field_names]
            rows = _load_table(show_annulled)
            return (
                None,
                "",
                "Formulario limpiado.",
                "",
                rows,
                "Selecciona un registro de la tabla inferior para ver su historial.",
                *_mode_updates(None),
                *out_vals,
            )

        def on_select_row(show_annulled, evt):
            headers, raw_rows = filler.storage.load(schema, incluir_anulados=bool(show_annulled))
            row_idx = None if evt is None else (evt.index[0] if isinstance(evt.index, (list, tuple)) else evt.index)
            if row_idx is None or row_idx < 0 or row_idx >= len(raw_rows):
                empty = filler.empty_values()
                return (
                    None,
                    "No se pudo seleccionar la fila.",
                    "Selecciona un registro de la tabla inferior para ver su historial.",
                    *_mode_updates(None),
                    *[_fmt(empty.get(name)) for name in field_names],
                )

            id_col = headers.index("id") if "id" in headers else 0
            rec_id = str(raw_rows[row_idx][id_col])
            record = filler.storage.get(schema, rec_id)
            if record is None:
                empty = filler.empty_values()
                return (
                    None,
                    f"⚠️ No se encontró el registro `{rec_id}`.",
                    "Sin historial.",
                    *_mode_updates(None),
                    *[_fmt(empty.get(name)) for name in field_names],
                )

            estado_reg = record.get("estado_registro", "activo")
            hist_text = _format_history_md(filler.storage.history(schema, rec_id))
            out_vals = [_fmt(record.get(name)) for name in field_names]
            msg = (
                f"🚫 Registro `{rec_id}` anulado (motivo: {record.get('motivo_anulacion', '')})."
                if estado_reg == "anulado"
                else f"✏️ Editando registro `{rec_id}`. Modifica los campos y pulsa **Guardar cambios**."
            )
            return (
                rec_id,
                msg,
                hist_text,
                *_mode_updates(rec_id, estado_reg),
                *out_vals,
            )

        def on_save_changes(rec_id, edit_reason, show_annulled, *vals):
            if not rec_id:
                rows = _load_table(show_annulled)
                return (
                    None,
                    "⚠️ No hay ningún registro en edición.",
                    rows,
                    "",
                    *_mode_updates(None),
                    *vals,
                )

            current_raw = dict(zip(field_names, vals))
            res = filler.update(rec_id, current_raw, motivo=edit_reason or "")
            rows = _load_table(show_annulled)

            if res.ok:
                empty = filler.empty_values()
                out_vals = [_fmt(empty.get(name)) for name in field_names]
                hist_text = _format_history_md(filler.storage.history(schema, rec_id))
                gr.Info(res.status)
                return (
                    None,
                    res.status + _mirror_warning(),
                    rows,
                    hist_text,
                    *_mode_updates(None),
                    *out_vals,
                )

            gr.Warning(res.status)
            hist_text = _format_history_md(filler.storage.history(schema, rec_id))
            return (
                rec_id,
                res.status,
                rows,
                hist_text,
                *_mode_updates(rec_id, "activo"),
                *vals,
            )

        def on_annul_confirm(rec_id, reason, show_annulled):
            if not rec_id:
                rows = _load_table(show_annulled)
                empty = filler.empty_values()
                return (
                    None,
                    "⚠️ No hay registro seleccionado.",
                    rows,
                    "",
                    *_mode_updates(None),
                    *[_fmt(empty.get(name)) for name in field_names],
                )

            res = filler.annul(rec_id, reason or "")
            rows = _load_table(show_annulled)
            hist_text = _format_history_md(filler.storage.history(schema, rec_id))

            if res.ok:
                empty = filler.empty_values()
                gr.Info(res.status)
                return (
                    None,
                    res.status + _mirror_warning(),
                    rows,
                    hist_text,
                    *_mode_updates(None),
                    *[_fmt(empty.get(name)) for name in field_names],
                )

            gr.Warning(res.status)
            rec = filler.storage.get(schema, rec_id) or {}
            return (
                rec_id,
                res.status,
                rows,
                hist_text,
                gr.update(visible=True),
                gr.update(visible=True),
                gr.update(visible=False),
                gr.update(visible=False),
                gr.update(visible=True),
                gr.update(visible=True),
                gr.update(visible=True),
                gr.update(visible=False),
                gr.update(visible=True),
                gr.update(value=reason or ""),
                *[_fmt(rec.get(name)) for name in field_names],
            )

        def on_restore(rec_id, show_annulled):
            if not rec_id:
                rows = _load_table(show_annulled)
                empty = filler.empty_values()
                return (
                    None,
                    "⚠️ No hay registro seleccionado.",
                    rows,
                    "",
                    *_mode_updates(None),
                    *[_fmt(empty.get(name)) for name in field_names],
                )

            res = filler.restore(rec_id)
            rows = _load_table(show_annulled)
            hist_text = _format_history_md(filler.storage.history(schema, rec_id))

            if res.ok:
                empty = filler.empty_values()
                gr.Info(res.status)
                return (
                    None,
                    res.status + _mirror_warning(),
                    rows,
                    hist_text,
                    *_mode_updates(None),
                    *[_fmt(empty.get(name)) for name in field_names],
                )

            gr.Warning(res.status)
            rec = filler.storage.get(schema, rec_id) or {}
            return (
                rec_id,
                res.status,
                rows,
                hist_text,
                *_mode_updates(rec_id, "anulado"),
                *[_fmt(rec.get(name)) for name in field_names],
            )

        def on_toggle_annulled(show_annulled):
            return _load_table(show_annulled)

        def on_sync_sheets():
            mirror = getattr(filler.storage, "mirror", None)
            if mirror is None:
                msg = "ℹ️ Espejo con Google Sheets desactivado (`STORAGE_MIRROR=none`)."
                gr.Info(msg)
                return msg
            try:
                count = mirror.sync_all(schema, filler.storage)
                msg = f"☁️ Sincronización completa con Google Sheets: **{count}** fila(s) enviadas."
                gr.Info(msg)
                return msg
            except Exception as exc:
                logger.exception("Error al sincronizar con Google Sheets")
                msg = f"❌ Error al sincronizar con Google Sheets: {exc}"
                gr.Warning(msg)
                return msg

        def on_load(show_annulled):
            return _load_table(show_annulled)

        mode_outputs = [
            edit_banner,
            txt_edit_reason,
            btn_save,
            btn_clear,
            btn_save_changes,
            btn_cancel_edit,
            btn_annul_open,
            btn_restore,
            annul_box,
            txt_annul_reason,
        ]

        # Conectar eventos
        audio.stop_recording(
            fn=on_audio,
            inputs=[audio, transcripcion] + input_fields,
            outputs=[transcripcion, estado, raw_llm] + input_fields + [audio],
        )
        audio.upload(
            fn=on_audio,
            inputs=[audio, transcripcion] + input_fields,
            outputs=[transcripcion, estado, raw_llm] + input_fields + [audio],
        )

        btn_process.click(
            fn=on_text,
            inputs=[txt_manual, transcripcion] + input_fields,
            outputs=[txt_manual, transcripcion, estado, raw_llm] + input_fields,
        )
        txt_manual.submit(
            fn=on_text,
            inputs=[txt_manual, transcripcion] + input_fields,
            outputs=[txt_manual, transcripcion, estado, raw_llm] + input_fields,
        )

        btn_save.click(
            fn=on_save,
            inputs=[transcripcion, chk_show_annulled] + input_fields,
            outputs=[transcripcion, estado, raw_llm, tabla] + input_fields,
        )

        btn_clear.click(
            fn=on_clear,
            inputs=[chk_show_annulled],
            outputs=[editing_id, transcripcion, estado, raw_llm, tabla, history_md] + mode_outputs + input_fields,
        )

        btn_cancel_edit.click(
            fn=on_clear,
            inputs=[chk_show_annulled],
            outputs=[editing_id, transcripcion, estado, raw_llm, tabla, history_md] + mode_outputs + input_fields,
        )

        on_select_row.__annotations__["evt"] = gr.SelectData

        tabla.select(
            fn=on_select_row,
            inputs=[chk_show_annulled],
            outputs=[editing_id, estado, history_md] + mode_outputs + input_fields,
        )

        btn_save_changes.click(
            fn=on_save_changes,
            inputs=[editing_id, txt_edit_reason, chk_show_annulled] + input_fields,
            outputs=[editing_id, estado, tabla, history_md] + mode_outputs + input_fields,
        )

        btn_annul_open.click(
            fn=lambda: gr.update(visible=True),
            inputs=[],
            outputs=[annul_box],
        )
        btn_annul_cancel.click(
            fn=lambda: (gr.update(visible=False), gr.update(value="")),
            inputs=[],
            outputs=[annul_box, txt_annul_reason],
        )
        btn_annul_confirm.click(
            fn=on_annul_confirm,
            inputs=[editing_id, txt_annul_reason, chk_show_annulled],
            outputs=[editing_id, estado, tabla, history_md] + mode_outputs + input_fields,
        )

        btn_restore.click(
            fn=on_restore,
            inputs=[editing_id, chk_show_annulled],
            outputs=[editing_id, estado, tabla, history_md] + mode_outputs + input_fields,
        )

        chk_show_annulled.change(
            fn=on_toggle_annulled,
            inputs=[chk_show_annulled],
            outputs=[tabla],
        )

        btn_sync_sheets.click(
            fn=on_sync_sheets,
            inputs=[],
            outputs=[estado],
        )

        demo.load(fn=on_load, inputs=[chk_show_annulled], outputs=[tabla])

    return demo
