# Gómez Group Metering para Home Assistant

![Gota con contador](custom_components/gomez_group_metering/brand/icon.png)

[English](README.md) · [Cambios](CHANGELOG.md) · [Seguridad](SECURITY.md) · [Pruebas](CONTRIBUTING.md)

0.1.0-beta.1 · Home Assistant Core 2026.12.2 o posterior · Configuración gráfica

El mínimo incluye la [actualización de seguridad de Core](SECURITY.md#core-2026122-and-json-compatibility). Comprueba la versión antes de instalar manualmente.

Integración no oficial de solo lectura para la [oficina de abonados](https://abonados.gomezgroupmetering.com).
Descubre los suministros de tus viviendas, recupera telelecturas y calcula costes de agua.
No envía lecturas ni realiza gestiones administrativas. La API del portal puede cambiar.

**Estado de la beta.** Las pruebas automatizadas utilizan datos simulados y una base temporal de Recorder.
Quedan pendientes la instalación desde Marketplace y la validación del cliente completo con una cuenta real.
El caso de referencia es agua fría con lecturas diarias. La disponibilidad de calefacción, otros suministros
y lecturas horarias depende del contador y requiere verificación en el portal.

## Instalación

1. En HACS / Marketplace abre el menú de repositorios personalizados.
2. Añade `https://github.com/fherreror/ha-gmg-lecturas-agua` como **Integración**.
3. Selecciona la versión `0.1.0-beta.1`, descárgala y reinicia Home Assistant.
4. Abre **Ajustes → Dispositivos y servicios → Añadir integración** y busca **Gómez Group Metering**.

Para desarrollo local copia exclusivamente `custom_components/gomez_group_metering` en
`/config/custom_components/gomez_group_metering` y reinicia. No requiere YAML ni ayudantes.

## Primera configuración

Introduce **Usuario** y **Contraseña** de la oficina de abonados. Utiliza una entrada por cuenta.
El asistente comprueba las credenciales y abre **Sincronización**. La primera descarga descubre todas las
viviendas, suministros y contadores de esa cuenta. Puede tardar más que una actualización normal.

Para empezar, deja los valores predeterminados y comprueba la fecha de la última lectura.
Después elige el histórico, configura las tarifas y activa la importación si quieres utilizar Energía.

### Sincronización

Para modificar estos valores abre **Ajustes → Dispositivos y servicios → Gómez Group Metering → Configurar → Sincronización**.

| Campo | Valor inicial | Efecto |
| --- | --- | --- |
| Actualización diaria | Activada | Una consulta programada al día. Al desactivarla siguen disponibles la carga inicial y los botones. |
| Hora local de actualización | 05:30 | Usa la zona horaria de Home Assistant. No determina cuándo publica datos el proveedor. |
| Importar estadísticas externas de agua y coste | Desactivado | Necesita Recorder activo. Los sensores funcionan sin importar estadísticas. |
| Días de histórico inicial | 365 | Entre 1 y 1.827 días, incluido hoy. Los datos disponibles pueden cubrir menos tiempo. |
| Fecha inicial opcional | Vacía | Sustituye al número de días. Admite desde hoy hasta 1.826 días atrás. Si ya hay una fecha guardada, marca **Borrar la fecha inicial y usar el número de días** y guarda. |
| Suministros | Todos | Aparece en Opciones tras el descubrimiento. Vacío incluye también los suministros futuros. Una selección explícita limita la descarga a esos suministros. |

La cuenta se llama **GMG**. Cada suministro muestra «Facturación» y cada contador muestra «Contador».
Para personalizarlos por separado, abre cada dispositivo y pulsa el lápiz. El selector de tarifas usa el nombre del suministro.
Al ampliar el intervalo, guarda los cambios y pulsa **Sincronizar histórico**. Reducirlo no borra los datos ya importados.
Este intervalo se usa para la primera descarga de cada contador y la sincronización completa.
Con las estadísticas activadas, guardar una tarifa recalcula los costes a partir de las lecturas en caché.

### Botones y recuperación

| Botón de la cuenta | Cuándo usarlo |
| --- | --- |
| Actualizar datos | Para descubrir cambios y revisar al menos los últimos 14 días. Si falta más tiempo, retrocede hasta la última lectura válida. |
| Sincronizar histórico | Para volver a consultar el intervalo configurado, en bloques de hasta 200 días por contador, con dos segundos entre bloques. |

Las dos acciones comparten un bloqueo y una espera mínima de cinco minutos. Un límite del proveedor puede prolongarla.
La caché local permite restaurar los datos al reiniciar. Si se perdió una actualización programada, la integración intenta recuperarla.
No hay sondeo cada hora. En contadores compatibles se consulta como máximo el último día anterior a hoy con lectura disponible.

## Tarifas de agua

En **Configurar → Añadir o sustituir una tarifa** se muestran las tarifas guardadas.
La beta ofrece esta opción para suministros cuyo nombre contiene «agua» y cuya unidad es m³ o equivalente.

| Campo | Qué introducir |
| --- | --- |
| Suministro de agua | El suministro al que se aplica la cuota, aunque tenga varios contadores. |
| Vigente desde | Primer día de aplicación. La tarifa sigue vigente hasta la siguiente fecha. |
| Precio por m³ con impuestos (EUR) | Precio final de un metro cúbico. Se admite coma o punto decimal. |
| Cuota fija mensual con impuestos (EUR) | Suma de conceptos fijos por mes. Si el recibo es bimestral, divide la parte fija entre dos. Usa 0 si no hay cuota. |

Ambos importes admiten valores entre 0 y 100.000. Para una subida, añade otra fecha.
Para corregir un importe, repite el suministro y la fecha. Los días anteriores a la primera tarifa quedan sin valorar.
Para reconstruir costes anteriores, añade las tarifas que correspondan a esos periodos y sincroniza el histórico.

**Ejemplo ficticio.** Con 1,20 €/m³ y 18 € fijos por bimestre, introduce 1,20 y 9.
En un mes de 30 días la parte fija es 0,30 €/día. Un consumo de 0,150 m³ añade 0,18 €, hasta 0,48 € ese día.

La cuota fija se reparte entre los días naturales de cada mes y se cobra una vez por suministro.
El coste variable usa la tarifa correspondiente a la fecha de la lectura.
La previsión extrapola el consumo medio medido al periodo previsto y suma las cuotas mensuales.
Requiere fechas comunes, lectura inicial válida, lecturas posteriores y una tarifa uniforme durante el periodo.
Las fechas las aporta el proveedor. No hay un selector manual de ciclo ni tarifas por tramos.
Los redondeos y las fechas de facturación pueden causar diferencias con el recibo.

## Estadísticas y panel de Energía

En la beta 2, **Sincronizar histórico** registra el inicio y el resultado en Actividad (GMG) y en el registro de la integración (nivel INFO).
El resultado cuenta filas verificadas, incluidas las ya existentes. Puede incluir varias series por día. Si falla la comprobación, revisa el registro de errores.
Para consultar valores guardados abre Herramientas → Acciones y ejecuta `recorder.get_statistics` con las series, el intervalo y los tipos `state`, `sum` y `change`.

1. Activa Recorder y **Importar estadísticas externas de agua y coste**. Guarda y espera a que termine la sincronización.
2. Busca `gomez_group_metering:` en **Herramientas para desarrolladores → Estadísticas**.
3. En la configuración de **Energía → Agua**, selecciona una serie de consumo por contador.
4. Si el panel permite elegir el coste total, usa la serie de coste del suministro una sola vez. Evita combinarla con otro cálculo de precio.

| Identificador después de `gomez_group_metering:` | Ámbito | Unidad |
| --- | --- | --- |
| `water_<id>` | Consumo acumulado de cada contador de agua | m³ |
| `variable_<id>` | Coste variable acumulado del suministro | EUR |
| `fixed_<id>` | Cuota fija acumulada del suministro | EUR |
| `cost_<id>` | Coste total acumulado del suministro | EUR |

No añadas a la vez la serie externa, el sensor de lectura en vivo y una fuente anterior como Multiscrape para el mismo contador.
Con varios contadores, el coste pertenece al conjunto del suministro. El sensor de coste del periodo se reinicia al cambiar de factura.

La fecha diaria se registra a medianoche local como referencia estadística. La API no indica la hora real de medición.
Una lectura ausente queda desconocida. Dos lecturas consecutivas iguales confirman consumo cero.
Tras un hueco, la diferencia se registra al volver a medir y el consumo de ese día queda desconocido.
Si baja el contador, el salto se omite. La sincronización vuelve a calcular las sumas desde el histórico guardado.
Los costes externos llegan hasta la última lectura disponible. La cuota fija del periodo se actualiza localmente cada día.

## Entidades disponibles

| Dispositivo | Sensores e indicadores |
| --- | --- |
| Cuenta | Última actualización correcta, próxima actualización, número de contadores y resultado de la última sincronización. |
| Contador | Lectura acumulada, fecha, antigüedad en días, tipo, indicador de estimación, consumo diario, mensual y anual. |
| Contador | Lectura y fecha de facturación, disponibilidad horaria y último consumo horario cuando proceda. |
| Suministro | Inicio del periodo, próxima lectura prevista y días restantes. |
| Suministro de agua | Precio unitario, cuota mensual, consumo del periodo, coste variable, cuota fija devengada, coste acumulado y previsión de factura. |

Los totales mensuales y anuales cubren los datos recuperados. La lectura de facturación puede tener menos decimales que la telelectura.

## Resolución de problemas y privacidad

| Síntoma | Qué comprobar |
| --- | --- |
| Contraseña caducada | Renuévala en el portal y completa la reautenticación de la misma cuenta en Home Assistant. |
| Datos antiguos | Compara la última actualización correcta y la fecha de lectura. El proveedor puede publicar con retraso. |
| Error 429 o botón bloqueado | Espera a que termine la descarga o el periodo indicado por el proveedor. Evita pulsaciones repetidas. |
| No aparece el suministro | Revisa la selección, deja el campo vacío para descubrir todos y actualiza los datos. |
| Falta el coste o la previsión | Comprueba la vigencia desde el inicio del periodo, las fechas comunes y la lectura de referencia de cada contador. |
| Faltan estadísticas | Comprueba Recorder, la opción de importación, la unidad y el intervalo. Tras ampliarlo, sincroniza el histórico. |

Las credenciales se guardan en la entrada de configuración. Protege el almacenamiento local y las copias de seguridad.
Al eliminar la entrada se elimina la caché propia. No se borran las estadísticas de Recorder.
Los diagnósticos incluyen recuentos y estados. No publiques credenciales, facturas, direcciones ni respuestas originales.

## Desarrollo y validaciones

[Guía de contribución](CONTRIBUTING.md) · [GitHub Actions](https://github.com/fherreror/ha-gmg-lecturas-agua/actions) · [Licencia MIT](LICENSE)

La rama de pruebas es `develop`. Los cambios pasan a `main` mediante pull request.
Para proteger `main` se recomienda bloquear borrados y envíos forzados, exigir pull request y, si solo hay un mantenedor,
permitir cero aprobaciones. Estas reglas se configuran en GitHub y no son requisitos para instalar la integración.

La matriz ejecuta las pruebas en Core 2026.12.2. Hassfest y HACS revisan la integración.
Quality comprueba el código, los documentos y los secretos. CodeQL analiza el código.
El trabajo `audit` revisa el entorno completo de Core con pip-audit y puede fallar por una dependencia de Home Assistant
aunque pasen las pruebas funcionales. Consulta el registro de cada trabajo antes de fusionar.
