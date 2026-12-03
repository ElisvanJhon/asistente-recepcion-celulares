from __future__ import annotations

import builtins
import json
import os
import sys
from pathlib import Path
from typing import Any

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from asistente.config import Config
from asistente.form import FormSchema
from asistente.sheets import SHEET_TAB_NAME, SheetsMirror, make_mirror
from asistente.storage import FormStorage


class FakeWorksheet:
    def __init__(self, title: str) -> None:
        self.title = title
        self.rows: list[list[Any]] = []
        self.fail_on_write: Exception | None = None
        self.transient_failures: list[Exception] = []

    def _maybe_fail(self) -> None:
        if self.transient_failures:
            raise self.transient_failures.pop(0)
        if self.fail_on_write is not None:
            raise self.fail_on_write

    def row_values(self, row_idx: int) -> list[Any]:
        self._maybe_fail()
        idx = row_idx - 1
        if 0 <= idx < len(self.rows):
            return list(self.rows[idx])
        return []

    def col_values(self, col_idx: int) -> list[Any]:
        self._maybe_fail()
        idx = col_idx - 1
        return [r[idx] if idx < len(r) else "" for r in self.rows]

    def update(self, values: list[list[Any]], range_name: str = "A1", value_input_option: str = "RAW") -> None:
        self._maybe_fail()
        assert value_input_option == "RAW"
        start_row = int("".join(ch for ch in range_name if ch.isdigit()) or "1")
        for offset, row_vals in enumerate(values):
            target = (start_row - 1) + offset
            while len(self.rows) <= target:
                self.rows.append([])
            self.rows[target] = list(row_vals)

    def insert_row(self, values: list[Any], index: int = 1, value_input_option: str = "RAW") -> None:
        self._maybe_fail()
        assert value_input_option == "RAW"
        self.rows.insert(index - 1, list(values))

    def clear(self) -> None:
        self._maybe_fail()
        self.rows.clear()


class FakeSpreadsheet:
    def __init__(self) -> None:
        self.sheets: list[FakeWorksheet] = []

    def worksheets(self) -> list[FakeWorksheet]:
        return list(self.sheets)

    def add_worksheet(self, title: str, rows: int = 1000, cols: int = 20) -> FakeWorksheet:
        ws = FakeWorksheet(title)
        self.sheets.append(ws)
        return ws


class FakeGspreadClient:
    def __init__(self, spreadsheet: FakeSpreadsheet | None = None) -> None:
        self.spreadsheet = spreadsheet or FakeSpreadsheet()

    def open_by_key(self, sheet_id: str) -> FakeSpreadsheet:
        return self.spreadsheet


class HttpError(Exception):
    def __init__(self, status_code: int, message: str = "HTTP Error") -> None:
        super().__init__(message)
        self.code = status_code


@pytest.fixture
def recepcion_schema() -> FormSchema:
    return FormSchema.load(str(PROJECT_ROOT / "forms" / "recepcion_equipos.json"))


def _sample_values(nombre: str = "Carlos Mendoza", presupuesto: float = 150.0) -> dict[str, Any]:
    return {
        "cliente_nombre": nombre,
        "cliente_telefono": "987654321",
        "tipo_equipo": "teléfono celular",
        "marca": "Apple",
        "modelo": "iPhone 13",
        "falla_reportada": "No carga",
        "estado_fisico": "bueno",
        "accesorios": "Cargador",
        "prioridad": "normal",
        "estado_atencion": "en espera",
        "presupuesto_estimado": presupuesto,
        "fecha_ingreso": "2026-11-26",
        "observaciones": "Clave secreta 9988",
    }


def test_storage_mirror_none_never_imports_gspread(monkeypatch):
    real_import = builtins.__import__

    def guarded_import(name, *args, **kwargs):
        if name == "gspread" or name.startswith("gspread."):
            raise AssertionError("No debe importarse gspread cuando STORAGE_MIRROR=none")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded_import)
    cfg = Config(storage_mirror="none")
    assert make_mirror(cfg) is None


