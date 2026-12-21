# Asistente de llamadas

Ventanita transparente que queda encima de Lightspeed. Durante la llamada:

- Transcribe en vivo lo que dices tú ("Yo") y lo que dice el cliente ("Cliente").
- Traduce lo que dice el cliente: si habla en inglés lo ves en español debajo, y si habla en español lo ves en inglés.
- Cuando el cliente pregunta algo o sale un tema de seguros, te muestra qué decir y qué preguntarle.
- Al colgar, arma la nota de la llamada en dos párrafos, con un botón para copiarla.

Todo corre en tu computadora y no cuesta nada. El audio no se guarda nunca. Solo se guardan las notas, en `Documentos\NotasLlamadas`.

---

## 1. Instalar (una sola vez)

1. Abre la carpeta `asistente-llamadas`.
2. Dale doble clic a **`instalar`**.
3. Si Windows dice "Windows protegió su PC", presiona **Más información** y luego **Ejecutar de todas formas**.
4. Si te pide permiso para instalar algo, dale **Sí**.
5. Espera de 15 a 30 minutos y no cierres la ventana negra. El instalador hace todo solo:
   - Instala Python y Ollama si no los tienes.
   - Baja el modelo de las notas (unos 2 GB), el de voz (unos 500 MB) y la traducción (unos 400 MB).
   - Crea el ícono **Asistente de llamadas** en tu escritorio.
6. Al final te pregunta si quieres que la app se abra sola al prender la computadora. Te recomiendo decirle que sí (**S**).
7. Cuando termina, abre la app sola.

Si algo falla, el instalador te dice qué pasó. Toma foto de la ventana y mándamela. Puedes volver a abrir `instalar` las veces que quieras: se salta lo que ya está instalado.

---

## 2. Usarla

**Se activa sola con Lightspeed.** Cuando Lightspeed empieza a usar el micrófono, la ventana aparece y empieza a escuchar. Cuando cuelgas, se detiene sola y arma la nota.

Si no se activa sola, o si es una reunión con tu jefe, usa el atajo:

| Atajo | Qué hace |
|---|---|
| **Ctrl+Alt+L** | Iniciar o detener (o el botón **Iniciar/Detener**) |
| **Ctrl+Alt+S** | **Ayúdame**: sugiere qué decir según lo último que dijo el cliente |
| **Ctrl+Alt+H** | Esconder o mostrar la ventana |

**Cómo se ve:**
- En **azul** está lo que dices tú y en **naranja** lo que dice el cliente. La traducción sale debajo, en gris.
- El **cuadro de abajo** es la sugerencia:
  - **Di:** lo que puedes contestar, en el idioma en que te preguntaron.
  - Debajo, la traducción al español, para que la entiendas bien.
  - **Pregúntale:** lo que te falta saber del cliente.
  - Arriba del cuadro dice de dónde salió. **"De tu base"** es una respuesta de tu archivo. **"De la IA"** la armó el modelo local: revísala antes de decirla.
- Al terminar aparece la nota. La puedes editar, presionar **Copiar** y pegarla en el sistema.

**Controles de la ventana**
- **Moverla:** arrástrala desde la barra de arriba o de abajo.
- **Cambiarle el tamaño:** jala la esquina de abajo a la derecha.
- **Transparencia:** usa la barrita de abajo.
- **Tamaño de la letra:** usa A- y A+.
- La ventana recuerda dónde la dejaste y de qué tamaño.

**Consejo:** usa audífonos. Si el cliente suena por las bocinas, tu micrófono también lo capta y lo pone como "Yo".

**Velocidad en tu computadora (i7-8700T, sin NVIDIA):**
- La transcripción sale 1 a 3 segundos después de cada frase.
- La traducción es casi instantánea.
- Las sugerencias de tu base son instantáneas. Las de la IA tardan unos 10 a 20 segundos.
- La nota tarda como un minuto.

---

## 3. Tu base de conocimiento (`conocimiento.json`)

Trae 62 temas comunes de auto y casa (deducibles, liability, coberturas, renovaciones, cancelaciones, pagos, descuentos, home, renters, landlord y más), cada uno en inglés y español. La app busca ahí primero y solo usa la IA si no encuentra nada.

**Para editarla:** ábrela con el Bloc de notas. Cada tema se ve así:

