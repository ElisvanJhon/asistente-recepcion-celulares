# Configuración del Espejo en Google Sheets (Solo Lectura para Recepción)

Esta guía explica cómo conectar el asistente de registro de servicios con una hoja de Google Sheets para que la recepcionista pueda consultar en tiempo real los servicios creados, editados o anulados por los técnicos.

> **Importante:** La sincronización es **unidireccional (`app → Google Sheets`)**. El CSV local sigue siendo la fuente de verdad. Cualquier edición hecha manualmente dentro de Google Sheets **no** se lee de vuelta ni modifica el sistema local, y será sobrescrita en la siguiente sincronización o actualización del registro.

---

## Paso 1: Crear un proyecto en Google Cloud
1. Ingresa a [Google Cloud Console](https://console.cloud.google.com/).
2. Haz clic en el selector de proyectos (parte superior izquierda) y selecciona **Proyecto nuevo**.
3. Asigna un nombre (por ejemplo, `taller-celulares-sheets`) y haz clic en **Crear**.

## Paso 2: Activar la API de Google Sheets
1. Con el proyecto seleccionado, ve al menú **APIs y servicios → Biblioteca**.
2. Busca **Google Sheets API**.
3. Haz clic en **Habilitar**.

## Paso 3: Crear la Cuenta de Servicio y descargar la clave JSON
1. Ve a **APIs y servicios → Credenciales** (o **IAM y administración → Cuentas de servicio**).
2. Haz clic en **Crear credenciales → Cuenta de servicio**.
3. Escribe un nombre (por ejemplo, `asistente-taller-mirror`) y haz clic en **Crear y continuar** → **Listo**.
4. Entra a la cuenta de servicio recién creada, ve a la pestaña **Claves** y haz clic en **Agregar clave → Crear clave nueva → JSON**.
5. Se descargará un archivo `.json` (por ejemplo, `credentials_sheets.json`). Guárdalo en una ruta segura (si lo colocas dentro de la carpeta del proyecto, `.gitignore` ya ignora `credentials*.json` y `*service_account*.json` para que **nunca** se suba al repositorio).

## Paso 4: Crear el Google Sheet y configurar permisos
1. Crea una hoja de cálculo nueva en [Google Sheets](https://sheets.google.com/).
2. Copia el **ID del documento** desde la URL del navegador:
   ```text
   https://docs.google.com/spreadsheets/d/ESTE_ES_EL_SHEET_ID/edit
   ```
3. Haz clic en el botón **Compartir** (arriba a la derecha):
   - **Para la aplicación (cuenta de servicio):** pega el correo de la cuenta de servicio (termina en `@...iam.gserviceaccount.com`, lo encuentras en el JSON bajo `"client_email"`) y asígnale el rol de **Editor**.
   - **Para la recepcionista:** agrega su correo de Google y asígnale el rol de **Lector** (**no Editor**, para evitar modificaciones accidentales en el espejo).

## Paso 5: Configurar el archivo `.env`
Edita el archivo `.env` en `C:\Users\Elisvan\Documents\asistente-de-voz\.env` con estos valores:

```dotenv
STORAGE_MIRROR=sheets
GOOGLE_CREDENTIALS_PATH=C:\ruta\segura\credentials_sheets.json
SHEET_ID=PEGA_AQUI_TU_SHEET_ID
SHEET_EXCLUDE_FIELDS=observaciones
```

- `SHEET_EXCLUDE_FIELDS=observaciones` evita subir al Sheet notas sensibles como claves de desbloqueo de los celulares.
- La pestaña se llamará **`Registros`**. Si no existe, el sistema la creará automáticamente con las cabeceras. Si ya existe una pestaña llamada `Registros` con cabeceras distintas, el sistema **no la sobrescribirá** y mostrará un error claro.

## Paso 6: Sincronización inicial o reparación
- Cada vez que se **crea, edita, anula o restaura** un servicio, esa fila se actualiza por `id` en Google Sheets (con los anulados visibles como `estado_registro="anulado"` y ordenados con lo más reciente arriba).
- Si hubo un corte de internet, el cambio se guarda en `data/pendientes_sheet.jsonl` sin bloquear el guardado local y se reintenta en el siguiente guardado.
- Para reconstruir todo el Sheet desde el CSV local en cualquier momento, pulsa el botón **🔄 Sincronizar con Google Sheets** en la parte inferior de la interfaz.
