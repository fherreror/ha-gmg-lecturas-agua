# Gómez Group Metering · Beta 4

Requiere Home Assistant Core 2026.12.2 o posterior. Actualiza en Marketplace y reinicia. Conserva tu entrada actual.

- El arranque valida la cuenta en un máximo de ocho segundos. Si el portal falla, Home Assistant reintentará la carga. Las entidades pueden estar temporalmente sin servicio.
- La descarga del histórico sigue en segundo plano. No cambian los identificadores, las tarifas ni la programación diaria.
- Los formularios incluyen ayuda en español e inglés. La guía explica cómo quitar una cuenta y qué datos se conservan.

[Guía en español](https://github.com/fherreror/ha-gmg-lecturas-agua/blob/0.1.0-beta.4/README.es.md)

## English

Requires Home Assistant Core 2026.12.2 or newer. Update in Marketplace and restart with the existing entry.
Account validation at startup has an eight-second timeout. Temporary failures trigger setup retries and may delay entity availability.
Downloads remain in the background. IDs, tariffs and daily scheduling are unchanged. Forms and removal instructions are available in both languages.

[English guide](https://github.com/fherreror/ha-gmg-lecturas-agua/blob/0.1.0-beta.4/README.md)