```json
{
  "tema": "Deducible",
  "claves": ["deductible", "deducible"],
  "respuesta_en": "Your deductible is the part you pay out of pocket...",
  "respuesta_es": "El deducible es la parte que usted paga de su bolsillo...",
  "preguntar_en": "Would you like me to quote it with a different deductible?",
  "preguntar_es": "¿Quiere que se lo cotice con otro deducible?"
}
```

- **claves:** las palabras o frases que, si el cliente las dice, muestran ese tema. Pueden estar en inglés o en español, y no importan las mayúsculas ni los acentos.
- **Para agregar un tema:** copia uno completo, desde `{` hasta `}`, pégalo después de otro, separado con una coma, y cámbiale el texto.
- **peso** (opcional): un número que baja o sube la prioridad del tema. `1` es lo normal.
- Guarda el archivo y la app lo usa al instante, sin cerrarla.
- Si te equivocas con una coma o una comilla, la app te avisa arriba que el archivo tiene un error.

---

## Actualizar a una versión nueva

Cuando te avise que hay mejoras, dale doble clic a **`actualizar`**. Baja la versión nueva, la instala y vuelve a abrir la app. Tu `config.json`, tu `conocimiento.json` y tus notas no se tocan.

---

## 4. Si algo no funciona

| Problema | Solución |
|---|---|
| No se activa sola con Lightspeed | Durante una llamada, abre `ver_dispositivos.bat`. Al final aparece qué programa está usando el micrófono ("USANDOLO AHORITA"). Pon una parte de ese nombre en `config.json`, en `"apps_llamada"`. Por ejemplo, `["chrome"]` si Lightspeed lo usas en Chrome. |
| No aparece nada de "Cliente" | En `ver_dispositivos.bat`, copia el nombre de tus audífonos de la lista "SALIDAS" y ponlo en `"salida_audio"`. |
| No aparece nada de "Yo" | Lo mismo, pero con tu micrófono de la lista "MICROFONOS", en `"microfono"`. |
| Dice "No pude conectar con Ollama" | Abre Ollama desde el menú de Windows y presiona **Reintentar**. |
| No detecta cuando hablo bajito | En `config.json`, baja `"sensibilidad_voz"` a `0.004`. |
| Detecta ruido como si fuera voz | Sube `"sensibilidad_voz"` a `0.015`. |
| La transcripción se atrasa mucho | Cambia `"modelo_whisper"` a `"base"`. |
| La computadora se pone lenta con la IA | Cambia `"sugerencias_ia"` a `false`. Te sigue sugiriendo lo que esté en tu base. |
| El atajo no funciona | Otro programa lo está usando. Cámbialo en `config.json` (por ejemplo `"ctrl+alt+k"`). |
| Se abrió con el ícono y no hace nada | Revisa el archivo `app.log` en la carpeta de la app y mándamelo. |

---

## 5. Ajustes (`config.json`)

Ábrelo con el Bloc de notas. Cambia solo lo que está después de los dos puntos y guarda. Después cierra y vuelve a abrir la app.

| Ajuste | Qué hace |
|---|---|
| `modelo_whisper` | Calidad de la transcripción: `base` (rápido), `small` (normal), `medium` (mejor, pero más lento). |
| `modelo_ollama` | El modelo que arma la nota y las sugerencias de IA. |
| `idioma_nota` | `en` para escribir la nota en inglés, `es` para español. |
| `carpeta_notas` | Dónde se guardan las notas. Si lo dejas vacío, van a `Documentos\NotasLlamadas`. |
| `traducir` | `true` o `false`: prende o apaga la traducción. |
| `traducir_yo` | `true` para traducir también lo que dices tú. |
| `sugerencias_ia` | `false` para usar solo tu base, sin la IA. |
| `auto_detectar_llamada` | `false` para que no se active sola y usar solo el atajo. |
| `apps_llamada` | Los programas que activan la app cuando usan el micrófono. |
| `atajo_iniciar_detener`, `atajo_sugerir`, `atajo_mostrar_ocultar` | Los atajos de teclado. |
| `microfono` / `salida_audio` | Parte del nombre del micrófono o de los audífonos. Si lo dejas vacío, usa los de Windows. |
| `sensibilidad_voz` | Qué tan fuerte tiene que sonar algo para contarlo como voz. |
| `hilos_ollama` | Cuántos núcleos usa la IA. Bájalo a 3 si la computadora se pone lenta. |

---

**Herramientas que usa (todas gratis y locales):** faster-whisper (transcripción), modelos de Argos Translate (traducción), Ollama con Qwen 2.5 (notas y sugerencias) y PySide6 (ventana).
