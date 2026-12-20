# Mis finanzas

App para controlar gastos, ingresos, pagos fijos y presupuesto. Funciona en el celular.

## App web (index.html)

- Anota gastos e ingresos por categoría.
- Pagos fijos (renta, luz, seguro) con avisos 7 días antes y botón para ponerlos en Google Calendar.
- Presupuesto por categoría con alertas al 80% y al pasarte.
- Resumen del mes con la regla 50/30/20.

Los datos se guardan en el navegador del teléfono (no se suben al repo).

Para usarla desde el celular: activa GitHub Pages (Settings > Pages > Branch: main / root) y abre
`https://reyvirtual25.github.io/aplicacion-de-control-de-finanzas/`. Luego "Agregar a pantalla de inicio".

## Versión de consola en C# (consola-csharp/)

Requiere .NET 8 SDK:

```bash
cd consola-csharp && dotnet run
```

## Asistente de llamadas (asistente-llamadas/)

App de escritorio para Windows que transcribe llamadas en vivo y arma la nota al final, todo local y gratis. Instrucciones en `asistente-llamadas/README.md`.
