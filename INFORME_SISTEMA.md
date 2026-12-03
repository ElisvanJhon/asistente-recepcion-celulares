# INFORME TÉCNICO Y MANUAL DEL SISTEMA
## Asistente de Catalogación por Voz para Recepción de Equipos y Control en Lista de Espera

**Proyecto:** Asistente de Voz Inteligente con LLM y Whisper  
**Ubicación:** `C:\Users\Elisvan\Documents\asistente-de-voz`  
**Fecha:** Noviembre 2026  
**Versión:** 1.0.0 (Prototipo Funcional)

---

## 1. Resumen Ejecutivo

El presente proyecto implementa un sistema inteligente en Python con interfaz gráfica web (desarrollada en Gradio 5) diseñado para optimizar el proceso de **recepción de equipos electrónicos y computacionales averiados en un taller de servicio técnico**.

Mediante el uso de modelos de Inteligencia Artificial para el reconocimiento automático del habla (**faster-whisper**) y procesamiento de lenguaje natural (**LLMs de Hugging Face** como Qwen 2.5), el sistema permite a un recepcionista o técnico describir el ingreso de un equipo mediante la voz (o texto) y catalogar automáticamente los datos del cliente, características del equipo, fallas detectadas y prioridad, almacenando la información en una **lista de espera persistente en formatos CSV y JSONL**.

---

## 2. Objetivos del Sistema

1. **Agilizar la atención al cliente:** Reducir los tiempos de digitación manual en la recepción de equipos dañados.
2. **Estructuración automática:** Extraer entidades clave (nombres, números telefónicos, marcas, averías, accesorios y estados) a partir de frases en lenguaje natural en español.
3. **Validación estricta:** Comprobar la integridad de los datos (formatos de teléfonos, campos obligatorios, opciones válidas) antes de permitir el guardado.
4. **Persistencia y exportabilidad:** Generar registros compatibles con hojas de cálculo como Microsoft Excel (`UTF-8 con BOM`) y archivos de auditoría con la transcripción exacta (`JSONL`).
5. **Arquitectura desacoplada y adaptable:** Permitir cambiar o ampliar los formularios mediante esquemas JSON sin modificar el código fuente.

---

## 3. Arquitectura y Funcionamiento Técnico

El sistema opera bajo una arquitectura modular donde la lógica de extracción y validación es independiente de la interfaz gráfica y de los componentes de audio.

```
       [ Micrófono ]                 [ Entrada de Texto ]
             │                                │
             ▼                                ▼
   [ asistente/stt.py ]               [ asistente/ui.py ]
   (faster-whisper STT)                 (Interfaz Gradio)
             │                                │
             └───────────────┬────────────────┘
                             ▼
                    [ asistente/form.py ]
               (FormFiller & FormExtractor)
                             │
                             ▼
                    [ asistente/llm.py ]
             (LocalBackend / ApiBackend / Demo)
                             │
                             ▼
                    [ asistente/form.py ]
             (Coerción de Tipos: Field.coerce)
                             │
                             ▼
                  [ asistente/storage.py ]
                        (Persistencia)
                             │
              ┌──────────────┴──────────────┐
              ▼                             ▼
   [ data/<form>.csv ]            [ data/<form>.jsonl ]
  (Compatible con Excel)           (Auditoría y Texto)
```

### 3.1. Flujo de Ejecución Detallado

1. **Captura:** El usuario pulsa el botón de grabación en la interfaz y habla libremente, o escribe la descripción en el campo de texto.
2. **Transcripción:** Si se usó el micrófono, `SpeechToText` procesa el audio con `faster-whisper` aplicando filtros de detección de actividad de voz (VAD) para eliminar ruidos y silencios.
3. **Prompting estructurado:** `FormExtractor` construye un prompt en español que contiene la lista de campos, sus descripciones, opciones válidas, los datos ya rellenados previamente y la fecha actual.
4. **Inferencia con LLM:** El backend LLM genera exclusivamente un objeto JSON a temperatura 0.0 con los campos identificados.
5. **Parseo tolerante:** La función `parse_json_object` extrae el JSON balanceando llaves e ignorando caracteres dentro de cadenas de texto y comillas escapadas.
6. **Coerción y validación:** Cada campo propuesto pasa por `Field.coerce`. Si el valor es válido, se actualiza en pantalla; si es inválido, se reporta el error sin sobrescribir datos correctos previos.
7. **Control visual:** La interfaz muestra en verde los campos actualizados y señala qué campos obligatorios faltan. El usuario puede modificar manualmente cualquier casilla.
8. **Guardado en lista de espera:** Al pulsar **Guardar**, se comprueba que todos los campos requeridos estén completos. Si es así, se genera un ID único de 12 caracteres y se añade la fila a los archivos CSV y JSONL.

---

## 4. Estructura del Código Fuente

