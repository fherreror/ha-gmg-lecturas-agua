# Gómez Group Metering · Primera beta pública

Requiere Home Assistant Core 2026.12.2 o posterior. Integración no oficial de consulta de la oficina de abonados.

- Descubrimiento de suministros y contadores, actualización diaria a las 05:30 y botones manuales.
- Histórico de telelecturas, estadísticas opcionales para Recorder, tarifas y previsión de factura de agua.
- Configuración en español e inglés.

En HACS / Marketplace añade `https://github.com/fherreror/ha-gmg-lecturas-agua` como repositorio personalizado de tipo Integración.
Selecciona `0.1.0-beta.1`, descarga y reinicia Home Assistant.
Para la primera prueba deja desactivada la importación de estadísticas y contrasta las lecturas con el portal.
No compartas credenciales ni datos de abonados en incidencias.

[Guía en español](https://github.com/fherreror/ha-gmg-lecturas-agua/blob/0.1.0-beta.1/README.es.md)

## English

First public prerelease for Core 2026.12.2 or newer. Add the repository as a custom integration in HACS / Marketplace.
Start with statistics disabled and verify readings against the owner portal.
Live validation is pending, particularly for hourly meters and heating.

[English guide](https://github.com/fherreror/ha-gmg-lecturas-agua/blob/0.1.0-beta.1/README.md)
