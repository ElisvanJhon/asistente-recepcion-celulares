from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from datetime import date
from typing import Any, Optional


VALID_TYPES = {
    "string",
    "text",
    "integer",
    "number",
    "date",
    "email",
    "phone",
    "enum",
    "boolean",
}

DIAS_SEMANA = [
    "lunes",
    "martes",
    "miércoles",
    "jueves",
    "viernes",
    "sábado",
    "domingo",
]


def normalize(text: str) -> str:
    """Pasa a minúsculas, quita tildes (NFD sin Mn) y elimina todo lo que no sea \\w o espacio."""
    if not isinstance(text, str):
        text = str(text)
    text = text.lower()
    text = unicodedata.normalize("NFD", text)
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
    # Conserva caracteres alfanuméricos y espacios
    return re.sub(r"[^\w ]+", "", text).strip()


def parse_number(value: Any) -> float:
    """Convierte un valor numérico o cadena a float según las reglas del manual."""
    if isinstance(value, bool):
        raise ValueError("Un valor booleano no es un número válido.")
    if isinstance(value, (int, float)):
        return float(value)

    s = str(value).strip()
    s = re.sub(r"[^\d,.-]", "", s)
    if not re.search(r"\d", s):
        raise ValueError(f"No se encontraron dígitos en '{value}'.")

    # Si hay coma y punto: el último es decimal y el otro es separador de miles
    if "," in s and "." in s:
        last_comma = s.rfind(",")
        last_dot = s.rfind(".")
        if last_comma > last_dot:
            # Punto es miles, coma es decimal
            s = s.replace(".", "").replace(",", ".")
        else:
            # Coma es miles, punto es decimal
            s = s.replace(",", "")
    elif "," in s:
        # Solo coma
        parts = s.split(",")
        if len(parts) == 2 and len(parts[1]) <= 2:
            # Decimal
            s = s.replace(",", ".")
        else:
            # Separador de miles
            s = s.replace(",", "")
    elif "." in s:
        # Solo punto
        dot_count = s.count(".")
        if dot_count > 1 or re.fullmatch(r"-?\d{1,3}\.\d{3}", s):
            # Separador de miles
            s = s.replace(".", "")
        else:
            # Decimal
            pass

    try:
        return float(s)
    except Exception as exc:
        raise ValueError(f"No se pudo parsear el número '{value}': {exc}") from exc