A continuación se detalla la función de cada archivo que compone el proyecto:

| Archivo | Responsabilidad Principal |
|---|---|
| [`app.py`](file:///C:/Users/Elisvan/Documents/asistente-de-voz/app.py) | **Punto de entrada CLI:** Configura argumentos de línea de comandos, reconfigura codificación UTF-8 para Windows, valida el esquema JSON antes de cargar modelos y lanza la interfaz web. |
| [`asistente/config.py`](file:///C:/Users/Elisvan/Documents/asistente-de-voz/asistente/config.py) | **Gestión de Configuración:** Carga variables de entorno (`.env`) y provee valores predeterminados para idioma, modelos, rutas y puertos. |
| [`asistente/stt.py`](file:///C:/Users/Elisvan/Documents/asistente-de-voz/asistente/stt.py) | **Módulo Speech-to-Text:** Encapsula `faster-whisper` con carga perezosa (*lazy loading*), detectando automáticamente GPU (CUDA) o CPU (`int8`). |
| [`asistente/llm.py`](file:///C:/Users/Elisvan/Documents/asistente-de-voz/asistente/llm.py) | **Módulo de Lenguaje:** Implementa `LocalBackend` (Transformers/PyTorch), `ApiBackend` (Hugging Face Hub) y `DemoBackend` (extractor sin conexión para presentaciones). |
| [`asistente/form.py`](file:///C:/Users/Elisvan/Documents/asistente-de-voz/asistente/form.py) | **Núcleo de Negocio:** Define clases `Field`, `FormSchema`, `FormExtractor` y `FormFiller`. Implementa normalización de texto, parseo de números/monedas internacionales y validación estricta. |
| [`asistente/storage.py`](file:///C:/Users/Elisvan/Documents/asistente-de-voz/asistente/storage.py) | **Persistencia:** Crea y gestiona los archivos `data/*.csv` (con codificación UTF-8 con BOM para Excel) y `data/*.jsonl`. Lee registros en orden inverso para visualizarlos en pantalla. |
| [`asistente/ui.py`](file:///C:/Users/Elisvan/Documents/asistente-de-voz/asistente/ui.py) | **Interfaz de Usuario:** Construye la aplicación web con componentes de Gradio 5 organizados en dos columnas, enlazando eventos de audio, texto, guardado y limpieza. |
| [`forms/recepcion_equipos.json`](file:///C:/Users/Elisvan/Documents/asistente-de-voz/forms/recepcion_equipos.json) | **Esquema del Formulario:** Especificación declarativa en JSON de los campos de recepción para el taller de soporte técnico. |
| [`iniciar.bat`](file:///C:/Users/Elisvan/Documents/asistente-de-voz/iniciar.bat) | **Lanzador para Windows:** Script en formato ASCII puro que ejecuta el entorno virtual y abre la aplicación en el navegador sin errores de consola. |
| [`tests/test_form.py`](file:///C:/Users/Elisvan/Documents/asistente-de-voz/tests/test_form.py) | **Pruebas Unitarias:** 23 tests automatizados con `pytest` que verifican coerción, parseo numérico, flujo completo y control de errores sin depender de internet ni micrófonos. |

---

## 5. Formulario de Recepción de Equipos y Lista de Espera

El formulario activo ([`forms/recepcion_equipos.json`](file:///C:/Users/Elisvan/Documents/asistente-de-voz/forms/recepcion_equipos.json)) abarca los siguientes campos:

| Campo | Identificador | Tipo | Obligatorio | Opciones / Descripción |
|---|---|---|:---:|---|
| **Nombre del cliente** | `cliente_nombre` | `string` | **Sí** | Nombre completo del dueño del equipo. |
| **Teléfono / WhatsApp** | `cliente_telefono` | `phone` | **Sí** | Número celular de contacto directo. |
| **Tipo de equipo** | `tipo_equipo` | `enum` | **Sí** | `laptop`, `computadora de escritorio`, `teléfono celular`, `tablet`, `impresora`, `consola de videojuegos`, `televisor / monitor`, `otro`. |
| **Marca** | `marca` | `string` | **Sí** | HP, Dell, Lenovo, Apple, Samsung, Asus, Epson, Sony, etc. |
| **Modelo / Nro. Serie** | `modelo` | `string` | No | Modelo específico (ej. *Pavilion 15*, *Inspiron 3520*). |
| **Falla reportada** | `falla_reportada` | `text` | **Sí** | Daño o síntoma indicado (ej. *no enciende*, *pantalla rota*, *recalienta*). |
| **Estado físico** | `estado_fisico` | `enum` | No | `bueno`, `rayado`, `golpeado / roto`, `incompleto`, `mojado / sulfatado`, `desarmado`. |
| **Accesorios incluidos** | `accesorios` | `string` | No | Cargador, cables, funda, mouse o 'ninguno'. |
| **Prioridad** | `prioridad` | `enum` | **Sí** | `normal`, `alta`, `urgente` (por defecto: `normal`). |
| **Estado en lista de espera**| `estado_atencion` | `enum` | **Sí** | `en espera`, `en revisión`, `esperando repuesto`, `reparado`, `entregado`. |
| **Presupuesto / Adelanto** | `presupuesto_estimado` | `number` | No | Monto estimado o adelanto en soles/dólares. |
| **Fecha de recepción** | `fecha_ingreso` | `date` | No | Fecha de entrada en formato ISO (AAAA-MM-DD). |
| **Observaciones** | `observaciones` | `text` | No | Claves de acceso, detalles técnicos o advertencias. |

---

## 6. Alcance del Sistema: Qué SÍ abarca y qué NO abarca

### 6.1. Apartados que SÍ abarca (Incluidos)
* ✅ **Transcripción automática de voz a texto:** Mediante Whisper sin depender de servicios de terceros ni cobros por minuto.
* ✅ **Extracción semántica estructurada:** Reconocimiento de datos dispersos en una oración hablada o escrita.
* ✅ **Modo Demostración / Presentación:** Backend `demo` que permite presentar el sistema en cualquier equipo sin GPU y sin conexión a internet.
* ✅ **Compatibilidad con modelos de lenguaje de vanguardia:** Conexión tanto a modelos locales de Hugging Face (`Qwen/Qwen2.5-1.5B-Instruct`) como a endpoints remotos por API.
* ✅ **Validación robusta:** Detección de errores antes del guardado y protección contra campos vacíos obligatorios.
* ✅ **Control de lista de espera visual:** Tabla interactiva en pantalla con actualización inmediata al guardar.
* ✅ **Exportación compatible con Excel:** Archivos CSV codificados con BOM UTF-8 para visualización directa en Windows.
* ✅ **Auditoría completa:** Archivos JSONL con el texto dictado originalmente por el recepcionista.

### 6.2. Apartados que NO abarca (Límites y Fuera de Alcance)
* ❌ **No tiene síntesis de voz (TTS):** El asistente **no habla** ni lee los datos en voz alta; todas las respuestas son visuales en pantalla (cumpliendo con la especificación original del manual).
* ❌ **No es un chatbot conversacional:** No mantiene diálogos abiertos ni da recomendaciones técnicas de reparación; su única función es catalogar datos estructurados en un formulario.
* ❌ **No realiza facturación electrónica:** No emite comprobantes de pago oficiales (boletas/facturas electrónicas de SUNAT o entes tributarios) ni procesa pasarelas de pago con tarjeta.
* ❌ **No envía mensajes automáticos externos:** Guarda el número telefónico del cliente, pero no incluye pasarela de WhatsApp Business ni envío masivo de SMS para avisar al cliente cuando el equipo esté listo.
* ❌ **No utiliza base de datos relacional cliente-servidor:** Almacena los registros en archivos planos locales (`.csv` y `.jsonl`), no en motores como PostgreSQL o MySQL.
* ❌ **No tiene autenticación multiusuario:** No cuenta con pantalla de login ni gestión de roles (administrador, recepcionista, técnico) con contraseñas.

---

## 7. Guía de Ejecución y Pruebas

### 7.1. Inicio Rápido
1. Diríjase a la carpeta:
   `C:\Users\Elisvan\Documents\asistente-de-voz`
2. Haga doble clic en el archivo:
   **`iniciar.bat`**
3. El sistema se abrirá automáticamente en el navegador en la dirección:
   **`http://127.0.0.1:7860`**

### 7.2. Ejemplo de Prueba de Recepción
* **En el micrófono o en la casilla de texto, ingrese:**
  > *"Vino el cliente Carlos Mendoza con una laptop HP Pavilion que no enciende, trae su cargador, es prioridad urgente, teléfono 987654321 y deja un adelanto de 120 soles"*
* **Resultado:** El sistema catalogará automáticamente:
  * Cliente: `Carlos Mendoza`
  * Teléfono: `987654321`
  * Tipo: `laptop`
  * Marca: `HP`
  * Modelo: `Pavilion`
  * Falla: `No enciende / no da arranque`
  * Accesorios: `Cargador original`
  * Prioridad: `urgente`
  * Estado: `en espera`
  * Presupuesto: `120.0`
* **Acción:** Pulse **"💾 Guardar"** y el registro se añadirá a la lista de espera y al archivo CSV.

---

## 8. Conclusiones y Estado del Proyecto

El sistema se encuentra **completamente operativo, probado y verificado**. Resuelve de forma eficaz el problema de la captura manual de datos en talleres técnicos, reduce errores humanos y proporciona una base de código limpia, modular y fácil de mantener o escalar en el futuro.
