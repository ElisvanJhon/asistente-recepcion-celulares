# 📱 Manual de Usuario — Asistente de Recepción de Celulares por Voz

Bienvenido al **Manual de Usuario** del sistema de recepción de equipos celulares y control en lista de espera. Esta guía explica paso a paso cómo operar la aplicación en el día a día del taller.

---

## 1. Cómo iniciar y cerrar el sistema

### Abrir el sistema
1. Abre la carpeta: **`C:\Users\Elisvan\Documents\asistente-de-voz`**.
2. Haz **doble clic** en el archivo **`iniciar.bat`**.
3. Se abrirá una ventana negra de consola y, unos segundos después, **se abrirá automáticamente tu navegador web** en la dirección `http://127.0.0.1:7860`.

> **Importante:** No cierres la ventana negra mientras estés usando el sistema.

### Cerrar el sistema
- Cuando termines tu jornada, simplemente **cierra la ventana negra** (o presiona `Ctrl + C` dentro de ella). Todos los servicios guardados quedan almacenados de forma segura.

---

## 2. Partes de la pantalla

La pantalla está dividida en 3 zonas principales:

1. **Captura por Voz o Texto (panel izquierdo):**
   - **🎤 Grabar descripción:** Botón para grabar con el micrófono o subir un archivo de audio.
   - **…o escríbelo + Procesar:** Casilla alternativa para escribir los datos en texto normal.
   - **Cuadro de estado:** Te informa qué entendió el asistente, qué casillas rellenó y si falta algún dato obligatorio.
   - **Transcripción acumulada:** Muestra el texto de lo que has dictado para el registro actual.
2. **Ficha de Ingreso del Celular (panel derecho):**
   - Contiene los datos del cliente, del celular, la falla, la prioridad, el estado en taller y el presupuesto.
   - Los campos marcados con **`*`** son **obligatorios**.
   - Incluye los botones de acción (**Guardar**, **Limpiar**, **Guardar cambios**, **Anular**, **Restaurar**) y el desplegable **📜 Historial de cambios**.
3. **Lista de Espera y Servicios Registrados (panel inferior):**
   - Tabla con todos los celulares ingresados (los más recientes aparecen arriba).
   - Casilla **Mostrar anulados** y botón **🔄 Sincronizar con Google Sheets**.

---

## 3. Cómo registrar un celular nuevo

### Opción A: Dictando por voz
1. Haz clic en **Grabar** dentro de **🎤 Grabar descripción** *(la primera vez el navegador pedirá permiso para usar el micrófono; pulsa **Permitir**)*.
2. Habla de forma natural indicando quién es el cliente, su teléfono, qué celular trae, qué falla tiene y el presupuesto (si aplica).  
   **Ejemplo:**
   > *"Vino el cliente Luis Ramirez dejando un Xiaomi Redmi Note 11 que no carga, su número es 987654321, trae cargador y le cobramos 180 soles"*
3. Pulsa **Stop / Detener**.
4. En unos segundos, el sistema transcribirá tu voz y **rellenará automáticamente las casillas** de la derecha.

### Opción B: Escribiendo una frase rápida
1. Escribe la descripción en la casilla **…o escríbelo**.
2. Pulsa **Procesar** (o presiona `Enter`).

### Revisar y Guardar
1. Verifica los datos en la **Ficha de Ingreso del Celular**.
2. Si faltó algún dato o quieres corregir algo, puedes **volver a grabar** solo lo que faltó (ej. *"el teléfono es 987654321"*) o **editar directamente** la casilla a mano.
3. Pulsa el botón azul **💾 Guardar**.
   - Si todo está completo, aparecerá el aviso **`💾 Guardado con id ...`**, el formulario se limpiará para el siguiente cliente y el servicio aparecerá inmediatamente en la tabla inferior.
   - Si falta algún campo obligatorio (`*`), el sistema te avisará cuál falta para que lo completes antes de guardar.

---

## 4. Cómo editar o actualizar un servicio ya guardado

Cuando un técnico revisa el equipo y descubre una falla distinta, cambia el presupuesto o avanza el estado del taller:

1. Ve a la tabla inferior (**Lista de Espera y Servicios Registrados**) y haz **clic sobre la fila** del servicio que deseas modificar.
2. Los datos se cargarán en el formulario de la derecha y verás el aviso amarillo:  
   **`✏️ EDITANDO registro <id>`**.
