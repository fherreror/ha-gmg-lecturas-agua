# Gómez Group Metering · Beta 2

Requiere Home Assistant Core 2026.12.2 o posterior. Integración no oficial de solo lectura.

- Identifica la cuenta GMG, el contador y la facturación por separado. El selector de tarifas respeta los nombres personalizados.
- Borra la fecha inicial guardada en Sincronización para volver al número de días.
- Consulta el inicio y resultado de la sincronización manual en Actividad. Con estadísticas activadas se comprueban los datos guardados en Recorder.
- Sigue la [guía de Energía](https://github.com/fherreror/ha-gmg-lecturas-agua/blob/0.1.0-beta.2/README.es.md#estadísticas-y-panel-de-energía) para configurar agua y coste sin duplicados.

En HACS / Marketplace añade `https://github.com/fherreror/ha-gmg-lecturas-agua` como repositorio personalizado de tipo Integración.
Descarga `0.1.0-beta.2` y reinicia Home Assistant. Si actualizas desde la beta 1, conserva la configuración y las estadísticas.
La prueba de campo de la beta 1 cubrió agua fría diaria. Queda por comprobar la beta 2 en una instalación real.

## English

Requires Home Assistant Core 2026.12.2 or newer. Unofficial read-only integration.
Beta 2 distinguishes accounts, meters and billing, respects custom supply names, allows clearing the history date
and reports manual sync results with Recorder verification when statistics are enabled.

Download the prerelease in HACS / Marketplace and restart. Keep your existing beta 1 entry and Energy sources.
See the [English guide](https://github.com/fherreror/ha-gmg-lecturas-agua/blob/0.1.0-beta.2/README.md) for first setup and Energy.
Field testing of beta 1 covered daily cold water readings. Beta 2 still needs installation testing.