@dataclass
class Field:
    name: str
    label: str
    type: str = "string"
    required: bool = False
    description: str = ""
    options: Optional[list[str]] = None
    default: Any = None

    def __post_init__(self):
        if self.type not in VALID_TYPES:
            raise ValueError(f"Tipo no soportado: '{self.type}'. Válidos: {VALID_TYPES}")
        if self.type == "enum":
            if not self.options or not isinstance(self.options, list):
                raise ValueError(f"El campo enum '{self.name}' debe tener una lista de 'options'.")

    def is_empty(self, v: Any) -> bool:
        if v is None:
            return True
        if isinstance(v, str) and not v.strip():
            return True
        return False

    def coerce(self, value: Any) -> Any:
        if self.is_empty(value):
            raise ValueError(f"El campo '{self.label}' no puede estar vacío.")

        t = self.type
        if t in ("string", "text"):
            val_str = str(value).strip()
            if not val_str:
                raise ValueError("Cadena vacía.")
            return val_str

        if t == "integer":
            num = parse_number(value)
            if not num.is_integer():
                raise ValueError(f"'{value}' no es un número entero válido.")
            return int(num)

        if t == "number":
            num = parse_number(value)
            return round(num, 2)

        if t == "boolean":
            if isinstance(value, bool):
                return value
            s = normalize(str(value))
            if s in ("si", "true", "verdadero", "1", "yes"):
                return True
            if s in ("no", "false", "falso", "0"):
                return False
            raise ValueError(f"'{value}' no es un valor booleano reconocido.")

        if t == "date":
            s = str(value).strip()[:10]
            try:
                d = date.fromisoformat(s)
                return d.isoformat()
            except Exception as exc:
                raise ValueError(f"'{value}' no tiene formato de fecha ISO (AAAA-MM-DD).") from exc

        if t == "email":
            s = str(value).lower()
            s = s.replace(" arroba ", "@").replace(" punto ", ".")
            s = re.sub(r"\s+", "", s)
            if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[a-z]{2,}", s):
                raise ValueError(f"'{value}' no es un correo electrónico válido.")
            return s

        if t == "phone":
            raw_s = str(value).strip()
            # Conservar solo dígitos y '+'
            cleaned = "".join(ch for ch in raw_s if ch.isdigit() or ch == "+")
            digits_only = [ch for ch in cleaned if ch.isdigit()]
            if len(digits_only) < 6:
                raise ValueError(f"'{value}' no es un número telefónico válido (mínimo 6 dígitos).")
            return cleaned

        if t == "enum":
            val_norm = normalize(str(value))
            # 1. Coincidencia normalizada exacta
            for opt in self.options or []:
                if normalize(opt) == val_norm:
                    return opt

            # 2. Opción que aparezca como palabra completa dentro del texto
            words = val_norm.split()
            for opt in self.options or []:
                opt_norm = normalize(opt)
                if opt_norm in words:
                    return opt

            # 3. Opción como subcadena contenida
            for opt in self.options or []:
                opt_norm = normalize(opt)
                if opt_norm and opt_norm in val_norm:
                    return opt

            raise ValueError(f"'{value}' no es válido. Opciones: {', '.join(self.options or [])}")

        raise ValueError(f"Tipo desconocido: '{t}'")


@dataclass
class FormSchema:
    id: str
    title: str
    description: str
    fields: list[Field]

    @classmethod
    def load(cls, path: str) -> FormSchema:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        seen_names = set()
        field_objs: list[Field] = []
        for raw in data.get("fields", []):
            name = raw.get("name")
            if not name:
                raise ValueError("Cada campo debe tener un 'name'.")
            if name in seen_names:
                raise ValueError(f"Nombre de campo duplicado en esquema: '{name}'")
            seen_names.add(name)
            field_objs.append(
                Field(
                    name=name,
                    label=raw.get("label", name),
                    type=raw.get("type", "string"),
                    required=raw.get("required", False),
                    description=raw.get("description", ""),
                    options=raw.get("options"),
                    default=raw.get("default"),
                )
            )

        return cls(
            id=data.get("id", "formulario"),
            title=data.get("title", "Formulario"),
            description=data.get("description", ""),
            fields=field_objs,
        )

    def get(self, name: str) -> Optional[Field]:
        for f in self.fields:
            if f.name == name:
                return f
        return None


def parse_json_object(text: str) -> dict[str, Any]:
    """Elimina fences markdown y extrae el primer objeto JSON balanceado sin romper cadenas."""
    if not text:
        return {}

    cleaned = re.sub(r"```(?:json)?", "", text)
    cleaned = cleaned.replace("```", "")

    start_idx = cleaned.find("{")
    if start_idx == -1:
        return {}

    depth = 0
    in_string = False
    escape_next = False
    end_idx = -1

    for idx in range(start_idx, len(cleaned)):
        char = cleaned[idx]
        if escape_next:
            escape_next = False
            continue
        if char == "\\":
            escape_next = True
            continue
        if char == '"':
            in_string = not in_string
            continue
        if in_string:
            continue

        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                end_idx = idx + 1
                break

    if end_idx == -1 or depth != 0:
        return {}

    candidate = cleaned[start_idx:end_idx]
    try:
        data = json.loads(candidate)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


