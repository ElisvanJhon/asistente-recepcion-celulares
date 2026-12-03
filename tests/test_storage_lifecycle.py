from __future__ import annotations

import csv
import glob
import os
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from asistente.form import FormFiller, FormSchema
from asistente.storage import FormStorage, LIFECYCLE_COLUMNS


@pytest.fixture
def recepcion_schema() -> FormSchema:
    return FormSchema.load(str(PROJECT_ROOT / "forms" / "recepcion_equipos.json"))


def _sample_values() -> dict:
    return {
        "cliente_nombre": "Carlos Mendoza",
        "cliente_telefono": "987654321",
        "tipo_equipo": "teléfono celular",
        "marca": "Apple",
        "modelo": "iPhone 13",
        "falla_reportada": "No carga",
        "estado_fisico": "bueno",
        "accesorios": "Ninguno",
        "prioridad": "normal",
        "estado_atencion": "en espera",
        "presupuesto_estimado": 120.0,
        "fecha_ingreso": "2026-11-26",
        "observaciones": "Clave 1234",
    }


def test_save_creates_history_and_get_by_id(tmp_path, recepcion_schema):
    storage = FormStorage(data_dir=str(tmp_path))
    saved = storage.save(recepcion_schema, _sample_values(), transcript="Ingreso inicial")

    assert saved["estado_registro"] == "activo"
    fetched = storage.get(recepcion_schema, saved["id"])
    assert fetched is not None
    assert fetched["cliente_nombre"] == "Carlos Mendoza"

    events = storage.history(recepcion_schema, saved["id"])
    assert len(events) == 1
    assert events[0]["accion"] == "creado"
    assert events[0]["snapshot"]["presupuesto_estimado"] == 120.0


def test_update_records_before_after_and_budget_history(tmp_path, recepcion_schema):
    storage = FormStorage(data_dir=str(tmp_path))
    saved = storage.save(recepcion_schema, _sample_values(), transcript="Ingreso inicial")
    rec_id = saved["id"]

    new_vals = _sample_values()
    new_vals["falla_reportada"] = "Falla en placa base (IC de carga)"
    new_vals["presupuesto_estimado"] = 280.0
    new_vals["estado_atencion"] = "en revisión"

    updated = storage.update(recepcion_schema, rec_id, new_vals, motivo="Diagnóstico técnico")
    assert updated["falla_reportada"] == "Falla en placa base (IC de carga)"
    assert updated["presupuesto_estimado"] == 280.0
    assert updated["fecha_modificacion"] != ""

    events = storage.history(recepcion_schema, rec_id)
    assert len(events) == 2
    edit_ev = events[1]
    assert edit_ev["accion"] == "editado"
    assert edit_ev["motivo"] == "Diagnóstico técnico"
    assert edit_ev["campos_modificados"]["presupuesto_estimado"] == {"antes": 120.0, "despues": 280.0}
    assert edit_ev["campos_modificados"]["falla_reportada"] == {
        "antes": "No carga",
        "despues": "Falla en placa base (IC de carga)",
    }
    assert edit_ev["snapshot"]["presupuesto_estimado"] == 280.0


def test_update_without_real_changes_does_not_write(tmp_path, recepcion_schema):
    storage = FormStorage(data_dir=str(tmp_path))
    saved = storage.save(recepcion_schema, _sample_values(), transcript="Ingreso inicial")
    rec_id = saved["id"]

    # Enviar exactamente los mismos valores (incluso presupuesto como string "120")
    same_vals = _sample_values()
    same_vals["presupuesto_estimado"] = "120"

    res = storage.update(recepcion_schema, rec_id, same_vals, motivo="Sin cambios")
    assert res["fecha_modificacion"] == ""
    events = storage.history(recepcion_schema, rec_id)
    assert len(events) == 1  # Solo el evento "creado"


def test_update_rejects_invalid_or_missing_required_without_modifying(tmp_path, recepcion_schema):
    storage = FormStorage(data_dir=str(tmp_path))
    filler = FormFiller(recepcion_schema, extractor=None, storage=storage)
    saved = storage.save(recepcion_schema, _sample_values(), transcript="Ingreso inicial")
    rec_id = saved["id"]

    # Campo obligatorio vacío
    bad_missing = _sample_values()
    bad_missing["cliente_nombre"] = "   "
    res1 = filler.update(rec_id, bad_missing)
    assert not res1.ok
    assert "Nombre del cliente" in res1.missing

    # Valor inválido en presupuesto y teléfono
    bad_type = _sample_values()
    bad_type["presupuesto_estimado"] = "gratis"
    res2 = filler.update(rec_id, bad_type)
    assert not res2.ok
    assert any("Presupuesto" in e for e in res2.errors)

    # Verificar que el CSV y el historial no se modificaron
    current = storage.get(recepcion_schema, rec_id)
    assert current["cliente_nombre"] == "Carlos Mendoza"
    assert float(current["presupuesto_estimado"]) == 120.0
    assert len(storage.history(recepcion_schema, rec_id)) == 1


