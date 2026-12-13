# Gómez Group Metering · Beta 5

Requiere Home Assistant Core 2026.12.2 o posterior. Actualiza en Marketplace y reinicia con tu cuenta actual.

- Si falla la consulta, los datos de contador y facturación figuran como no disponibles hasta que se recupere la conexión. Los botones de la cuenta siguen accesibles.
- Se registran la desconexión y la recuperación a nivel informativo. Al descargar la integración se cancelan las tareas pendientes.
- Se conservan identificadores, estadísticas, tarifas y horario diario. No necesitas volver a importar el histórico.

[Guía en español](https://github.com/fherreror/ha-gmg-lecturas-agua/blob/0.1.0-beta.5/README.es.md)

## English

Requires Home Assistant Core 2026.12.2 or newer. Update in Marketplace and restart with the existing entry.

- After a failed refresh, meter and billing data remain unavailable until recovery. Account controls stay accessible.
- Connection loss and recovery are logged at info level. Unloading the entry cancels pending requests.
- IDs, statistics, rates and daily scheduling are preserved. No history reimport is needed.

[English guide](https://github.com/fherreror/ha-gmg-lecturas-agua/blob/0.1.0-beta.5/README.md)