def test_upsert_by_id_excludes_fields_and_preserves_types(tmp_path, recepcion_schema):
    client = FakeGspreadClient()
    mirror = SheetsMirror(
        credentials_path="fake.json",
        sheet_id="sheet123",
        data_dir=str(tmp_path),
        exclude_fields=["observaciones"],
        base_delay=0.0,
        client_factory=lambda: client,
    )
    storage = FormStorage(data_dir=str(tmp_path), mirror=mirror)

    rec = storage.save(recepcion_schema, _sample_values())
    ws = client.spreadsheet.worksheets()[0]
    assert ws.title == SHEET_TAB_NAME
    headers = ws.rows[0]
    assert "observaciones" not in headers
    assert "estado_registro" in headers
    assert len(ws.rows) == 2

    # Números como números y fecha AAAA-MM-DD
    pres_col = headers.index("presupuesto_estimado")
    fecha_col = headers.index("fecha_ingreso")
    assert isinstance(ws.rows[1][pres_col], (int, float))
    assert ws.rows[1][pres_col] == 150
    assert ws.rows[1][fecha_col] == "2026-11-26"

    # Editar NO duplica filas
    edited_vals = _sample_values(presupuesto=280.5)
    edited_vals["falla_reportada"] = "Placa dañada"
    storage.update(recepcion_schema, rec["id"], edited_vals, motivo="Revisión")
    assert len(ws.rows) == 2
    assert ws.rows[1][pres_col] == 280.5

    # Anular deja estado_registro="anulado" visible en el Sheet
    storage.annul(recepcion_schema, rec["id"], "Error de registro")
    assert len(ws.rows) == 2
    est_col = headers.index("estado_registro")
    mot_col = headers.index("motivo_anulacion")
    assert ws.rows[1][est_col] == "anulado"
    assert ws.rows[1][mot_col] == "Error de registro"


def test_mirror_failure_queues_locally_and_flushes_on_next_save(tmp_path, recepcion_schema):
    client = FakeGspreadClient()
    ws = client.spreadsheet.add_worksheet(SHEET_TAB_NAME)
    mirror = SheetsMirror(
        credentials_path="fake.json",
        sheet_id="sheet123",
        data_dir=str(tmp_path),
        exclude_fields=["observaciones"],
        max_retries=0,
        base_delay=0.0,
        client_factory=lambda: client,
    )
    storage = FormStorage(data_dir=str(tmp_path), mirror=mirror)

    # Provocar fallo en la API
    ws.fail_on_write = ConnectionError("Sin conexión a Google")
    rec1 = storage.save(recepcion_schema, _sample_values("Cliente Uno"))

    # Guardado local debe funcionar sin lanzar excepción
    assert storage.get(recepcion_schema, rec1["id"]) is not None
    assert mirror.last_warning is not None
    assert os.path.exists(mirror.queue_path())

    with open(mirror.queue_path(), "r", encoding="utf-8") as f:
        queued = [json.loads(line) for line in f if line.strip()]
    assert len(queued) == 1
    assert queued[0]["record"]["id"] == rec1["id"]

    # Recuperar la API y guardar un segundo registro -> drena la cola
    ws.fail_on_write = None
    rec2 = storage.save(recepcion_schema, _sample_values("Cliente Dos"))

    assert mirror.last_warning is None
    assert not os.path.exists(mirror.queue_path())
    ids_in_sheet = [r[0] for r in ws.rows[1:]]
    assert rec1["id"] in ids_in_sheet
    assert rec2["id"] in ids_in_sheet
    # El más reciente arriba (rec2 en fila 2)
    assert ws.rows[1][0] == rec2["id"]


def test_retry_exponential_on_429_and_5xx(tmp_path, recepcion_schema):
    client = FakeGspreadClient()
    ws = client.spreadsheet.add_worksheet(SHEET_TAB_NAME)
    ws.transient_failures = [HttpError(429, "Rate limit"), HttpError(503, "Service unavailable")]

    mirror = SheetsMirror(
        credentials_path="fake.json",
        sheet_id="sheet123",
        data_dir=str(tmp_path),
        max_retries=3,
        base_delay=0.0,
        client_factory=lambda: client,
    )
    storage = FormStorage(data_dir=str(tmp_path), mirror=mirror)
    rec = storage.save(recepcion_schema, _sample_values())

    assert mirror.last_warning is None
    assert len(ws.rows) == 2
    assert ws.rows[1][0] == rec["id"]


