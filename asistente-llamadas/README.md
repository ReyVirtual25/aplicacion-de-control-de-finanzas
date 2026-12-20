# Asistente de llamadas (Fase 1)

Ventanita transparente que queda encima de Lightspeed. Mientras hablas, transcribe en vivo lo que dices tú ("Yo") y lo que dice el cliente ("Cliente"). Al terminar, arma una nota corta de dos párrafos con un botón para copiarla.

Todo corre en tu computadora y no cuesta nada. El audio no se guarda nunca. Solo se guardan las notas, en `Documentos\NotasLlamadas`.

---

## 1. Instalar (una sola vez)

**a) Python 3.12**
1. Entra a python.org, ve a Downloads y baja **Python 3.12** para Windows.
2. Al abrir el instalador, marca abajo la casilla **"Add Python to PATH"**. Esto es importante.
3. Presiona **Install Now**.

**b) Ollama (el modelo que arma la nota)**
1. Entra a ollama.com, baja la versión para Windows e instálala.
2. Abre **PowerShell** (tecla Windows, escribe "PowerShell", Enter) y pega esto:
   ```
   ollama pull qwen2.5:3b
   ```
3. Espera a que termine. Son unos 2 GB y se bajan una sola vez.

**c) La app**
1. Abre la carpeta `asistente-llamadas`.
2. Dale doble clic a **`instalar.bat`**.
3. Espera a que diga "Listo" (tarda unos minutos).

---

## 2. Usarla

1. Dale doble clic a **`iniciar.bat`**.
2. La primera vez tarda un poco porque baja el modelo de voz (unos 500 MB, una sola vez). Cuando el punto de arriba se ponga verde y diga "Listo", ya puedes usarla.
3. Cuando empiece la llamada, presiona **Ctrl+Alt+L** o el botón **Iniciar**.
4. Cuando termine la llamada, presiona otra vez **Ctrl+Alt+L** o **Detener**.
5. En unos segundos aparece la nota. Puedes editarla y presionar **Copiar** para pegarla donde quieras.

**Controles de la ventana**
- **Moverla:** arrástrala desde la barra de arriba o de abajo.
- **Cambiarle el tamaño:** jala la esquina de abajo a la derecha.
- **Transparencia:** usa la barrita de abajo.
- **Tamaño de la letra:** usa A- y A+.
- **Esconderla o mostrarla:** presiona Ctrl+Alt+H.
- La ventana recuerda dónde la dejaste y de qué tamaño.

**Consejo:** usa audífonos. Si el cliente suena por las bocinas, tu micrófono también lo capta y lo pone como "Yo".

---

## 3. Si algo no funciona

| Problema | Solución |
|---|---|
| No aparece nada de "Cliente" | Abre `ver_dispositivos.bat`, copia el nombre de tus audífonos de la lista "SALIDAS" y ponlo en `config.json` en `"salida_audio"`. |
| No aparece nada de "Yo" | Lo mismo, pero con tu micrófono de la lista "MICROFONOS", en `"microfono"`. |
| Dice "No pude conectar con Ollama" | Abre Ollama desde el menú de Windows y presiona **Reintentar**. |
| No detecta cuando hablo bajito | En `config.json`, baja `"sensibilidad_voz"` a `0.004`. |
| Detecta ruido como si fuera voz | Sube `"sensibilidad_voz"` a `0.015`. |
| El atajo no funciona | Otro programa lo está usando. Cámbialo en `config.json` (por ejemplo `"ctrl+alt+k"`). |

Si sale cualquier otro error, toma una foto de la ventana negra que abre `iniciar.bat` y mándamela.

---

## 4. Ajustes (`config.json`)

Ábrelo con el Bloc de notas. Cambia solo lo que está después de los dos puntos y guarda.

| Ajuste | Qué hace |
|---|---|
| `modelo_whisper` | Calidad de la transcripción: `base` (rápido), `small` (normal), `medium` (mejor, pero más lento). |
| `dispositivo` | `cpu` usa el procesador. Si tienes tarjeta NVIDIA, avísame y la configuramos. |
| `modelo_ollama` | El modelo que arma la nota. |
| `idioma_nota` | `en` para escribir la nota en inglés, `es` para español. |
| `carpeta_notas` | Dónde se guardan las notas. Si lo dejas vacío, van a `Documentos\NotasLlamadas`. |
| `atajo_iniciar_detener` | El atajo para iniciar y detener. |
| `atajo_mostrar_ocultar` | El atajo para esconder y mostrar la ventana. |
| `microfono` / `salida_audio` | Parte del nombre del micrófono o de los audífonos. Si lo dejas vacío, usa los de Windows. |
| `sensibilidad_voz` | Qué tan fuerte tiene que sonar algo para contarlo como voz. |
| `silencio_fin_seg` | Cuántos segundos de pausa marcan el final de una frase. |

---

## Próximas fases

- **Fase 2:** traducción en vivo debajo de cada frase.
- **Fase 3:** base de conocimiento de seguros y respuestas sugeridas.
- **Fase 4:** que se abra sola con Lightspeed y un archivo `.exe` para abrirla con doble clic.
