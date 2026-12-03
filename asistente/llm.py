from __future__ import annotations

import logging
import re
from datetime import date
from typing import TYPE_CHECKING, Any, Protocol

if TYPE_CHECKING:
    from .config import Config

logger = logging.getLogger(__name__)


class ChatBackend(Protocol):
    def generate(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.0,
        max_new_tokens: int | None = None,
    ) -> str:
        ...


class LocalBackend:
    """Backend LLM local ejecutado con transformers y PyTorch."""

    def __init__(self, cfg: Config) -> None:
        self.cfg = cfg
        self._model = None
        self._tokenizer = None

    def _load(self):
        if self._model is not None:
            return self._model, self._tokenizer

        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        device = "cuda" if torch.cuda.is_available() else "cpu"
        precision = torch.float16 if device == "cuda" else torch.float32

        logger.info("Cargando modelo local '%s' en %s...", self.cfg.llm_model, device)
        kwargs: dict[str, Any] = {"token": self.cfg.hf_token}
        if device == "cuda":
            kwargs["device_map"] = "auto"
        try:
            model = AutoModelForCausalLM.from_pretrained(
                self.cfg.llm_model,
                dtype=precision,
                **kwargs,
            )
        except TypeError:
            model = AutoModelForCausalLM.from_pretrained(
                self.cfg.llm_model,
                torch_dtype=precision,
                **kwargs,
            )

        model.eval()
        tokenizer = AutoTokenizer.from_pretrained(self.cfg.llm_model, token=self.cfg.hf_token)

        self._model = model
        self._tokenizer = tokenizer
        return self._model, self._tokenizer

    def generate(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.0,
        max_new_tokens: int | None = None,
    ) -> str:
        import torch

        model, tokenizer = self._load()
        inputs = tokenizer.apply_chat_template(
            messages,
            add_generation_prompt=True,
            return_tensors="pt",
            return_dict=True,
        ).to(model.device)

        input_len = inputs["input_ids"].shape[1]
        tokens_limit = max_new_tokens if max_new_tokens is not None else self.cfg.max_new_tokens

        gen_kwargs: dict[str, Any] = {
            "max_new_tokens": tokens_limit,
            "do_sample": temperature > 0.0,
            "top_k": None,
            "pad_token_id": tokenizer.pad_token_id or tokenizer.eos_token_id,
        }
        if temperature > 0.0:
            gen_kwargs["temperature"] = temperature
            gen_kwargs["top_p"] = 0.9

        with torch.inference_mode():
            out = model.generate(**inputs, **gen_kwargs)

        new_tokens = out[0, input_len:]
        return tokenizer.decode(new_tokens, skip_special_tokens=True).strip()


class ApiBackend:
    """Backend LLM remoto usando Hugging Face InferenceClient."""

    def __init__(self, cfg: Config) -> None:
        self.cfg = cfg
        self._client = None

    def _load(self):
        if self._client is not None:
            return self._client

        if not self.cfg.hf_token:
            raise RuntimeError(
                "HF_TOKEN no está configurado. Define la variable de entorno HF_TOKEN o agrégala a tu archivo .env para usar el backend API."
            )

        from huggingface_hub import InferenceClient

        logger.info("Inicializando Hugging Face InferenceClient con modelo '%s'...", self.cfg.llm_model)
        self._client = InferenceClient(model=self.cfg.llm_model, token=self.cfg.hf_token)
        return self._client

    def generate(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.0,
        max_new_tokens: int | None = None,
    ) -> str:
        client = self._load()
        tokens_limit = max_new_tokens if max_new_tokens is not None else self.cfg.max_new_tokens
        temp = max(temperature, 0.01)

        response = client.chat_completion(
            messages=messages,
            max_tokens=tokens_limit,
            temperature=temp,
        )
        return response.choices[0].message.content or ""