def test_annul_requires_reason_hides_by_default_and_restore(tmp_path, recepcion_schema):
    storage = FormStorage(data_dir=str(tmp_path))
    saved = storage.save(recepcion_schema, _sample_values(), transcript="Ingreso inicial")
    rec_id = saved["id"]

    # Anular sin motivo falla
    with pytest.raises(ValueError):
        storage.annul(recepcion_schema, rec_id, "   ")

    # Anular con motivo
    annulled = storage.annul(recepcion_schema, rec_id, "Error de registro")
    assert annulled["estado_registro"] == "anulado"
    assert annulled["motivo_anulacion"] == "Error de registro"
    assert annulled["fecha_anulacion"] != ""

    # Por defecto load() oculta anulados
    _, rows_active = storage.load(recepcion_schema, incluir_anulados=False)
    assert len(rows_active) == 0

    # Con incluir_anulados=True aparece
    _, rows_all = storage.load(recepcion_schema, incluir_anulados=True)
    assert len(rows_all) == 1

    # No se puede editar mientras está anulado
    with pytest.raises(ValueError):
        storage.update(recepcion_schema, rec_id, _sample_values())

    # Restaurar
    restored = storage.restore(recepcion_schema, rec_id, motivo="Cliente regresó")
    assert restored["estado_registro"] == "activo"
    assert restored["motivo_anulacion"] == ""

    _, rows_after_restore = storage.load(recepcion_schema, incluir_anulados=False)
    assert len(rows_after_restore) == 1

    events = storage.history(recepcion_schema, rec_id)
    assert [e["accion"] for e in events] == ["creado", "anulado", "restaurado"]
    assert events[1]["snapshot"]["estado_registro"] == "anulado"


def test_migration_adds_lifecycle_columns_and_creates_backup(tmp_path, recepcion_schema):
    storage = FormStorage(data_dir=str(tmp_path))
    csv_file = storage.csv_path(recepcion_schema)

    # Crear un CSV antiguo sin las columnas de ciclo de vida
    old_headers = ["id", "fecha_registro"] + [f.name for f in recepcion_schema.fields]
    old_row = ["abc123def456", "2026-11-20T10:00:00"] + [str(_sample_values().get(f.name, "")) for f in recepcion_schema.fields]
    with open(csv_file, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(old_headers)
        writer.writerow(old_row)

    headers, rows = storage.load(recepcion_schema)
    for col in LIFECYCLE_COLUMNS:
        assert col in headers
    assert len(rows) == 1

    rec = storage.get(recepcion_schema, "abc123def456")
    assert rec is not None
    assert rec["estado_registro"] == "activo"
    assert rec["cliente_nombre"] == "Carlos Mendoza"

    backups = glob.glob(f"{csv_file}.bak-*")
    assert len(backups) == 1


def test_atomic_write_does_not_truncate_on_exception(tmp_path, recepcion_schema, monkeypatch):
    storage = FormStorage(data_dir=str(tmp_path))
    saved = storage.save(recepcion_schema, _sample_values(), transcript="Ingreso inicial")
    csv_file = storage.csv_path(recepcion_schema)

    with open(csv_file, "r", encoding="utf-8-sig") as f:
        original_content = f.read()

    def failing_replace(src, dst):
        raise OSError("Disco lleno simulado")

    monkeypatch.setattr(os, "replace", failing_replace)

    new_vals = _sample_values()
    new_vals["falla_reportada"] = "Cambio que fallará al escribir"
    with pytest.raises(OSError):
        storage.update(recepcion_schema, saved["id"], new_vals)

    # El CSV original debe estar intacto y sin temporales huérfanos
    with open(csv_file, "r", encoding="utf-8-sig") as f:
        assert f.read() == original_content

    tmp_files = glob.glob(os.path.join(str(tmp_path), ".tmp_*"))
    assert tmp_files == []
