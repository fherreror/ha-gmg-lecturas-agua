# Gómez Group Metering

[English](README.md) · [Seguridad](SECURITY.md)

Integración no oficial de consulta de la oficina de abonados para Home Assistant Core 2026.11.0 o posterior.
Utiliza únicamente tu cuenta autorizada. El proveedor puede cambiar la API.

## Instalación

1. Abre los repositorios personalizados de HACS / Marketplace.
2. Añade `https://github.com/fherreror/ha-gmg-lecturas-agua` como integración.
3. Cuando esté publicada la beta, descárgala y reinicia Home Assistant.
4. En Ajustes → Dispositivos y servicios añade Gómez Group Metering con las credenciales de abonado.
5. Si caduca la contraseña, cámbiala en el portal y completa la reautenticación.

La rama principal puede no estar preparada hasta la primera publicación.
Para desarrollo, copia la carpeta gomez_group_metering de custom_components en la carpeta custom_components de Home Assistant.

## Sincronización

La actualización automática se ejecuta a las 05:30 locales. Puedes cambiar la hora o desactivarla.
Actualizar datos revisa al menos 14 días. Sincronizar histórico recupera el intervalo elegido en bloques de 200 días.
Espera cinco minutos entre intentos. El histórico inicial cubre 365 días salvo que elijas otra duración o fecha de inicio.
En Opciones puedes seleccionar suministros después de sincronizar. La selección vacía incluye los nuevos.
Los datos se conservan al reiniciar. Si falla el proveedor, comprueba la última sincronización y la antigüedad de lectura.

## Energía y facturación

Activa las estadísticas externas con Recorder disponible. Añade a Energía una serie
`gomez_group_metering:water_` por contador. Evita sumar también el sensor en vivo o Multiscrape.
Se asigna cada lectura diaria a la medianoche local. Un dato ausente se conserva como desconocido.
Tras un hueco, el incremento de todo el intervalo aparece en la siguiente fecha medida.
Los totales mensuales y anuales cubren solo los datos recuperados. Tras ampliar el intervalo pulsa Sincronizar histórico.

En Opciones → Tarifa selecciona el suministro, fecha de vigencia, precio final en €/m³ y cuota fija mensual.
Si la cuota es bimestral, divide entre dos. Repite la fecha para corregir una tarifa.
Los días anteriores a la primera tarifa quedan sin coste. La cuota fija se reparte por días naturales una vez por suministro.
El coste variable usa las diferencias medidas. Usa una sola vez el coste del suministro sin aplicar además un precio unitario.
La previsión utiliza el consumo medio y la próxima lectura prevista. Necesita una lectura inicial válida y puede diferir de la factura.
Los contadores horarios y otras unidades requieren validación real. Se consulta como máximo el último día completo disponible por contador horario.

## Privacidad

Las credenciales se guardan en la entrada de configuración. Protege las copias de seguridad.
No compartas identificadores, direcciones ni respuestas originales. Consulta [las pruebas](CONTRIBUTING.md).