class FormExtractor:
    """Genera prompts estructurados y extrae campos usando un LLM."""

    def __init__(self, backend, schema: FormSchema) -> None:
        self.backend = backend
        self.schema = schema

    def build_messages(self, utterance: str, current: dict[str, Any]) -> list[dict[str, str]]:
        field_lines = []
        for f in self.schema.fields:
            req_str = "obligatorio" if f.required else "opcional"
            line = f'- "{f.name}" ({f.label}; tipo {f.type}; {req_str}).'
            if f.description:
                line += f" {f.description}."
            if f.type == "enum" and f.options:
                line += f" Opciones: {', '.join(f.options)}."
            field_lines.append(line)

        fields_block = "\n".join(field_lines)

        current_block = (
            json.dumps(current, ensure_ascii=False)
            if current and any(v is not None and v != "" for v in current.values())
            else "ninguno"
        )

        today_date = date.today()
        weekday_name = DIAS_SEMANA[today_date.weekday()]
        today_block = f"{today_date.isoformat()} ({weekday_name})"

        system_prompt = (
            f'Eres un sistema de catalogación de datos. Tu tarea es rellenar el formulario "{self.schema.title}" a partir de lo que dice el usuario.\n\n'
            f"Campos del formulario:\n{fields_block}\n\n"
            f"Valores ya rellenados: {current_block}\n"
            f"Fecha de hoy: {today_block}\n\n"
            "Reglas:\n"
            "- Responde SOLO con un objeto JSON, sin texto adicional ni markdown.\n"
            "- Incluye únicamente los campos que se mencionan o se deducen claramente del mensaje (nuevos o corregidos).\n"
            "- No inventes datos. Si un campo no se menciona, no lo incluyas.\n"
            '- Precios y cantidades como números JSON sin símbolos ni unidades ("mil quinientos" -> 1500, "doce con cincuenta" -> 12.5).\n'
            '- Fechas en formato AAAA-MM-DD (convierte "ayer", "el lunes", etc. usando la fecha de hoy).\n'
            "- Para campos con opciones, usa exactamente una de las opciones.\n"
            "- Emails sin espacios."
        )

        user_prompt = f"Mensaje del usuario: {utterance}"

        return [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

    def extract(self, utterance: str, current: dict[str, Any]) -> tuple[dict[str, Any], str]:
        messages = self.build_messages(utterance, current)
        raw_output = self.backend.generate(messages, temperature=0.0, max_new_tokens=300)
        parsed = parse_json_object(raw_output)
        return parsed, raw_output


@dataclass
class FillResult:
    values: dict[str, Any]
    updated: list[str]
    errors: list[str]
    raw_llm: str
    status: str


@dataclass
class SaveResult:
    ok: bool
    record: Optional[dict[str, Any]]
    errors: list[str]
    missing: list[str]
    status: str


class FormFiller:
    """Lógica desacoplada de procesamiento, coerción y guardado de formularios."""

    def __init__(self, schema: FormSchema, extractor: FormExtractor, storage) -> None:
        self.schema = schema
        self.extractor = extractor
        self.storage = storage

    def empty_values(self) -> dict[str, Any]:
        return {f.name: (f.default if f.default is not None else "") for f in self.schema.fields}

    def clean(self, raw: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
        values: dict[str, Any] = {}
        errors: list[str] = []

        for name, val in raw.items():
            field = self.schema.get(name)
            if not field or field.is_empty(val):
                continue
            try:
                coerced = field.coerce(val)
                values[name] = coerced
            except Exception as exc:
                errors.append(f"{field.label}: {exc}")

        return values, errors

    def missing(self, values: dict[str, Any]) -> list[str]:
        missing_labels: list[str] = []
        for f in self.schema.fields:
            if f.required:
                if f.name not in values or f.is_empty(values[f.name]):
                    missing_labels.append(f.label)
        return missing_labels

    def process(self, utterance: str, raw: dict[str, Any]) -> FillResult:
        current, _ = self.clean(raw)
        proposed, raw_llm = self.extractor.extract(utterance, current)

        ui = dict(raw)
        updated: list[str] = []
        errors: list[str] = []

        for k, v in proposed.items():
            field = self.schema.get(k)
            if not field or v is None:
                continue
            try:
                coerced = field.coerce(v)
                ui[k] = coerced
                updated.append(field.label)
            except Exception as exc:
                errors.append(f"{field.label}: {exc}")

        # Comprobar qué obligatorios faltan tras la actualización
        cleaned_ui, _ = self.clean(ui)
        missing_fields = self.missing(cleaned_ui)

        # Construir mensaje de estado según sección 4.8
        parts: list[str] = []
        if updated:
            parts.append(f"✅ Catalogado: {', '.join(updated)}.")
        else:
            parts.append("⚠️ No he encontrado datos del formulario en lo que has dicho.")

        for err in errors:
            parts.append(f"❌ {err}.")

        if missing_fields:
            parts.append(f"Faltan: {', '.join(missing_fields)}.")
        else:
            parts.append("Formulario completo: revisa y pulsa Guardar.")

        status = "\n".join(parts)
        return FillResult(values=ui, updated=updated, errors=errors, raw_llm=raw_llm, status=status)

    def save(self, raw: dict[str, Any], transcript: str = "") -> SaveResult:
        values, errors = self.clean(raw)
        missing = self.missing(values)

        if errors or missing:
            msg_parts = ["No se ha guardado."]
            if errors:
                for err in errors:
                    msg_parts.append(f"❌ {err}.")
            if missing:
                msg_parts.append(f"Faltan campos obligatorios: {', '.join(missing)}.")
            return SaveResult(
                ok=False,
                record=None,
                errors=errors,
                missing=missing,
                status=" ".join(msg_parts),
            )

        record = self.storage.save(self.schema, values, transcript)
        return SaveResult(
            ok=True,
            record=record,
            errors=[],
            missing=[],
            status=f"💾 Guardado con id {record['id']}.",
        )

    def update(self, record_id: str, raw: dict[str, Any], motivo: str = "") -> SaveResult:
        """Valida los campos y actualiza un registro existente por su id."""
        values, errors = self.clean(raw)
        missing = self.missing(values)

        if errors or missing:
            msg_parts = ["No se han guardado los cambios."]
            if errors:
                for err in errors:
                    msg_parts.append(f"❌ {err}.")
            if missing:
                msg_parts.append(f"Faltan campos obligatorios: {', '.join(missing)}.")
            return SaveResult(
                ok=False,
                record=None,
                errors=errors,
                missing=missing,
                status=" ".join(msg_parts),
            )

        try:
            record = self.storage.update(self.schema, record_id, values, motivo=motivo)
        except ValueError as exc:
            return SaveResult(
                ok=False,
                record=None,
                errors=[str(exc)],
                missing=[],
                status=f"❌ No se pudo actualizar: {exc}",
            )

        return SaveResult(
            ok=True,
            record=record,
            errors=[],
            missing=[],
            status=f"✏️ Cambios guardados para el registro {record_id}.",
        )

    def annul(self, record_id: str, motivo: str) -> SaveResult:
        """Anula lógicamente un registro existente exigiendo un motivo."""
        try:
            record = self.storage.annul(self.schema, record_id, motivo)
        except ValueError as exc:
            return SaveResult(
                ok=False,
                record=None,
                errors=[str(exc)],
                missing=[],
                status=f"❌ No se pudo anular: {exc}",
            )
        return SaveResult(
            ok=True,
            record=record,
            errors=[],
            missing=[],
            status=f"🚫 Registro {record_id} anulado.",
        )

    def restore(self, record_id: str, motivo: str = "") -> SaveResult:
        """Restaura un registro anulado a estado activo."""
        try:
            record = self.storage.restore(self.schema, record_id, motivo=motivo)
        except ValueError as exc:
            return SaveResult(
                ok=False,
                record=None,
                errors=[str(exc)],
                missing=[],
                status=f"❌ No se pudo restaurar: {exc}",
            )
        return SaveResult(
            ok=True,
            record=record,
            errors=[],
            missing=[],
            status=f"♻️ Registro {record_id} restaurado.",
        )