class GeminiBackend:
    """Backend LLM remoto usando la API REST de Google Gemini (sin dependencias extra)."""

    def __init__(self, cfg: Config) -> None:
        self.cfg = cfg

    def generate(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.0,
        max_new_tokens: int | None = None,
    ) -> str:
        import json
        import time
        import urllib.error
        import urllib.request

        if not self.cfg.gemini_api_key:
            raise RuntimeError(
                "GEMINI_API_KEY no está configurado. Define GEMINI_API_KEY en tu archivo .env para usar el backend 'gemini'."
            )

        model_name = self.cfg.gemini_model or "gemini-flash-lite-latest"
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model_name}:generateContent?key={self.cfg.gemini_api_key}"
        )

        system_parts: list[dict[str, str]] = []
        contents: list[dict[str, Any]] = []
        for msg in messages:
            role = msg.get("role", "user")
            text = msg.get("content", "")
            if role == "system":
                system_parts.append({"text": text})
            else:
                gem_role = "model" if role == "assistant" else "user"
                contents.append({"role": gem_role, "parts": [{"text": text}]})

        payload: dict[str, Any] = {
            "contents": contents,
            "generationConfig": {
                "temperature": temperature,
                "maxOutputTokens": max_new_tokens if max_new_tokens is not None else self.cfg.max_new_tokens,
                "responseMimeType": "application/json",
            },
        }
        if system_parts:
            payload["systemInstruction"] = {"parts": system_parts}

        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        body: dict[str, Any] = {}
        for attempt in range(3):
            req = urllib.request.Request(
                url,
                data=data,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=30) as resp:
                    body = json.loads(resp.read().decode("utf-8"))
                break
            except urllib.error.HTTPError as exc:
                detail = exc.read().decode("utf-8", errors="replace")
                if exc.code in (429, 500, 502, 503, 504) and attempt < 2:
                    time.sleep(1.0 * (2 ** attempt))
                    continue
                raise RuntimeError(f"Error HTTP {exc.code} de Gemini API: {detail}") from exc

        candidates = body.get("candidates") or []
        if not candidates:
            return "{}"
        parts = candidates[0].get("content", {}).get("parts") or []
        return "".join(p.get("text", "") for p in parts).strip()


