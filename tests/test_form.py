from __future__ import annotations

import csv
import json
import os
import sys
from pathlib import Path
from typing import Any

import pytest

# Asegurar que la raíz del proyecto esté en sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from asistente.form import (
    Field,
    FormExtractor,
    FormFiller,
    FormSchema,
    normalize,
    parse_json_object,
    parse_number,
)
from asistente.storage import FormStorage


class ScriptedLLM:
    """LLM simulado para tests sin descargas ni red."""

    def __init__(self, responses: list[str]) -> None:
        self.responses = list(responses)
        self.calls: list[dict[str, Any]] = []

    def generate(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.0,
        max_new_tokens: int | None = None,
    ) -> str:
        self.calls.append({
            "messages": messages,
            "temperature": temperature,
            "max_new_tokens": max_new_tokens,
        })
        if self.responses:
            return self.responses.pop(0)
        return "{}"


# 1. Carga de todos los JSON en forms/
def test_all_forms_load_without_error():
    forms_dir = PROJECT_ROOT / "forms"
    json_files = list(forms_dir.glob("*.json"))
    assert len(json_files) >= 2
    for json_file in json_files:
        schema = FormSchema.load(str(json_file))
        assert schema.id
        assert len(schema.fields) > 0


# 2. Casos de parse_json_object
def test_parse_json_object_with_markdown_fences():
    text = "```json\n{\"nombre\": \"iPhone\", \"precio\": 450}\n```"
    res = parse_json_object(text)
    assert res == {"nombre": "iPhone", "precio": 450}


def test_parse_json_object_with_brace_in_string():
    text = '{"descripcion": "Contiene una llave } de cierre", "valido": true}'
    res = parse_json_object(text)
    assert res == {"descripcion": "Contiene una llave } de cierre", "valido": True}


def test_parse_json_object_with_escaped_quotes():
    text = '{"texto": "Dijo \\"hola\\" al entrar", "num": 10}'
    res = parse_json_object(text)
    assert res == {"texto": 'Dijo "hola" al entrar', "num": 10}


def test_parse_json_object_no_json():
    text = "Lo siento, no he entendido nada de lo que dijiste."
    assert parse_json_object(text) == {}


def test_parse_json_object_broken_json():
    text = '{"nombre": "iPhone", "precio": 450'
    assert parse_json_object(text) == {}


# 3. parse_number: casos de 4.2
@pytest.mark.parametrize(
    "raw_input,expected",
    [
        (1500, 1500.0),
        ("1.500", 1500.0),
        ("1.500,50", 1500.5),
        ("$ 1,299.99", 1299.99),
        ("12,5 €", 12.5),
        ("1,000,000", 1000000.0),
        ("99.90", 99.9),
    ],
)
def test_parse_number_cases(raw_input, expected):
    assert parse_number(raw_input) == expected


def test_parse_number_rejects_bool():
    with pytest.raises(ValueError):
        parse_number(True)
    with pytest.raises(ValueError):
        parse_number(False)


# 4. Field.coerce
def test_field_coerce_email_dictado():
    field = Field(name="email", label="Email", type="email")
    val = field.coerce("juanperez arroba gmail punto com")
    assert val == "juanperez@gmail.com"


def test_field_coerce_enum_cases():
    field = Field(
        name="categoria",
        label="Categoría",
        type="enum",
        options=["electrónica", "telefonía", "hogar"],
    )
    # Sin tilde y minúscula
    assert field.coerce("electronica") == "electrónica"
    # Mayúsculas
    assert field.coerce("TELEFONIA") == "telefonía"
    # Palabra dentro de texto
    assert field.coerce("es de tipo hogar hoy") == "hogar"


def test_field_coerce_date_iso():
    field = Field(name="fecha", label="Fecha", type="date")
    assert field.coerce("2026-11-05") == "2026-11-05"


def test_field_coerce_integer_float():
    field = Field(name="cant", label="Cantidad", type="integer")
    assert field.coerce(3.0) == 3


def test_field_coerce_invalid_values():
    f_email = Field(name="email", label="Email", type="email")
    with pytest.raises(ValueError):
        f_email.coerce("correo_sin_arroba.com")

    f_enum = Field(name="estado", label="Estado", type="enum", options=["nuevo", "usado"])
    with pytest.raises(ValueError):
        f_enum.coerce("inexistente")

    f_date = Field(name="fecha", label="Fecha", type="date")
    with pytest.raises(ValueError):
        f_date.coerce("ayer")

    f_int = Field(name="cant", label="Cantidad", type="integer")
    with pytest.raises(ValueError):
        f_int.coerce("2,5")

    f_num = Field(name="precio", label="Precio", type="number")
    with pytest.raises(ValueError):
        f_num.coerce("gratis")


