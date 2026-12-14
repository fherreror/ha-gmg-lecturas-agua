# Gómez Group Metering para Home Assistant

![Gota con contador](custom_components/gomez_group_metering/brand/icon.png)

[English](README.md) · [Cambios](CHANGELOG.md) · [Seguridad](SECURITY.md) · [Pruebas](CONTRIBUTING.md)

0.1.0-beta.8 · Home Assistant Core 2026.12.2 o posterior · Configuración gráfica

El mínimo incluye la [actualización de seguridad de Core](SECURITY.md#core-2026122-and-json-compatibility). Comprueba la versión antes de instalar manualmente.

Integración no oficial de solo lectura para la [oficina de abonados](https://abonados.gomezgroupmetering.com).
Descubre los suministros de tus viviendas, recupera telelecturas y calcula costes de agua.
No envía lecturas ni realiza gestiones administrativas. La API del portal puede cambiar.

[Instalación](#instalación) · [Dispositivos](#qué-dispositivo-abrir) · [Tarifas](#tarifas-de-agua) · [Energía](#estadísticas-y-panel-de-energía) · [ApexCharts](#apexcharts-card) · [Errores](#resolución-de-problemas-y-privacidad)

## Qué necesitas

| Objetivo | Qué usar |
| --- | --- |
| Consultar lecturas y consumos | Home Assistant, conexión a Internet y una cuenta de **abonado** con lecturas en el portal. HACS / Marketplace facilita la instalación y las actualizaciones. |
| Estimar la siguiente factura | Añade una tarifa en **Gómez Group Metering**. Necesitas los importes de tu recibo y fechas de facturación del proveedor. |
| Ver el histórico en Energía | Usa [Recorder](https://www.home-assistant.io/integrations/recorder/) y [Energía](https://www.home-assistant.io/docs/energy/water/), incluidos en la configuración predeterminada de Home Assistant. Activa la importación en GMG. |

Puedes usar la integración sin Multiscrape, sensores REST, ayudantes, Utility Meter ni una cuenta del Canal de Isabel II.
La importación recupera las lecturas del portal de abonados. El histórico de otros sistemas queda separado.

**Alcance de las pruebas.** Con la beta 1 se comprobaron la instalación desde Marketplace, el inicio de sesión,
las lecturas diarias de agua fría y los totales anuales de consumo y coste en Energía con una cuenta real.
Quedan por validar en instalaciones reales la calefacción, otros suministros y los datos horarios.

## Instalación

1. En HACS / Marketplace abre el menú de repositorios personalizados.
2. Añade `https://github.com/fherreror/ha-gmg-lecturas-agua` como **Integración**.
3. Selecciona la versión `0.1.0-beta.8`, descárgala y reinicia Home Assistant.
4. Abre **Ajustes → Dispositivos y servicios → Añadir integración** y busca **Gómez Group Metering**.

Si la versión no aparece, abre la ficha del repositorio en Marketplace y busca las versiones preliminares en el selector de descarga.
Para actualizar desde una beta anterior, descarga la nueva versión y reinicia. Conserva la entrada existente, las tarifas y las fuentes de Energía.
Los nombres personalizados tienen prioridad sobre los nuevos nombres predeterminados.

Para desarrollo local copia exclusivamente `custom_components/gomez_group_metering` en
`/config/custom_components/gomez_group_metering` y reinicia. No requiere YAML.

## Primera configuración

Introduce **Usuario** y **Contraseña** de la oficina de abonados. Utiliza una entrada por cuenta.
El asistente comprueba las credenciales y abre **Sincronización**. La primera descarga descubre todas las
viviendas, suministros y contadores de esa cuenta. Puede tardar más que una actualización normal.

Para empezar, deja los valores predeterminados y comprueba la fecha de la última lectura.
Después elige el histórico, configura las tarifas y activa la importación si quieres utilizar Energía.

### Qué dispositivo abrir

Con una vivienda y un único contador de agua fría es normal ver tres dispositivos. Cada uno responde a una pregunta distinta.

| Dispositivo de ejemplo | Para qué sirve | Qué mirar primero |
| --- | --- | --- |
| **GMG** | Gestionar la cuenta y sus descargas. | **Última actualización correcta** indica cuándo respondió el portal. Aquí están los botones manuales. |
| **Agua fría · Contador** | Consultar las mediciones de un contador físico. | Compara **Lectura acumulada** y **Fecha de última lectura** con las lecturas diarias de la web. El último consumo diario puede corresponder a días atrás. |
| **Agua fría · Facturación** | Agrupar los contadores de un suministro y aplicar una única cuota fija. | **Coste acumulado del periodo** estima lo devengado desde el último cierre. **Previsión próxima factura** proyecta el importe hasta la siguiente lectura prevista. |

Una descarga de hoy puede traer datos de hace varios días. La **Lectura de facturación** corresponde al cierre del proveedor
y puede estar redondeada. Para seguir el consumo diario usa la telelectura del contador.
Si varias viviendas tienen el mismo suministro, identifica cada contador por su lectura antes de renombrarlo con el lápiz.
Pon nombres distintos al contador y a la facturación, por ejemplo «Cocina» y «Agua de casa». El selector de tarifas muestra el nombre del suministro.

### Sincronización

Para modificar estos valores abre **Ajustes → Dispositivos y servicios → Gómez Group Metering → Configurar → Sincronización**.

| Campo | Valor inicial | Efecto |
| --- | --- | --- |
| Actualización diaria | Activada | Consulta diaria con reintentos opcionales. Al desactivarla siguen disponibles la carga inicial y los botones. |
| Hora local de actualización | 05:30 | Usa la zona horaria de Home Assistant. No determina cuándo publica datos el proveedor. |
| Máximo de reintentos diarios | 0 | De 0 a 23. Con 0 se desactivan. Se consulta de nuevo si falta la lectura de ayer en algún contador activo seleccionado. |
| Horas entre reintentos | 6 | De 1 a 23 horas. Se cuentan desde la hora local programada. Solo se usan los horarios anteriores a medianoche. |
| Importar estadísticas externas de agua y coste | Desactivado | Necesita Recorder activo. Los sensores funcionan sin importar estadísticas. |
| Días de histórico inicial | 365 | Entre 1 y 1.827 días, incluido hoy. Los datos disponibles pueden cubrir menos tiempo. |
| Fecha inicial opcional | Vacía | Sustituye al número de días. Admite desde hoy hasta 1.826 días atrás. Si ya hay una fecha guardada, marca **Borrar la fecha inicial y usar el número de días** y guarda. |
| Suministros | Todos | Aparece en Opciones tras el descubrimiento. Vacío incluye también los suministros futuros. Una selección explícita limita la descarga a esos suministros. |


Con una consulta a las 05:00 y dos reintentos cada seis horas, se vuelve a consultar a las 11:00 y a las 17:00 si hace falta.
A las 12:00 con un reintento cada ocho horas, la segunda consulta sería a las 20:00.
Si **Actualizar datos** completa las lecturas, se omiten los reintentos pendientes. Una lectura de cero cuenta como válida.
Los reintentos respetan la espera mínima y los límites del proveedor.

**Ejemplo.** Para cargar desde enero de 2025, elige el 1 de enero de 2025 como fecha inicial.
Para volver a los últimos 90 días, escribe 90, marca la casilla de borrado y guarda.
La consulta diaria mantiene su ventana habitual con cualquiera de las dos configuraciones.

Al ampliar el intervalo, guarda los cambios y pulsa **Sincronizar histórico**. Reducirlo no borra los datos ya importados.
Este intervalo se usa para la primera descarga de cada contador y la sincronización completa.
Con las estadísticas activadas, guardar una tarifa recalcula los costes a partir de las lecturas en caché.

### Botones y recuperación

| Botón de la cuenta | Cuándo usarlo |
| --- | --- |
| Actualizar datos | Para descubrir cambios y revisar al menos los últimos 14 días. Si falta más tiempo, retrocede hasta la última lectura válida. |
| Sincronizar histórico | Para volver a consultar el intervalo configurado, en bloques de hasta 200 días por contador, con dos segundos entre bloques. |

Las dos acciones comparten un bloqueo y una espera mínima de cinco minutos. Un límite del proveedor puede prolongarla.
Al arrancar se comprueba la cuenta con una espera de hasta ocho segundos. Se reutiliza la sesión válida del asistente.
Si falla la conexión, Home Assistant reintenta la carga. Si las credenciales han caducado, solicita reautenticación.
Hasta que la cuenta se valide, las entidades pueden estar sin servicio. El histórico de Recorder se conserva.
Tras la validación se restauran los datos locales y cualquier descarga necesaria se inicia en segundo plano. Si se perdió una actualización programada, la integración intenta recuperarla.
No hay sondeo cada hora. En contadores compatibles se consulta como máximo el último día anterior a hoy con lectura disponible.

### Si falla la actualización

Si la consulta falla tras el arranque, las entidades del contador y de facturación pasan a **No disponible**.
La cuenta conserva la fecha de la última actualización correcta y sus botones. El indicador de sincronización se apaga.
Una vez transcurrida la espera, pulsa **Actualizar datos** o espera a la siguiente consulta diaria si la tienes activada.
La primera consulta correcta restablece los sensores. Reiniciar con datos en caché conserva el aviso de fallo.
Si el portal responde pero falta un valor concreto, como el consumo tras un día sin lectura, ese sensor muestra **Desconocido**.

Para ver los avisos de pérdida de conexión y recuperación, activa el nivel `info` del registrador
`custom_components.gomez_group_metering.coordinator`. Se registra un aviso por transición.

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
Guardar una tarifa anterior recalcula los costes importados con las lecturas locales. Solo necesitas sincronizar el histórico si faltan lecturas.
Consulta las fechas reales de vigencia en las facturas. Los precios se introducen manualmente y los cambios pueden ocurrir a mitad de año.

### Editar o eliminar una tarifa

Abre **Configurar** en la cuenta. Las opciones aparecen cuando hay tarifas guardadas.

- **Editar una tarifa** permite seleccionar el suministro y la fecha en una lista. Corrige los valores que aparecen en el formulario. Si cambias la fecha, la tarifa se mueve y se conserva el resto del calendario. No puedes moverla a una fecha ocupada.
- **Eliminar una tarifa** muestra la tarifa elegida. Marca la confirmación y envía el formulario para borrarla. Sin confirmar, se conserva.
- Para dividir una tarifa en dos periodos, añade primero la segunda fecha con los importes que se aplican desde entonces. Después edita los importes de la primera fecha. Así evitas dejar días sin precio.

Al borrar una tarifa se prolonga la anterior hasta la siguiente. Si retrasas o eliminas la primera,
los días que quedan sin precio pierden sus estadísticas de coste al importar. Si eliminas la única tarifa, se retiran los costes del suministro.
Se conservan los m³ y las demás tarifas. Si la importación está desactivada, Recorder se actualiza al reactivarla.

**Ejemplo ficticio.** Con 1,20 €/m³ y 18 € fijos por bimestre, introduce 1,20 y 9.
En un mes de 30 días la parte fija es 0,30 €/día. Un consumo de 0,150 m³ añade 0,18 €, hasta 0,48 € ese día.

La cuota fija se reparte entre los días naturales de cada mes y se cobra una vez por suministro.
El coste variable usa la tarifa correspondiente a la fecha de la lectura.
La previsión extrapola el consumo medio medido al periodo previsto y suma las cuotas mensuales.
Requiere fechas comunes, lectura inicial válida, lecturas posteriores y una tarifa uniforme durante el periodo.
Las fechas las aporta el proveedor. No hay un selector manual de ciclo ni tarifas por tramos.
Los redondeos y las fechas de facturación pueden causar diferencias con el recibo.

## Estadísticas y panel de Energía

### Paso 1. Preparar las estadísticas

1. Si personalizaste la configuración de Home Assistant, comprueba que [Recorder](https://www.home-assistant.io/integrations/recorder/) y Energía estén activos. Para ver importes en euros, comprueba que la moneda de Home Assistant sea EUR.
2. En **Gómez Group Metering → Configurar → Sincronización** elige el intervalo y activa **Importar estadísticas externas de agua y coste**. Guarda. Para incluir costes, añade las tarifas del suministro desde la primera fecha que quieras valorar.
3. Si has ampliado el intervalo después de la descarga inicial, abre el dispositivo **GMG** y pulsa **Sincronizar histórico** una vez. Espera al resultado en **Actividad** o en el registro de la integración a nivel INFO. El recuento incluye filas existentes verificadas y puede abarcar varias series por día.
4. Abre **Herramientas para desarrolladores → Estadísticas** y busca `gomez_group_metering:`. Son estadísticas externas. Para encontrarlas usa esta pestaña aunque no aparezcan como entidades en **Estados**.

### Paso 2. Elegir las series correctas

Para un contador con tarifa verás normalmente cuatro series. **Usa solo las dos primeras en Energía**.
El sufijo de agua identifica al contador. Las tres series económicas comparten el sufijo del suministro, que puede ser distinto.

| Identificador de ejemplo | Qué guarda | Uso en Energía |
| --- | --- | --- |
| `gomez_group_metering:water_<id>` | Lectura y consumo acumulado en m³ | **Consumo de agua** |
| `gomez_group_metering:cost_<id>` | Coste fijo más variable en EUR | **Coste total** |
| `gomez_group_metering:fixed_<id>` | Cuota fija prorrateada | Consultar el desglose |
| `gomez_group_metering:variable_<id>` | Consumo valorado a la tarifa de cada fecha | Consultar el desglose |

1. Ve a **Ajustes → Paneles de control → Energía** y abre la configuración del panel. En **Agua**, añade una fuente de consumo o edita la que sustituye al sistema anterior.
2. En el selector de consumo busca `water_` y elige la estadística de GMG del contador. Evita añadir también **Lectura acumulada**, el último consumo diario o el antiguo sensor de Multiscrape para el mismo contador.
3. En seguimiento de costes elige la opción de usar una entidad que registre el **coste total**. Busca `cost_` y selecciona la estadística de GMG del suministro. Si solo quieres ver m³, desactiva el seguimiento de costes.
4. Guarda y abre **Energía**. Selecciona un mes completo con datos y compara los m³ y el coste con el desglose mensual. El importe ya incluye la cuota fija y los impuestos introducidos.

**Varios contadores.** Añade cada `water_` una vez. Si dos contadores comparten suministro, asigna el único `cost_` a uno
y deja el seguimiento de costes desactivado en el otro. El importe representa el conjunto. Si son suministros independientes,
usa el coste correspondiente a cada uno. Puedes limitar la selección de suministros durante la primera importación para identificar sus series.

**Evita duplicados.** El sensor **Coste acumulado del periodo** vuelve a empezar en cada ciclo de facturación.
Para comparar años completos usa la estadística continua `cost_`. Combinarla con otro cálculo de precio duplicaría cargos.

### Paso 3. Comprobar un mes en Recorder

En **Herramientas para desarrolladores → Acciones** abre el editor YAML y ejecuta este ejemplo de consulta.
Sustituye ambos identificadores por los de **Estadísticas** y elige un mes que hayas descargado. Si aún no tienes tarifa, elimina la línea de coste.
Es una consulta opcional de solo lectura y no se añade a `configuration.yaml`.

```yaml
action: recorder.get_statistics
data:
  start_time: "2025-01-01 00:00:00"
  end_time: "2025-02-01 00:00:00"
  period: month
  statistic_ids:
    - gomez_group_metering:water_aaaa1111
    - gomez_group_metering:cost_bbbb2222
  types: [state, sum, change]
```

Lee `change` para conocer los m³ o euros del mes. `sum` acumula desde el comienzo de la serie.
En agua, `state` es la lectura al cierre. Por ejemplo, si el contador pasa de 100 a 104 m³ durante el mes,
el consumo es 4 m³. Con 1,20 €/m³ y 9 € fijos, el coste del mes completo sería 13,80 €.
Si aparecen datos en Recorder pero no en el panel, comprueba el mes seleccionado y los dos identificadores.

### Fechas y lecturas ausentes

La fecha diaria se registra a medianoche local como referencia estadística. La API no indica la hora real de medición.
Una lectura ausente queda desconocida. Dos lecturas consecutivas iguales confirman consumo cero.
Tras un hueco, la diferencia se registra al volver a medir y el consumo de ese día queda desconocido.
Si baja el contador, el salto se omite. La sincronización vuelve a calcular las sumas desde el histórico guardado.
Los costes externos llegan hasta la última lectura disponible. La cuota fija del periodo se actualiza localmente cada día.

## ApexCharts Card

Para dibujar los consumos importados instala [ApexCharts Card](https://github.com/RomRider/apexcharts-card#statistics-without-an-entity)
**2.4.0 o posterior** desde Marketplace. Solo hace falta para esta tarjeta. Funciona aunque no hayas configurado el panel de Energía.

1. Activa la importación de estadísticas de GMG y comprueba que Recorder tenga datos para el periodo elegido.
2. En **Herramientas para desarrolladores → Estadísticas** busca `gomez_group_metering:water_` y copia el identificador completo del contador.
3. Edita el panel donde quieras la gráfica, pulsa **Añadir tarjeta → Manual** y pega uno de los ejemplos.
4. Sustituye `gomez_group_metering:water_aaaa1111` por el identificador copiado, conserva los dos puntos y guarda.

Aunque el campo se llame `entity`, aquí admite el identificador de una **estadística externa**.
Es normal que no aparezca en el selector de entidades. Escríbelo en YAML junto con el bloque `statistics`.
El sensor de consumo diario solo tiene su propio historial desde que se registró en Home Assistant.

### Consumo diario de los últimos 30 días

```yaml
type: custom:apexcharts-card
header:
  show: true
  title: Agua · Últimos 30 días
graph_span: 30d
span:
  end: day
series:
  - entity: gomez_group_metering:water_aaaa1111
    name: Consumo
    type: column
    unit: m³
    float_precision: 3
    statistics:
      type: change
      period: day
      align: middle
```

Cada barra muestra los m³ consumidos ese día. `change` calcula la variación del periodo.
`state` mostraría la lectura del contador y `sum` el acumulado desde el inicio de la serie.
No apliques otra suma con `group_by`. Los días pendientes pueden quedar vacíos y el consumo de un hueco puede aparecer en la lectura siguiente.

### Consumo mensual de los últimos 12 meses

```yaml
type: custom:apexcharts-card
header:
  show: true
  title: Agua · Últimos 12 meses
graph_span: 1y
span:
  end: month
series:
  - entity: gomez_group_metering:water_aaaa1111
    name: Consumo
    type: column
    unit: m³
    float_precision: 3
    statistics:
      type: change
      period: month
      align: middle
```

El mes actual incluye solo las lecturas disponibles. Para ver el coste mensual, duplica esta tarjeta,
copia el identificador completo `gomez_group_metering:cost_…` del suministro, cambia el título y el nombre, usa `unit: EUR`
y `float_precision: 2`. El sufijo del suministro puede diferir del del contador. Conserva `type: change` dentro de `statistics`.

**Si aparece «Entity not available»**, revisa la versión de la tarjeta, recarga el navegador tras actualizarla
y comprueba que el identificador coincida con el de Estadísticas y que `statistics` esté dentro de la serie.
Si la gráfica está vacía, comprueba el intervalo con la consulta de Recorder de la sección anterior.
La tarjeta lee Home Assistant. Refrescar la gráfica no solicita nuevas lecturas al proveedor.

## Entidades disponibles

| Dispositivo | Sensores e indicadores |
| --- | --- |
| Cuenta | Última actualización correcta, próxima actualización, número de contadores y resultado de la última sincronización. |
| Contador | Lectura acumulada, fecha, antigüedad en días, tipo, indicador de estimación, consumo diario, mensual y anual. |
| Contador | Lectura y fecha de facturación, disponibilidad horaria y último consumo horario cuando proceda. |
| Suministro | Inicio del periodo, próxima lectura prevista y días restantes. |
| Suministro de agua | Precio unitario, cuota mensual, consumo del periodo, coste variable, cuota fija devengada, coste acumulado y previsión de factura. |

Los totales mensuales y anuales cubren los datos recuperados. La lectura de facturación puede tener menos decimales que la telelectura.

### Precisión del agua

GMG sugiere tres decimales para lecturas y consumos de agua en m³. Así, 0,001 m³ representa un litro.
Los ceros adicionales de una lectura de facturación redondeada no aportan precisión al dato del proveedor.
Si ya elegiste una precisión manual, se conserva. Para cambiarla abre la entidad, pulsa el engranaje
y ajusta la precisión de visualización. Los importes en euros mantienen dos decimales.
No hace falta sincronizar el histórico tras actualizar.

## Gestión de cuenta y dispositivos

Para cambiar el usuario o la contraseña, abre **Ajustes → Dispositivos y servicios → Gómez Group Metering**.
En el menú de tres puntos de la entrada elige **Reconfigurar**. Introduce las credenciales de la misma cuenta.
Si el portal devuelve otra cuenta, se cancela el cambio. Para añadir otra vivienda de una cuenta diferente usa **Añadir hub**.

Cada actualización descubre los contadores de los suministros seleccionados. Si dejas la selección vacía, incluye los nuevos suministros.
Cuando el portal facilita el número de serie, se guarda localmente y aparece en la ficha del contador. Ocúltalo antes de compartir capturas.
La cuenta y la facturación se registran como servicios. La fecha de actualización, el recuento y los indicadores de estado se agrupan en **Diagnóstico**.
En instalaciones nuevas, **Tipo de lectura** y **Lecturas horarias disponibles** están desactivados de forma predeterminada.
Puedes habilitarlos desde **Ajustes → Dispositivos y servicios → Entidades**, filtrando por integración y estado desactivado.

Si se sustituye el contador, espera una actualización correcta o pulsa **Actualizar datos**.
Comprueba que el nuevo aparece y revisa las fuentes del panel de Energía antes de eliminar el antiguo desde su ficha.
La eliminación es manual y requiere una consulta correcta desde la última recarga. Una caída, una lista vacía o excluir un suministro
que sigue en el portal impiden eliminarlo. La integración conserva el histórico externo y no envía bajas al proveedor.

## Ejemplo de automatización

Para saber si el proveedor lleva más de cuatro días sin publicar una lectura, crea una automatización vacía,
abre **Editar en YAML** y sustituye el identificador de ejemplo por el de **Antigüedad de lectura** de tu contador.
La comprobación usa datos locales. Cada día de retraso actualiza la misma notificación.

```yaml
alias: Revisar retraso de telelectura
triggers:
  - trigger: time
    at: "09:00:00"
conditions:
  - condition: numeric_state
    entity_id: sensor.mi_contador_antiguedad_de_lectura
    above: 4
actions:
  - action: persistent_notification.create
    data:
      notification_id: gmg_retraso
      title: Lectura de agua pendiente
      message: Comprueba la última sincronización y la fecha de lectura en GMG.
```

## Compatibilidad y límites

- Se ha probado agua fría con telelectura diaria en m³. El agua caliente, la calefacción y la lectura horaria dependen de la respuesta del portal y siguen pendientes de validación real.
- Se necesita una cuenta de abonado. Quedan fuera las cuentas de administrador y los contadores que el portal no publica. GMG carece de conexión directa por radio o red local.
- El portal puede devolver una fecha sin hora y publicar con retraso. Si hay un hueco, el consumo entre dos lecturas válidas puede abarcar varios días.
- Los costes usan un precio por m³ y una cuota mensual para cada fecha de vigencia. No se aplican tramos por volumen ni se descargan tarifas oficiales.

## Resolución de problemas y privacidad

| Síntoma | Qué comprobar |
| --- | --- |
| Aviso en Reparaciones | Si activaste estadísticas sin Recorder, activa Recorder y reinicia o desactiva la importación en Sincronización. |
| Contraseña caducada | Renuévala en el portal y completa la reautenticación de la misma cuenta en Home Assistant. |
| Datos antiguos | Compara la última actualización correcta y la fecha de lectura. El proveedor puede publicar con retraso. |
| Error 429 o botón bloqueado | Espera a que termine la descarga o el periodo indicado por el proveedor. Evita pulsaciones repetidas. |
| No aparece el suministro | Revisa la selección, deja el campo vacío para descubrir todos y actualiza los datos. |
| Falta el coste o la previsión | Comprueba la vigencia desde el inicio del periodo, las fechas comunes y la lectura de referencia de cada contador. |
| Faltan estadísticas | Comprueba Recorder, la opción de importación, la unidad y el intervalo. Tras ampliarlo, sincroniza el histórico. |

Las credenciales se guardan en la entrada de configuración. Protege el almacenamiento local y las copias de seguridad.
Al eliminar la entrada se elimina la caché propia. No se borran las estadísticas de Recorder.
Los diagnósticos incluyen recuentos y estados. No publiques credenciales, facturas, direcciones ni respuestas originales.

## Desinstalación

1. Si solo quieres suspender las descargas diarias, desactiva **Actualización diaria** en **Sincronización** y conserva la cuenta.
2. Para eliminar una cuenta, abre **Ajustes → Dispositivos y servicios → Gómez Group Metering**. En el menú de esa entrada elige **Eliminar** y confirma. Se eliminan las credenciales locales, tarifas y caché de esa entrada. Tu cuenta del proveedor queda intacta.
3. Las estadísticas importadas permanecen en Recorder. Revisa las fuentes de Energía y las tarjetas si ya no quieres mostrarlas. Quitar una fuente del panel conserva su histórico.
4. Si ya no usas ninguna cuenta, elimina el repositorio descargado desde Marketplace y reinicia Home Assistant.

## Seguimiento de calidad

La [autoevaluación de Bronce, Plata, Oro y Platino](quality_scale.yaml) usa las [reglas de Home Assistant](https://contributors.home-assistant.io/core/quality-scale/rules/).
Las pruebas exigen más del 95 % tanto de líneas como de ramas por módulo y el 100 % del flujo de configuración.
El cliente asíncrono usa la sesión HTTP de Home Assistant. GitHub Actions ejecuta `mypy --strict` en los 13 módulos.
La inclusión en la lista `.strict-typing` de Core requiere incorporar allí la integración.
GMG es una integración personalizada de Marketplace sin nivel oficial. Los gráficos de marca se distribuyen en la carpeta local
`brand/`. La regla de publicación en el repositorio de marcas de Core sigue pendiente.

## Desarrollo y validaciones

[Guía de contribución](CONTRIBUTING.md) · [GitHub Actions](https://github.com/fherreror/ha-gmg-lecturas-agua/actions) · [Licencia MIT](LICENSE)

La rama de pruebas es `develop`. Los cambios pasan a `main` mediante pull request.
Para proteger `main` se recomienda bloquear borrados y envíos forzados, exigir pull request y, si solo hay un mantenedor,
permitir cero aprobaciones. Estas reglas se configuran en GitHub y no son requisitos para instalar la integración.

La matriz ejecuta las pruebas en Core 2026.12.2. Hassfest y HACS revisan la integración.
Quality comprueba el código, los documentos y los secretos. CodeQL analiza el código.
El trabajo `audit` revisa el entorno completo de Core con pip-audit y puede fallar por una dependencia de Home Assistant
aunque pasen las pruebas funcionales. Consulta el registro de cada trabajo antes de fusionar.