def test_sync_all_rebuilds_sheet_from_csv(tmp_path, recepcion_schema):
    client = FakeGspreadClient()
    mirror = SheetsMirror(
        credentials_path="fake.json",
        sheet_id="sheet123",
        data_dir=str(tmp_path),
        exclude_fields=["observaciones"],
        base_delay=0.0,
        client_factory=lambda: client,
    )
    # Guardar sin espejo primero
    storage = FormStorage(data_dir=str(tmp_path), mirror=None)
    r1 = storage.save(recepcion_schema, _sample_values("Primero"))
    r2 = storage.save(recepcion_schema, _sample_values("Segundo"))
    storage.annul(recepcion_schema, r1["id"], "Cancelado")

    count = mirror.sync_all(recepcion_schema, storage)
    assert count == 2
    ws = client.spreadsheet.worksheets()[0]
    assert len(ws.rows) == 3  # cabecera + 2 filas
    assert ws.rows[1][0] == r2["id"]  # más reciente arriba
    assert ws.rows[2][0] == r1["id"]


def test_mismatched_headers_do_not_overwrite(tmp_path, recepcion_schema):
    client = FakeGspreadClient()
    ws = client.spreadsheet.add_worksheet(SHEET_TAB_NAME)
    ws.rows = [["col_ajena_1", "col_ajena_2"], ["dato1", "dato2"]]

    mirror = SheetsMirror(
        credentials_path="fake.json",
        sheet_id="sheet123",
        data_dir=str(tmp_path),
        base_delay=0.0,
        client_factory=lambda: client,
    )
    storage = FormStorage(data_dir=str(tmp_path), mirror=None)
    storage.save(recepcion_schema, _sample_values())

    with pytest.raises(ValueError, match="no coinciden"):
        mirror.sync_all(recepcion_schema, storage)

    # La hoja ajena permanece intacta
    assert ws.rows == [["col_ajena_1", "col_ajena_2"], ["dato1", "dato2"]]


def test_daily_tabs_routing_and_sync_all(tmp_path, recepcion_schema):
    client = FakeGspreadClient()
    mirror = SheetsMirror(
        credentials_path="fake.json",
        sheet_id="sheet123",
        data_dir=str(tmp_path),
        exclude_fields=["observaciones"],
        daily_tabs=True,
        base_delay=0.0,
        client_factory=lambda: client,
    )

    r_day1 = {
        "id": "aaa111222333",
        "fecha_registro": "2026-11-26T10:00:00",
        **_sample_values("Cliente Dia 1", 100.0),
        "estado_registro": "activo",
        "fecha_modificacion": "",
        "fecha_anulacion": "",
        "motivo_anulacion": "",
    }
    r_day2 = {
        "id": "bbb111222333",
        "fecha_registro": "2026-11-27T09:30:00",
        **_sample_values("Cliente Dia 2", 200.0),
        "estado_registro": "activo",
        "fecha_modificacion": "",
        "fecha_anulacion": "",
        "motivo_anulacion": "",
    }

    assert mirror.upsert_record(recepcion_schema, r_day1) is True
    assert mirror.upsert_record(recepcion_schema, r_day2) is True

    # Edición del día 1 debe ir a Registros_2026-11-26 sin duplicar en 2026-11-27
    r_day1_edit = dict(r_day1)
    r_day1_edit["presupuesto_estimado"] = 180.0
    assert mirror.upsert_record(recepcion_schema, r_day1_edit) is True

    tabs = {w.title: w for w in client.spreadsheet.worksheets()}
    assert "Registros_2026-11-26" in tabs
    assert "Registros_2026-11-27" in tabs
    assert len(tabs["Registros_2026-11-26"].rows) == 2
    assert len(tabs["Registros_2026-11-27"].rows) == 2

    pres_col = tabs["Registros_2026-11-26"].rows[0].index("presupuesto_estimado")
    assert tabs["Registros_2026-11-26"].rows[1][pres_col] == 180

