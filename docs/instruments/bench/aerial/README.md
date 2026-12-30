# Theremin hand sweeps · Movimiento de la mano en el theremín

[Credits · Créditos](sources.jsonl) · [28 spans · 28 pasajes](regions.csv) · [Counts · Conteos](snapshot.json) · [Measurement · Medición](../aerial.py) · [Field check · Prueba de campo](../test_aerial.py)

The [theremin graph](../../../../theremin/sound.graph.json) maps the gap from the pitch rod to the hand to 61 chromatic positions, C2 through C7. To move from A4 to A5 in one second, start at port 33 and pass port 45 as the destination. Port numbers start at zero.

El [grafo del theremín](../../../../theremin/sound.graph.json) relaciona la distancia entre la antena de tono y la mano con 61 posiciones cromáticas, de do2 a do7. Para pasar de la4 a la5 en un segundo, elige el puerto 33 y termina en el 45. El primer puerto es el cero.

```js
import { prepare, sweepAt } from "./player/perform.mjs";
import { render } from "./player/audio.mjs";
import { observer } from "./player/motion.mjs";

const voice = prepare(program, 33, {
    seconds: 3, rate: 48000, sweep: { to: 45, ms: 1000 }
});
const samples = render(voice);
const hand = sweepAt(voice, 0.5);
const frame = observer(voice)(0.5);
```

### Distance and pitch

The hand starts and ends at rest and follows a half cosine in millimetres.
At 500 ms the model puts the hand 104.32 mm from the rod, giving 605.46 Hz.
Halfway in distance differs from halfway in pitch. The [antenna solver](../../design/electronics.py)
uses a conducting sphere and a 77-segment rod. The graph stores the beat
frequency and its slope at each solved gap. The player uses cubic Hermite
interpolation between gaps, integrates frequency into phase, and follows the
six mixer harmonics in amplitude and phase. An independent solve checks
1,536 times across four sweeps with a tolerance of 0.005 cents. This checks
the numerical approximation. The physical design remains unmeasured.

Choose a different end port and an integer duration of 100–2,400 ms.
The sweep replaces automatic pitch drift. After arrival the end frequency
holds for the remainder of the note. Releasing or ending the take early
can cut the movement short. A fixed port remains the default. Both the audio
and the observer can revisit a time without referring to the previous frame.
No recording is loaded to play a sound.

### Distancia y frecuencia

La mano parte y termina en reposo. Recorre una curva de medio coseno en
milímetros. A los 500 ms el modelo sitúa la mano a 104,32 mm de la antena
y produce 605,46 Hz. La mitad del recorrido tiene un tono distinto al punto
medio entre las dos frecuencias. El grafo conserva la frecuencia y su pendiente
en cada posición. El reproductor interpola la respuesta de la antena,
integra la frecuencia para conservar la fase y ajusta los seis armónicos
del mezclador. La prueba contrasta 1.536 instantes con el cálculo de una
esfera conductora frente a una antena de 77 segmentos. La tolerancia de
0,005 cents mide la aproximación numérica. Falta medir un ejemplar físico.

Elige otro puerto de destino y una duración entera de 100 a 2.400 ms.
El gesto sustituye la variación automática del tono y mantiene la frecuencia
final hasta soltar la nota. Si la toma termina antes, el recorrido se acorta.
La posición fija sigue disponible. Se puede volver a cualquier instante
sin reproducir el audio anterior. El sonido se genera a partir del grafo.

### Recorded range · Registro de las grabaciones

[realtheremin](https://freesound.org/people/realtheremin/packs/28117/) released
six HypnoTones sound effects under [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/).
The ledger identifies each recording, creator, source page, and the exact
lossy Freesound preview analysed. The original AIFF names identify the uploads.
The hashes cover the MP3 previews. Audio remains outside this repository.

| Windows · Ventanas | Count · Cantidad |
| --- | ---: |
| Estimated pitch inside C2–C7 · Estimación dentro de do2–do7 | 4,703 |
| Below · Por debajo | 170 |
| Above · Por encima | 122 |
| Total | 4,995 |
| Estimate within 50 cents of strongest peak · A 50 cents o menos del pico dominante | 3,820 |

These estimates describe the available range. Hand positions, tuning, room
and performance settings are unknown. Peaks can move or split inside a window.
The 1,175 disagreements need particular care. These effects do not contribute
to training, fixed-note comparisons or reserved scores.

Los seis efectos HypnoTones de realtheremin se publicaron bajo CC0 1.0.
Se analizaron las vistas previas MP3 de Freesound. El registro conserva
la autoría, la licencia, el enlace y la huella digital de cada archivo.
Desconocemos la posición de la mano, la afinación y la sala. En 1.175
ventanas la estimación y el pico dominante difieren en más de 50 cents.
Estos datos describen el registro observado y quedan fuera del ajuste,
las comparaciones de notas fijas y las pruebas con muestras reservadas.

### Reproduction · Reproducción

From `docs/instruments`, `python -m bench.aerial` verifies the published
tables without network access. For a new measurement, keep the six
ledger-matched previews as `501042.mp3` through `501047.mp3` in an
external folder. Use NumPy 1.26.4, SciPy 1.17.0, SoundFile 0.13.1 and
libsndfile 1.2.2. Both paths must be outside the commons.

```sh
python -m bench.aerial --cache "$PREVIEWS" --out "$NEW_RESULTS"
python -m unittest bench.test_aerial
```

The detector averages the stereo pair, finds 10 ms blocks above 1% of
the maximum block RMS and splits at gaps of about two seconds. Each
span resamples from 44.1 to 48 kHz. It analyses 250 ms windows every
100 ms above 2% of the peak block RMS. The common harmonic estimator
refines the fundamental without stiffness. Each row reports the 5th,
50th and 95th percentiles and counts range and peak agreement separately.

Desde `docs/instruments`, `python -m bench.aerial` verifica los resultados
sin conexión. Para repetir las mediciones usa las seis vistas previas
identificadas en el registro y una carpeta de salida nueva, ambas fuera
del repositorio. Se promedian los dos canales y se separan los pasajes
con pausas de unos dos segundos. Las ventanas de 250 ms avanzan cada
100 ms. Las filas incluyen los percentiles 5, 50 y 95 y los conteos
de cobertura y coincidencia con el pico dominante.
