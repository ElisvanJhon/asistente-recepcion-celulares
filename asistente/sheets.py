from __future__ import annotations

import json
import logging
import os
import time
from datetime import date, datetime
from typing import TYPE_CHECKING, Any, Callable, Optional

from .storage import LIFECYCLE_COLUMNS

if TYPE_CHECKING:
    from .config import Config
    from .form import FormSchema
    from .storage import FormStorage

logger = logging.getLogger(__name__)

SHEET_TAB_NAME = "Registros"


def _extract_status_code(exc: Exception) -> Optional[int]:
    resp = getattr(exc, "response", None)
    code = getattr(resp, "status_code", None)
    if isinstance(code, int):
        return code
    code_attr = getattr(exc, "code", None)
    if isinstance(code_attr, int):
        return code_attr
    msg = str(exc)
    for candidate in (429, 500, 502, 503, 504):
        if str(candidate) in msg:
            return candidate
    return None


def _is_retryable(exc: Exception) -> bool:
    code = _extract_status_code(exc)
    if code is not None:
        return code == 429 or 500 <= code < 600
    return False


class SheetsMirror:
    """Espejo unidireccional (app -> Google Sheets) en una sola pestaña 'Registros'."""

    def __init__(
        self,
        credentials_path: str,
        sheet_id: str,
        data_dir: str = "data",
        exclude_fields: Optional[list[str]] = None,
        daily_tabs: bool = False,
        max_retries: int = 3,
        base_delay: float = 0.5,
        client_factory: Optional[Callable[[], Any]] = None,
    ) -> None:
        self.credentials_path = credentials_path
        self.sheet_id = sheet_id
        self.data_dir = data_dir
        self.exclude_fields = set(exclude_fields or ["observaciones"])
        self.daily_tabs = daily_tabs
        self.max_retries = max_retries
        self.base_delay = base_delay
        self._client_factory = client_factory
        self._client: Any = None
        self.last_warning: Optional[str] = None

    def tab_name_for_record(self, record: Optional[dict[str, Any]] = None) -> str:
        """Devuelve 'Registros' o 'Registros_AAAA-MM-DD' si daily_tabs está activo."""
        if not self.daily_tabs:
            return SHEET_TAB_NAME
        raw_date = str((record or {}).get("fecha_registro") or "").strip()[:10]
        if len(raw_date) == 10 and raw_date[4] == "-" and raw_date[7] == "-":
            day_str = raw_date
        else:
            day_str = date.today().isoformat()
        return f"{SHEET_TAB_NAME}_{day_str}"

    def queue_path(self) -> str:
        return os.path.join(self.data_dir, "pendientes_sheet.jsonl")

    def sheet_headers(self, schema: FormSchema) -> list[str]:
        form_cols = [f.name for f in schema.fields if f.name not in self.exclude_fields]
        return ["id", "fecha_registro"] + form_cols + LIFECYCLE_COLUMNS

    def _format_cell(self, schema: FormSchema, col_name: str, raw_val: Any) -> Any:
        if raw_val is None or raw_val == "":
            return ""
        field = schema.get(col_name)
        if field is not None:
            if field.type == "integer":
                try:
                    return int(float(raw_val))
                except Exception:
                    return str(raw_val)
            if field.type == "number":
                try:
                    num = float(raw_val)
                    return int(num) if num.is_integer() else num
                except Exception:
                    return str(raw_val)
            if field.type == "boolean":
                if isinstance(raw_val, bool):
                    return raw_val
                return str(raw_val).strip().lower() in ("true", "1", "si", "sí", "verdadero", "yes")
            if field.type == "date":
                return str(raw_val).strip()[:10]
        return str(raw_val)

    def _format_row(self, schema: FormSchema, record: dict[str, Any], headers: list[str]) -> list[Any]:
        return [self._format_cell(schema, col, record.get(col, "")) for col in headers]

    def _get_client(self):
        if self._client is not None:
            return self._client
        if self._client_factory is not None:
            self._client = self._client_factory()
            return self._client

        import gspread
        from google.oauth2.service_account import Credentials

        scopes = ["https://www.googleapis.com/auth/spreadsheets"]
        creds = Credentials.from_service_account_file(self.credentials_path, scopes=scopes)
        self._client = gspread.authorize(creds)
        return self._client

    def _with_retry(self, fn: Callable[[], Any]) -> Any:
        last_exc: Optional[Exception] = None
        for attempt in range(self.max_retries + 1):
            try:
                return fn()
            except Exception as exc:
                last_exc = exc
                if attempt < self.max_retries and _is_retryable(exc):
                    delay = self.base_delay * (2 ** attempt)
                    logger.warning("Error transitorio en Google Sheets (%s). Reintentando en %.2fs...", exc, delay)
                    time.sleep(delay)
                    continue
                raise
        raise last_exc  # pragma: no cover

    def _get_or_create_worksheet(self, schema: FormSchema, tab_name: str = SHEET_TAB_NAME):
        headers = self.sheet_headers(schema)

        def _op():
            client = self._get_client()
            spreadsheet = client.open_by_key(self.sheet_id)
            worksheets = spreadsheet.worksheets()
            ws = next((w for w in worksheets if getattr(w, "title", "") == tab_name), None)

            if ws is None:
                ws = spreadsheet.add_worksheet(title=tab_name, rows=1000, cols=max(len(headers), 1))
                ws.update(values=[headers], range_name="A1", value_input_option="RAW")
                return ws

            existing_headers = ws.row_values(1)
            if not existing_headers:
                ws.update(values=[headers], range_name="A1", value_input_option="RAW")
            elif list(existing_headers) != headers:
                raise ValueError(
                    f"Las cabeceras de la pestaña '{tab_name}' no coinciden con el formulario "
                    f"(esperadas: {headers}, encontradas: {list(existing_headers)}). No se sobrescribió."
                )
            return ws

        return self._with_retry(_op)

    def _upsert_single_unlocked(self, ws: Any, schema: FormSchema, record: dict[str, Any]) -> None:
        headers = self.sheet_headers(schema)
        row_values = self._format_row(schema, record, headers)
        rec_id = str(record.get("id", ""))

        def _op():
            col_ids = ws.col_values(1)
            row_idx = None
            for idx, val in enumerate(col_ids[1:], start=2):
                if str(val) == rec_id:
                    row_idx = idx
                    break

            if row_idx is not None:
                ws.update(values=[row_values], range_name=f"A{row_idx}", value_input_option="RAW")
            else:
                ws.insert_row(row_values, index=2, value_input_option="RAW")

        self._with_retry(_op)

    def _enqueue(self, schema: FormSchema, record: dict[str, Any]) -> None:
        os.makedirs(self.data_dir, exist_ok=True)
        entry = {
            "schema_id": schema.id,
            "queued_at": datetime.now().isoformat(timespec="seconds"),
            "record": record,
        }
        with open(self.queue_path(), "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def _read_queue(self) -> list[dict[str, Any]]:
        q_file = self.queue_path()
        if not os.path.exists(q_file):
            return []
        items: list[dict[str, Any]] = []
        with open(q_file, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    items.append(json.loads(line))
                except Exception:
                    continue
        return items

    def _write_queue(self, items: list[dict[str, Any]]) -> None:
        q_file = self.queue_path()
        if not items:
            if os.path.exists(q_file):
                os.unlink(q_file)
            return
        os.makedirs(self.data_dir, exist_ok=True)
        with open(q_file, "w", encoding="utf-8") as f:
            for item in items:
                f.write(json.dumps(item, ensure_ascii=False) + "\n")

    def flush_queue(self, schema: FormSchema) -> int:
        """Reintenta enviar los registros encolados para este esquema. Devuelve cuántos se enviaron."""
        items = self._read_queue()
        if not items:
            return 0

        ws_cache: dict[str, Any] = {}
        remaining: list[dict[str, Any]] = []
        sent = 0

        for idx, item in enumerate(items):
            if item.get("schema_id") != schema.id:
                remaining.append(item)
                continue
            try:
                rec = item["record"]
                tab = self.tab_name_for_record(rec)
                if tab not in ws_cache:
                    ws_cache[tab] = self._get_or_create_worksheet(schema, tab_name=tab)
                self._upsert_single_unlocked(ws_cache[tab], schema, rec)
                sent += 1
            except Exception:
                remaining.extend(items[idx:])
                self._write_queue(remaining)
                raise

        self._write_queue(remaining)
        return sent

    def upsert_record(self, schema: FormSchema, record: dict[str, Any]) -> bool:
        """Envía un registro al Sheet sin lanzar excepciones; si falla, lo encola localmente."""
        self.last_warning = None
        try:
            self.flush_queue(schema)
            tab = self.tab_name_for_record(record)
            ws = self._get_or_create_worksheet(schema, tab_name=tab)
            self._upsert_single_unlocked(ws, schema, record)
            return True
        except Exception as exc:
            logger.warning("Fallo al sincronizar registro '%s' con Google Sheets: %s", record.get("id"), exc)
            self._enqueue(schema, record)
            self.last_warning = f"Guardado local OK, pero falló el envío a Google Sheets (en cola): {exc}"
            return False

    def sync_all(self, schema: FormSchema, storage: FormStorage) -> int:
        """Reconstruye las pestañas en el Sheet desde el CSV local (más reciente arriba)."""
        self.last_warning = None
        headers = self.sheet_headers(schema)
        csv_headers, raw_rows = storage.load(schema, incluir_anulados=True)

        dict_rows = [dict(zip(csv_headers, r)) for r in raw_rows]

        grouped: dict[str, list[list[Any]]] = {}
        for row_dict in dict_rows:
            tab = self.tab_name_for_record(row_dict)
            grouped.setdefault(tab, []).append(self._format_row(schema, row_dict, headers))

        if not grouped:
            grouped[self.tab_name_for_record(None)] = []

        total_sent = 0
        for tab_name, formatted_rows in grouped.items():
            ws = self._get_or_create_worksheet(schema, tab_name=tab_name)

            def _op(target_ws=ws, rows_payload=formatted_rows):
                target_ws.clear()
                target_ws.update(values=[headers] + rows_payload, range_name="A1", value_input_option="RAW")

            self._with_retry(_op)
            total_sent += len(formatted_rows)

        # Limpiar pendientes de este esquema tras reconstrucción completa
        pending = [item for item in self._read_queue() if item.get("schema_id") != schema.id]
        self._write_queue(pending)
        return total_sent


def make_mirror(cfg: Config) -> Optional[SheetsMirror]:
    """Crea el espejo según cfg.storage_mirror. Con 'none' no importa gspread."""
    mode = (cfg.storage_mirror or "none").strip().lower()
    if mode == "none":
        return None
    if mode == "sheets":
        if not cfg.google_credentials_path:
            raise ValueError("GOOGLE_CREDENTIALS_PATH es obligatorio cuando STORAGE_MIRROR=sheets.")
        if not cfg.sheet_id:
            raise ValueError("SHEET_ID es obligatorio cuando STORAGE_MIRROR=sheets.")
        return SheetsMirror(
            credentials_path=cfg.google_credentials_path,
            sheet_id=cfg.sheet_id,
            data_dir=cfg.data_dir,
            exclude_fields=cfg.sheet_exclude_fields,
            daily_tabs=cfg.sheet_daily_tabs,
        )
    raise ValueError(f"STORAGE_MIRROR debe ser 'none' o 'sheets', se recibió '{cfg.storage_mirror}'.")