class DemoBackend:
    """Backend para modo demostración y prototipos rápidos sin conexión externa."""

    def __init__(self, cfg: Config) -> None:
        self.cfg = cfg

    def generate(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.0,
        max_new_tokens: int | None = None,
    ) -> str:
        import json

        system_prompt = ""
        user_text = ""
        for m in messages:
            if m.get("role") == "system":
                system_prompt = m.get("content", "")
            elif m.get("role") == "user":
                user_text = m.get("content", "")

        if user_text.startswith("Mensaje del usuario:"):
            user_text = user_text[len("Mensaje del usuario:"):].strip()

        text_lower = user_text.lower()
        extracted: dict[str, Any] = {}

        is_reception = "recepcion_equipos" in system_prompt.lower() or "recepción de equipos" in system_prompt.lower() or "cliente_nombre" in system_prompt
        has_current = "valores ya rellenados: ninguno" not in system_prompt.lower()

        if is_reception:
            # ==========================================
            # FORMULARIO: RECEPCIÓN DE EQUIPOS Y LISTA DE ESPERA
            # ==========================================
            # 1. Nombre del cliente
            name_match = re.search(
                r"(?:cliente(?:\s+es)?|a\s+nombre\s+de|su\s+nombre\s+es|nombre(?:\s+es)?|me\s+llamo|soy|se\s+llama|señor|señora|senor|senora|joven|señorita|propietario|don|doña|dona|vino|para)\s+([a-záéíóúñ]+(?:\s+[a-záéíóúñ]+){0,3})",
                user_text,
                re.IGNORECASE,
            )
            if not name_match:
                # "<Nombre Apellido> trajo/dejó/tiene..." al inicio
                name_match = re.match(
                    r"^([A-ZÁÉÍÓÚÑa-záéíóúñ]+(?:\s+[A-ZÁÉÍÓÚÑa-záéíóúñ]+){0,2})\s+(?:trajo|dejo|dejó|tiene|vino|entrego|entregó)\b",
                    user_text.strip(),
                )
            if not name_match:
                # "... de <Nombre Apellido>"
                name_match = re.search(
                    r"\bde\s+([A-ZÁÉÍÓÚÑ][a-záéíóúñ]+(?:\s+[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+){0,2})\b",
                    user_text,
                )
            if name_match:
                candidate = name_match.group(1).strip()
                # Cortar antes de preposiciones/palabras clave comunes
                candidate = re.split(
                    r"\s+(?:con|por|tiene|trae|trajo|deja|dejo|dejó|dejando|telefono|teléfono|celular|numero|número|su|un|una|el|la|que)\b",
                    candidate,
                    maxsplit=1,
                    flags=re.IGNORECASE,
                )[0].strip()
                if candidate and candidate.lower() not in ("el", "la", "un", "una", "carga", "pantalla", "placa", "agua", "cliente"):
                    extracted["cliente_nombre"] = candidate.title()

            # 2. Teléfono / WhatsApp (6 a 15 dígitos, incluso separados por espacios)
            phone_match = re.search(r"(\+?\d[\d\s-]{5,20}\d)", user_text)
            if phone_match:
                digits = re.sub(r"\D", "", phone_match.group(1))
                if len(digits) >= 6:
                    extracted["cliente_telefono"] = digits if not phone_match.group(1).startswith("+") else f"+{digits}"

            # 3. Tipo de equipo (solo teléfonos celulares)
            if not has_current or "celular" in text_lower or "teléfono" in text_lower or "telefono" in text_lower:
                extracted["tipo_equipo"] = "teléfono celular"

            # 4. Marca
            brand_map = [
                (("apple", "iphone", "ipad"), "Apple"),
                (("samsung", "galaxy"), "Samsung"),
                (("xiaomi", "redmi", "poco"), "Xiaomi"),
                (("motorola", "moto"), "Motorola"),
                (("huawei",), "Huawei"),
                (("honor",), "Honor"),
                (("realme",), "Realme"),
                (("oppo",), "Oppo"),
                (("vivo",), "Vivo"),
                (("zte",), "ZTE"),
                (("nokia",), "Nokia"),
                (("infinix",), "Infinix"),
                (("tecno",), "Tecno"),
                (("oneplus",), "OnePlus"),
                (("pixel", "google"), "Google"),
                (("alcatel",), "Alcatel"),
                (("tcl",), "TCL"),
                (("sony", "xperia"), "Sony"),
                (("lg",), "LG"),
                (("asus", "rog"), "Asus"),
            ]
            for keywords, brand_name in brand_map:
                if any(re.search(rf"\b{re.escape(kw)}\b", text_lower) for kw in keywords):
                    extracted["marca"] = brand_name
                    break

            # 5. Modelo
            iphone_match = re.search(
                r"\biphone\s+(\d+(?:\s*(?:pro\s*max|pro|plus|mini))?|x[rs]?|se(?:\s*\d+)?)\b",
                text_lower,
            )
            galaxy_match = re.search(
                r"\bgalaxy\s+([a-z]?\d+(?:\s*(?:ultra|plus|fe|5g))?)\b",
                text_lower,
            )
            redmi_match = re.search(
                r"\b(redmi(?:\s+note)?\s+\d+(?:\s*(?:pro|plus|s|c))?|poco\s+[a-z]\d+(?:\s*pro)?)\b",
                text_lower,
            )
            moto_match = re.search(
                r"\bmoto\s+([a-z]+\s*\d+(?:\s*(?:pro|plus|power))?)\b",
                text_lower,
            )
            mac_match = re.search(
                r"\bmacbook\s+(pro|air)(?:\s+\d+)?\b",
                text_lower,
            )
            modelo_explicit = re.search(
                r"\bmodelo\s+([a-zA-Z0-9][a-zA-Z0-9\s-]{1,25}?)(?:,|con|que|y|$)",
                user_text,
                re.IGNORECASE,
            )

            if iphone_match:
                variant = " ".join(w.capitalize() for w in iphone_match.group(1).split())
                if variant.upper() in ("XR", "XS", "SE", "X"):
                    variant = variant.upper()
                extracted["modelo"] = f"iPhone {variant}"
            elif "iphone" in text_lower:
                extracted["modelo"] = "iPhone"
            elif galaxy_match:
                extracted["modelo"] = f"Galaxy {galaxy_match.group(1).upper()}"
            elif redmi_match:
                extracted["modelo"] = " ".join(w.capitalize() for w in redmi_match.group(1).split())
            elif moto_match:
                extracted["modelo"] = f"Moto {moto_match.group(1).strip().title()}"
            elif mac_match:
                extracted["modelo"] = f"MacBook {mac_match.group(1).capitalize()}"
            elif "pavilion" in text_lower:
                extracted["modelo"] = "Pavilion"
            elif "thinkpad" in text_lower:
                extracted["modelo"] = "ThinkPad"
            elif "inspiron" in text_lower:
                extracted["modelo"] = "Inspiron"
            elif "ideapad" in text_lower:
                extracted["modelo"] = "IdeaPad"
            elif "vivobook" in text_lower:
                extracted["modelo"] = "VivoBook"
            elif "ps5" in text_lower or "playstation 5" in text_lower:
                extracted["modelo"] = "PlayStation 5"
            elif "ps4" in text_lower or "playstation 4" in text_lower:
                extracted["modelo"] = "PlayStation 4"
            elif modelo_explicit:
                extracted["modelo"] = modelo_explicit.group(1).strip()
            else:
                generic_model = re.search(
                    r"\b(?:samsung|honor|huawei|realme|oppo|vivo|xiaomi|motorola)\s+([a-z]{0,4}\d+[a-z0-9\s]{0,12}?)(?=\s+(?:que|con|para|de|y|por)|,|\.|$)",
                    text_lower,
                )
                if generic_model:
                    extracted["modelo"] = generic_model.group(1).strip().upper()

            # 6. Falla reportada
            if "no enciende" in text_lower or "no prende" in text_lower or "no arranca" in text_lower or "se apag" in text_lower:
                extracted["falla_reportada"] = "No enciende / no da arranque"
            elif any(k in text_lower for k in ("pantalla rota", "pantalla quebrada", "display roto", "pantalla estrellada", "glass roto", "rompió la pantalla", "rompio la pantalla")):
                extracted["falla_reportada"] = "Pantalla rota / display dañado"
            elif any(k in text_lower for k in ("tactil", "táctil", "touch")):
                extracted["falla_reportada"] = "Falla en el táctil / pantalla"
            elif any(k in text_lower for k in ("pantalla azul", "pantalla negra", "no da video", "no da imagen", "sin imagen")):
                extracted["falla_reportada"] = "No da video / pantalla negra"
            elif "se calienta" in text_lower or "recalienta" in text_lower:
                extracted["falla_reportada"] = "Recalienta"
            elif any(k in text_lower for k in ("agua", "mojado", "líquido", "liquido", "humedad")):
                extracted["falla_reportada"] = "Ingreso de líquido / sulfatado"
            elif any(k in text_lower for k in ("no carga", "pin de carga", "bateria", "batería", "no entra el cargador", "se descarga")):
                extracted["falla_reportada"] = "Problema de carga / batería dañada"
            elif any(k in text_lower for k in ("micrófono", "microfono", "altavoz", "parlante", "no se escucha", "no suena")):
                extracted["falla_reportada"] = "Falla de audio / micrófono o parlante"
            elif any(k in text_lower for k in ("señal", "senal", "no lee chip", "sim")):
                extracted["falla_reportada"] = "Sin señal / falla de lectura SIM"
            elif "virus" in text_lower or "lenta" in text_lower or "lento" in text_lower or "formatear" in text_lower or "logo" in text_lower:
                extracted["falla_reportada"] = "Falla de sistema / software"
            else:
                # Extraer texto indicativo (incluye "la falla en realidad es placa", "la falla es ...", etc.)
                falla_match = re.search(
                    r"(?:la\s+falla(?:\s+en\s+realidad)?\s+es|falla\s+de|problema(?:\s+en\s+realidad)?\s+es|problema\s+de|daño\s+en|motivo|porque|que)\s+([^,.]+?)(?=\s+y\s+(?:el\s+)?presupuesto|\s+y\s+(?:la\s+)?prioridad|,|\.|$)",
                    user_text,
                    re.IGNORECASE,
                )
                if falla_match:
                    extracted["falla_reportada"] = falla_match.group(1).strip()

            # 7. Estado físico
            if "rayado" in text_lower:
                extracted["estado_fisico"] = "rayado"
            elif "golpeado" in text_lower or "roto" in text_lower or "quebrado" in text_lower or "abollado" in text_lower:
                extracted["estado_fisico"] = "golpeado / roto"
            elif "incompleto" in text_lower or "sin tapa" in text_lower or "le faltan tornillos" in text_lower:
                extracted["estado_fisico"] = "incompleto"
            elif "mojado" in text_lower or "sulfatado" in text_lower:
                extracted["estado_fisico"] = "mojado / sulfatado"
            elif "desarmado" in text_lower:
                extracted["estado_fisico"] = "desarmado"
            elif not has_current:
                extracted["estado_fisico"] = "bueno"

            # 8. Accesorios incluidos
            if "cargador" in text_lower:
                if "funda" in text_lower:
                    extracted["accesorios"] = "Cargador y funda"
                elif "cable" in text_lower or "mouse" in text_lower:
                    extracted["accesorios"] = "Cargador y mouse"
                else:
                    extracted["accesorios"] = "Cargador original"
            elif "cable de poder" in text_lower:
                extracted["accesorios"] = "Cable de poder"
            elif "sin accesorios" in text_lower:
                extracted["accesorios"] = "Ninguno"

            # 9. Prioridad
            if "urgente" in text_lower or "para hoy" in text_lower:
                extracted["prioridad"] = "urgente"
            elif "alta" in text_lower or "rapido" in text_lower or "rápido" in text_lower:
                extracted["prioridad"] = "alta"
            elif "normal" in text_lower or not has_current:
                extracted["prioridad"] = "normal"

            # 10. Estado en lista de espera
            if "revision" in text_lower or "revisión" in text_lower:
                extracted["estado_atencion"] = "en revisión"
            elif "repuesto" in text_lower:
                extracted["estado_atencion"] = "esperando repuesto"
            elif "reparado" in text_lower or "listo" in text_lower:
                extracted["estado_atencion"] = "reparado"
            elif "entregado" in text_lower:
                extracted["estado_atencion"] = "entregado"
            elif "en espera" in text_lower or not has_current:
                extracted["estado_atencion"] = "en espera"

            # 11. Presupuesto estimado / Adelanto
            pres_match = re.search(
                r"(?:presupuesto|adelanto|costo|precio|cuesta|vale|cobrar|son)\s*(?:es\s+de|es|de)?\s*(\d+(?:[.,]\d+)?)\s*(?:soles|dolares|dólares|usd|pesos|\$|s/)?",
                text_lower,
            )
            if not pres_match:
                pres_match = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:soles|dolares|dólares|usd|pesos|\$|s/)", text_lower)
            if pres_match:
                try:
                    extracted["presupuesto_estimado"] = float(pres_match.group(1).replace(",", "."))
                except ValueError:
                    pass

            # 12. Fecha de ingreso
            if not has_current:
                extracted["fecha_ingreso"] = date.today().isoformat()

        else:
            # ==========================================
            # FORMULARIO ORIGINAL: CATÁLOGO DE PRODUCTOS
            # ==========================================
            if "iphone" in text_lower:
                extracted["nombre"] = "iPhone 13 128 GB" if "13" in text_lower else "iPhone"
                extracted["marca"] = "Apple"
                extracted["categoria"] = "telefonía"
            elif "samsung" in text_lower or "galaxy" in text_lower:
                extracted["nombre"] = "Samsung Galaxy"
                extracted["marca"] = "Samsung"
                extracted["categoria"] = "telefonía"
            elif "silla" in text_lower:
                extracted["nombre"] = "Silla de oficina"
                extracted["categoria"] = "hogar"
            elif "laptop" in text_lower or "portatil" in text_lower or "portátil" in text_lower:
                extracted["nombre"] = "Laptop portátil"
                extracted["categoria"] = "informática"

            # Precio y moneda
            price_match = re.search(r"(\d+(?:[.,]\d+)?)\s*(dólares|dolares|usd|\$|euros|eur|€)", text_lower)
            if price_match:
                val_str = price_match.group(1).replace(",", ".")
                try:
                    extracted["precio"] = float(val_str)
                except ValueError:
                    pass
                curr_str = price_match.group(2)
                if curr_str in ("dólares", "dolares", "usd", "$"):
                    extracted["moneda"] = "USD"
                elif curr_str in ("euros", "eur", "€"):
                    extracted["moneda"] = "EUR"
            else:
                num_match = re.search(r"(?:vendo a|precio|cuesta|por)\s*(\d+(?:[.,]\d+)?)", text_lower)
                if num_match:
                    try:
                        extracted["precio"] = float(num_match.group(1).replace(",", "."))
                    except ValueError:
                        pass

            if "nuevo" in text_lower and "como nuevo" not in text_lower:
                extracted["estado"] = "nuevo"
            elif "como nuevo" in text_lower:
                extracted["estado"] = "como nuevo"
            elif "usado" in text_lower:
                extracted["estado"] = "usado"
            elif "reacondicionado" in text_lower:
                extracted["estado"] = "reacondicionado"
            elif "dañado" in text_lower or "danado" in text_lower:
                extracted["estado"] = "dañado"

            if "tres" in text_lower or " 3 " in text_lower:
                extracted["cantidad"] = 3
            elif "dos" in text_lower or " 2 " in text_lower:
                extracted["cantidad"] = 2

            if "almacén b" in text_lower or "almacen b" in text_lower:
                extracted["ubicacion"] = "Almacén B"

            if "arañazo" in text_lower or "cargador" in text_lower or "pantalla" in text_lower:
                extracted["descripcion"] = "Pantalla con un arañazo, incluye cargador"

        if not extracted:
            return '{"mensaje": "No se encontraron datos estructurados en el texto."}'

        return json.dumps(extracted, ensure_ascii=False)


def make_backend(cfg: Config) -> ChatBackend:
    """Selecciona y retorna la instancia del backend LLM según cfg.llm_backend."""
    backend_type = (cfg.llm_backend or "").strip().lower()
    if backend_type == "local":
        return LocalBackend(cfg)
    if backend_type == "api":
        return ApiBackend(cfg)
    if backend_type == "demo":
        return DemoBackend(cfg)
    if backend_type == "gemini":
        return GeminiBackend(cfg)
    raise ValueError(f"LLM_BACKEND debe ser 'local', 'api', 'demo' o 'gemini', se recibió '{cfg.llm_backend}'")