3. Actualiza la información de cualquiera de estas dos formas:
   - **Por voz o texto (cambios parciales):** Di o escribe solo lo que cambió, por ejemplo:  
     > *"la falla en realidad es placa y el presupuesto es 280, pasa a en revisión"*  
     El sistema actualizará únicamente esos campos sin borrar los demás datos del cliente.
   - **Manualmente:** Cambia cualquier casilla o desplegable (por ejemplo, pasar **Estado en lista de espera** a `reparado` o `entregado`).
4. *(Opcional)* Escribe una nota en **Motivo de edición (opcional)**.
5. Pulsa **💾 Guardar cambios** (o **✖️ Cancelar edición** si decides no modificar nada).

---

## 5. Cómo anular o restaurar un servicio

Por seguridad y control del taller, **ningún registro se borra físicamente**. Si un servicio se registró por error o fue cancelado:

### Anular un servicio
1. Haz **clic en la fila** del servicio en la tabla inferior.
2. Pulsa el botón rojo **🚫 Anular**.
3. Escribe el **Motivo de anulación \*** (obligatorio, por ejemplo: *"error de registro"* o *"cliente desistió"*).
4. Pulsa **Confirmar anulación**.
   - El servicio desaparecerá de la vista normal de la tabla local, pero quedará guardado en el archivo e historial.

### Ver servicios anulados y restaurar
1. Encima de la tabla inferior, marca la casilla **Mostrar anulados**.
2. Los servicios anulados aparecerán en la tabla marcados como **`ANULADO`** en la columna *Registro*.
3. Si necesitas reactivar uno, haz clic en su fila y pulsa **♻️ Restaurar**.

---

## 6. Consultar el historial de cambios

1. Haz clic en cualquier fila de la tabla inferior.
2. Abre el desplegable **📜 Historial de cambios** (debajo de los botones del formulario).
3. Verás la lista cronológica de todo lo ocurrido con ese equipo (`CREADO`, `EDITADO`, `ANULADO`, `RESTAURADO`), con fecha, hora, motivo y qué valor tenía antes y después (por ejemplo, si cambió el presupuesto).

---

## 7. Ver los reportes en Excel y en Google Sheets

### En Microsoft Excel (archivo local)
1. Abre la carpeta **`C:\Users\Elisvan\Documents\asistente-de-voz\data\`**.
2. Haz doble clic en **`recepcion_equipos.csv`**. Se abrirá directamente en Excel con todos los registros, tildes y la `ñ` correctas.

### En Google Sheets (vista de solo lectura para recepción)
- Cada vez que creas, editas, anulas o restauras un servicio, el cambio se refleja automáticamente en el Google Sheet compartido.
- **Reportes diarios:** Cada día se crea automáticamente una pestaña con la fecha: **`Registros_AAAA-MM-DD`** (por ejemplo, `Registros_2026-11-26`).
- **Privacidad:** El campo **Observaciones** (donde pueden anotarse claves de desbloqueo del celular) **no** se envía a Google Sheets; queda únicamente en tu PC.
- **Uso por la recepcionista:** La recepcionista debe abrir el enlace compartido con permiso de **Lector** (solo consulta). Cualquier cambio hecho manualmente dentro de Google Sheets no modifica el sistema y se sobrescribe en la siguiente sincronización.
- **Si se cortó el internet:** El sistema guarda todo en tu PC sin errores y encola el envío pendiente para subirlo automáticamente en el siguiente guardado. También puedes pulsar **🔄 Sincronizar con Google Sheets** en la parte inferior para actualizar toda la hoja al instante.

---

## 8. Solución rápida de problemas

| Situación | Qué hacer |
|---|---|
| **Pulso Guardar y no se agrega a la tabla** | Revisa el aviso flotante o el cuadro de estado: te indicará qué campo obligatorio con `*` falta llenar (normalmente *Nombre*, *Teléfono*, *Marca* o *Falla*). |
| **El micrófono no graba** | Verifica en el icono del candado/micrófono de la barra del navegador que diste permiso de micrófono para `127.0.0.1:7860`. |
| **Mensaje de error temporal al procesar voz** | Si hay mucha demanda o un corte breve de internet, espera unos segundos y vuelve a pulsar **Procesar**. |
| **No veo los cambios en Google Sheets** | Pulsa el botón **🔄 Sincronizar con Google Sheets** encima de la tabla para reconstruir las pestañas del día desde tu archivo local. |
