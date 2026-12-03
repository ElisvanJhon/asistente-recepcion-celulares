from __future__ import annotations

import csv
import json
import os
import shutil
import tempfile
import time
from contextlib import contextmanager
from datetime import datetime
from typing import TYPE_CHECKING, Any, Optional
from uuid import uuid4

if TYPE_CHECKING:
    from .form import FormSchema

LIFECYCLE_COLUMNS = [
    "estado_registro",
    "fecha_modificacion",
    "fecha_anulacion",
    "motivo_anulacion",
]


class _FileLock:
    """Lock simple por archivo para serializar escrituras locales en CSV/JSONL."""

    def __init__(self, target_path: str, timeout: float = 5.0, poll_interval: float = 0.05) -> None:
        self.lock_path = f"{target_path}.lock"
        self.timeout = timeout
        self.poll_interval = poll_interval
        self._fd: Optional[int] = None

    def acquire(self) -> None:
        deadline = time.monotonic() + self.timeout
        while True:
            try:
                self._fd = os.open(self.lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(self._fd, str(os.getpid()).encode("ascii"))
                return
            except FileExistsError:
                if time.monotonic() >= deadline:
                    raise TimeoutError(f"No se pudo obtener el lock de archivo: {self.lock_path}")
                time.sleep(self.poll_interval)

    def release(self) -> None:
        if self._fd is not None:
            try:
                os.close(self._fd)
            except OSError:
                pass
            self._fd = None
        try:
            if os.path.exists(self.lock_path):
                os.unlink(self.lock_path)
        except OSError:
            pass

    def __enter__(self) -> _FileLock:
        self.acquire()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.release()


class FormStorage:
    """Persistencia de registros en CSV (UTF-8 con BOM) y JSONL con ciclo de vida e historial."""

    def __init__(self, data_dir: str = "data", mirror: Any = None) -> None:
        self.data_dir = data_dir
        self.mirror = mirror
        os.makedirs(self.data_dir, exist_ok=True)

    def csv_path(self, schema: FormSchema) -> str:
        return os.path.join(self.data_dir, f"{schema.id}.csv")

    def jsonl_path(self, schema: FormSchema) -> str:
        return os.path.join(self.data_dir, f"{schema.id}.jsonl")

    def history_path(self, schema: FormSchema) -> str:
        return os.path.join(self.data_dir, f"{schema.id}_historial.jsonl")

    def _expected_headers(self, schema: FormSchema) -> list[str]:
        return ["id", "fecha_registro"] + [f.name for f in schema.fields] + LIFECYCLE_COLUMNS

    @contextmanager
    def _locked(self, schema: FormSchema):
        os.makedirs(self.data_dir, exist_ok=True)
        with _FileLock(self.csv_path(schema)):
            yield

    def _atomic_write_csv(self, csv_file: str, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
        """Escribe todo el CSV de forma atómica usando un archivo temporal y os.replace."""
        parent_dir = os.path.dirname(os.path.abspath(csv_file))
        os.makedirs(parent_dir, exist_ok=True)
        fd, tmp_path = tempfile.mkstemp(prefix=".tmp_", suffix=".csv", dir=parent_dir)
        try:
            with os.fdopen(fd, "w", newline="", encoding="utf-8-sig") as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
                for row in rows:
                    normalized_row = {col: ("" if row.get(col) is None else row.get(col)) for col in fieldnames}
                    writer.writerow(normalized_row)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_path, csv_file)
        except Exception:
            if os.path.exists(tmp_path):
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass
            raise

    def _read_all_dicts_unlocked(self, schema: FormSchema) -> tuple[list[str], list[dict[str, str]]]:
        """Lee el CSV y migra automáticamente si faltan las columnas de ciclo de vida."""
        csv_file = self.csv_path(schema)
        expected = self._expected_headers(schema)

        if not os.path.exists(csv_file) or os.path.getsize(csv_file) == 0:
            return expected, []

        with open(csv_file, "r", newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            current_headers = list(reader.fieldnames or [])
            rows = [dict(r) for r in reader]

        if not current_headers:
            return expected, []

        missing_cols = [col for col in expected if col not in current_headers]
        if missing_cols:
            # Respaldo antes de migrar
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
            backup_path = f"{csv_file}.bak-{stamp}"
            shutil.copy2(csv_file, backup_path)

            migrated_headers = current_headers + [c for c in missing_cols if c not in current_headers]
            # Mantener orden esperado si coincide con los campos del esquema
            if set(migrated_headers) == set(expected):
                migrated_headers = expected

            for r in rows:
                if not r.get("estado_registro"):
                    r["estado_registro"] = "activo"
                for c in ("fecha_modificacion", "fecha_anulacion", "motivo_anulacion"):
                    r.setdefault(c, "")

            self._atomic_write_csv(csv_file, migrated_headers, rows)
            return migrated_headers, rows

        return current_headers, rows

    def _append_history(
        self,
        schema: FormSchema,
        record_id: str,
        accion: str,
        campos_modificados: dict[str, dict[str, Any]],
        motivo: str,
        snapshot: dict[str, Any],
    ) -> dict[str, Any]:
        event = {
            "id_registro": record_id,
            "fecha_hora": datetime.now().isoformat(timespec="seconds"),
            "accion": accion,
            "campos_modificados": campos_modificados,
            "motivo": motivo,
            "snapshot": dict(snapshot),
        }
        hist_file = self.history_path(schema)
        with open(hist_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(event, ensure_ascii=False) + "\n")
        return event

    def _coerce_for_compare(self, field, raw_val: Any) -> Any:
        if raw_val is None or (isinstance(raw_val, str) and not raw_val.strip()):
            return ""
        try:
            return field.coerce(raw_val)
        except Exception:
            return str(raw_val).strip()

    def _validate_record_values(self, schema: FormSchema, values: dict[str, Any]) -> dict[str, Any]:
        cleaned: dict[str, Any] = {}
        errors: list[str] = []
        missing: list[str] = []

        for f in schema.fields:
            raw_val = values.get(f.name)
            if f.is_empty(raw_val):
                if f.required:
                    missing.append(f.label)
                cleaned[f.name] = ""
                continue
            try:
                cleaned[f.name] = f.coerce(raw_val)
            except Exception as exc:
                errors.append(f"{f.label}: {exc}")

        if errors or missing:
            parts: list[str] = []
            if errors:
                parts.append("Errores de validación: " + "; ".join(errors))
            if missing:
                parts.append("Faltan campos obligatorios: " + ", ".join(missing))
            raise ValueError(". ".join(parts))

        return cleaned

    def _notify_mirror(self, schema: FormSchema, record: dict[str, Any]) -> None:
        if self.mirror is not None:
            self.mirror.upsert_record(schema, record)

    def save(self, schema: FormSchema, values: dict[str, Any], transcript: str = "") -> dict[str, Any]:
        os.makedirs(self.data_dir, exist_ok=True)
        record_id = uuid4().hex[:12]
        now_iso = datetime.now().isoformat(timespec="seconds")

        record: dict[str, Any] = {
            "id": record_id,
            "fecha_registro": now_iso,
        }
        for f in schema.fields:
            val = values.get(f.name)
            record[f.name] = "" if val is None else val
        record["estado_registro"] = "activo"
        record["fecha_modificacion"] = ""
        record["fecha_anulacion"] = ""
        record["motivo_anulacion"] = ""

        with self._locked(schema):
            headers, rows = self._read_all_dicts_unlocked(schema)
            rows.append(record)
            self._atomic_write_csv(self.csv_path(schema), headers, rows)

            # JSONL original con transcripción
            jsonl_file = self.jsonl_path(schema)
            json_record = dict(record)
            json_record["transcripcion"] = transcript
            with open(jsonl_file, "a", encoding="utf-8") as f:
                f.write(json.dumps(json_record, ensure_ascii=False) + "\n")

            # Evento en historial
            created_fields = {
                f.name: {"antes": "", "despues": record[f.name]}
                for f in schema.fields
                if record[f.name] != ""
            }
            self._append_history(
                schema=schema,
                record_id=record_id,
                accion="creado",
                campos_modificados=created_fields,
                motivo="",
                snapshot=record,
            )

        self._notify_mirror(schema, record)
        return record

    def get(self, schema: FormSchema, record_id: str) -> Optional[dict[str, Any]]:
        with self._locked(schema):
            _, rows = self._read_all_dicts_unlocked(schema)
        for row in rows:
            if row.get("id") == record_id:
                return row
        return None

    def update(
        self,
        schema: FormSchema,
        record_id: str,
        values: dict[str, Any],
        motivo: str = "",
    ) -> dict[str, Any]:
        validated = self._validate_record_values(schema, values)

        with self._locked(schema):
            headers, rows = self._read_all_dicts_unlocked(schema)
            target_idx = next((i for i, r in enumerate(rows) if r.get("id") == record_id), None)
            if target_idx is None:
                raise ValueError(f"No existe ningún registro con id '{record_id}'.")

            existing = dict(rows[target_idx])
            if existing.get("estado_registro", "activo") == "anulado":
                raise ValueError(f"El registro '{record_id}' está anulado; restáuralo antes de editarlo.")

            campos_modificados: dict[str, dict[str, Any]] = {}
            updated_record = dict(existing)

            for f in schema.fields:
                old_raw = existing.get(f.name, "")
                old_cmp = self._coerce_for_compare(f, old_raw)
                new_val = validated.get(f.name, "")

                if old_cmp != new_val:
                    campos_modificados[f.name] = {
                        "antes": old_cmp,
                        "despues": new_val,
                    }
                    updated_record[f.name] = new_val

            if not campos_modificados:
                # Sin cambios reales: no escribir nada
                return existing

            updated_record["fecha_modificacion"] = datetime.now().isoformat(timespec="seconds")
            rows[target_idx] = updated_record
            self._atomic_write_csv(self.csv_path(schema), headers, rows)

            self._append_history(
                schema=schema,
                record_id=record_id,
                accion="editado",
                campos_modificados=campos_modificados,
                motivo=motivo.strip(),
                snapshot=updated_record,
            )

        self._notify_mirror(schema, updated_record)
        return updated_record

    def annul(self, schema: FormSchema, record_id: str, motivo: str) -> dict[str, Any]:
        motivo_clean = (motivo or "").strip()
        if not motivo_clean:
            raise ValueError("El motivo de anulación es obligatorio.")

        with self._locked(schema):
            headers, rows = self._read_all_dicts_unlocked(schema)
            target_idx = next((i for i, r in enumerate(rows) if r.get("id") == record_id), None)
            if target_idx is None:
                raise ValueError(f"No existe ningún registro con id '{record_id}'.")

            existing = dict(rows[target_idx])
            if existing.get("estado_registro", "activo") == "anulado":
                raise ValueError(f"El registro '{record_id}' ya se encuentra anulado.")

            now_iso = datetime.now().isoformat(timespec="seconds")
            updated_record = dict(existing)
            updated_record["estado_registro"] = "anulado"
            updated_record["fecha_anulacion"] = now_iso
            updated_record["motivo_anulacion"] = motivo_clean
            updated_record["fecha_modificacion"] = now_iso

            rows[target_idx] = updated_record
            self._atomic_write_csv(self.csv_path(schema), headers, rows)

            self._append_history(
                schema=schema,
                record_id=record_id,
                accion="anulado",
                campos_modificados={
                    "estado_registro": {"antes": existing.get("estado_registro", "activo"), "despues": "anulado"},
                    "motivo_anulacion": {"antes": existing.get("motivo_anulacion", ""), "despues": motivo_clean},
                },
                motivo=motivo_clean,
                snapshot=updated_record,
            )

        self._notify_mirror(schema, updated_record)
        return updated_record

    def restore(self, schema: FormSchema, record_id: str, motivo: str = "") -> dict[str, Any]:
        with self._locked(schema):
            headers, rows = self._read_all_dicts_unlocked(schema)
            target_idx = next((i for i, r in enumerate(rows) if r.get("id") == record_id), None)
            if target_idx is None:
                raise ValueError(f"No existe ningún registro con id '{record_id}'.")

            existing = dict(rows[target_idx])
            if existing.get("estado_registro", "activo") == "activo":
                raise ValueError(f"El registro '{record_id}' ya está activo.")

            now_iso = datetime.now().isoformat(timespec="seconds")
            updated_record = dict(existing)
            updated_record["estado_registro"] = "activo"
            updated_record["fecha_anulacion"] = ""
            updated_record["motivo_anulacion"] = ""
            updated_record["fecha_modificacion"] = now_iso

            rows[target_idx] = updated_record
            self._atomic_write_csv(self.csv_path(schema), headers, rows)

            self._append_history(
                schema=schema,
                record_id=record_id,
                accion="restaurado",
                campos_modificados={
                    "estado_registro": {"antes": "anulado", "despues": "activo"},
                },
                motivo=(motivo or "").strip(),
                snapshot=updated_record,
            )

        self._notify_mirror(schema, updated_record)
        return updated_record

    def history(self, schema: FormSchema, record_id: str) -> list[dict[str, Any]]:
        hist_file = self.history_path(schema)
        if not os.path.exists(hist_file):
            return []
        events: list[dict[str, Any]] = []
        with open(hist_file, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    ev = json.loads(line)
                    if ev.get("id_registro") == record_id:
                        events.append(ev)
                except Exception:
                    continue
        return events

    def load(self, schema: FormSchema, incluir_anulados: bool = False) -> tuple[list[str], list[list[Any]]]:
        """Devuelve cabeceras y filas (como listas) en orden inverso (más recientes primero)."""
        with self._locked(schema):
            headers, dict_rows = self._read_all_dicts_unlocked(schema)

        if not incluir_anulados:
            dict_rows = [r for r in dict_rows if r.get("estado_registro", "activo") != "anulado"]

        dict_rows.reverse()
        dict_rows.sort(key=lambda r: str(r.get("fecha_registro", "")), reverse=True)
        data_rows = [[r.get(col, "") for col in headers] for r in dict_rows]
        return headers, data_rows