# 5. El prompt contiene campos, opciones y valores actuales
def test_prompt_generation_contents():
    schema = FormSchema.load(str(PROJECT_ROOT / "forms" / "catalogo_productos.json"))
    extractor = FormExtractor(backend=None, schema=schema)
    current_vals = {"nombre": "MacBook", "cantidad": 5}
    msgs = extractor.build_messages("tengo una macbook", current_vals)

    system_content = msgs[0]["content"]
    assert '"precio" (Precio; tipo number; obligatorio)' in system_content
    assert "nuevo, como nuevo, usado, reacondicionado, dañado" in system_content
    assert '"MacBook"' in system_content
    assert '"cantidad": 5' in system_content


# 6. Flujo completo con dos llamadas LLM, edición manual y guardado
def test_full_cataloging_workflow(tmp_path):
    schema = FormSchema.load(str(PROJECT_ROOT / "forms" / "catalogo_productos.json"))
    storage = FormStorage(data_dir=str(tmp_path))

    resp1 = """```json
{
  "nombre": "iPhone 13 128 GB",
  "categoria": "telefonía",
  "marca": "Apple",
  "precio": "450",
  "moneda": "dolares",
  "estado": "usado",
  "campo_inventado": 1
}
```"""
    resp2 = """{
  "precio": 420.5,
  "moneda": "USD",
  "descripcion": "Incluye cargador"
}"""

    llm = ScriptedLLM([resp1, resp2])
    extractor = FormExtractor(backend=llm, schema=schema)
    filler = FormFiller(schema=schema, extractor=extractor, storage=storage)

    # 1era llamada
    res1 = filler.process("tengo un iphone 13 usado a 450 dolares", {})
    # 'moneda' falla porque 'dolares' no está en las opciones válidas (USD, EUR, etc.)
    # los otros 5 campos son válidos
    assert len(res1.updated) == 5
    assert res1.values["precio"] == 450.0
    assert any("Moneda" in err for err in res1.errors)
    assert "campo_inventado" not in res1.values
    assert "Formulario completo" in res1.status

    # Edición manual del usuario: cantidad = 2
    ui_state = dict(res1.values)
    ui_state["cantidad"] = 2

    # 2da llamada
    res2 = filler.process("te lo dejo en 420.5 USD con cargador", ui_state)
    assert res2.values["precio"] == 420.5
    assert res2.values["moneda"] == "USD"
    assert res2.values["cantidad"] == 2
    assert '"cantidad": 2' in llm.calls[1]["messages"][0]["content"]
    assert all(c["temperature"] == 0.0 for c in llm.calls)

    # Guardado
    save_res = filler.save(res2.values, transcript="Transcripción completa del diálogo")
    assert save_res.ok
    assert save_res.record is not None

    # Verificar CSV con utf-8-sig
    csv_file = storage.csv_path(schema)
    assert os.path.exists(csv_file)
    with open(csv_file, "r", encoding="utf-8-sig") as f:
        reader = list(csv.DictReader(f))
        assert len(reader) == 1
        assert reader[0]["nombre"] == "iPhone 13 128 GB"
        assert str(reader[0]["cantidad"]) == "2"

    # Verificar JSONL
    jsonl_file = storage.jsonl_path(schema)
    with open(jsonl_file, "r", encoding="utf-8") as f:
        line = f.readline()
        record_json = json.loads(line)
        assert record_json["transcripcion"] == "Transcripción completa del diálogo"

    # Verificar storage.load
    headers, rows = storage.load(schema)
    assert "id" in headers
    assert "fecha_registro" in headers
    assert len(rows) == 1


# 7. Guardado con datos inválidos o incompletos
def test_save_with_invalid_and_missing_data(tmp_path):
    schema = FormSchema.load(str(PROJECT_ROOT / "forms" / "catalogo_productos.json"))
    storage = FormStorage(data_dir=str(tmp_path))
    filler = FormFiller(schema=schema, extractor=None, storage=storage)

    raw_data = {"nombre": "Silla", "precio": "abc"}
    save_res = filler.save(raw_data)

    assert not save_res.ok
    assert any("Precio" in err for err in save_res.errors)
    assert "Categoría" in save_res.missing
    assert "Estado" in save_res.missing
    assert not os.path.exists(storage.csv_path(schema))


# 8. LLM sin coincidencias
def test_llm_responds_without_data():
    schema = FormSchema.load(str(PROJECT_ROOT / "forms" / "catalogo_productos.json"))
    llm = ScriptedLLM(["Lo siento, no entiendo lo que dices."])
    extractor = FormExtractor(backend=llm, schema=schema)
    filler = FormFiller(schema=schema, extractor=extractor, storage=None)

    res = filler.process("bla bla bla", {})
    assert res.updated == []
    assert "No he encontrado" in res.status
