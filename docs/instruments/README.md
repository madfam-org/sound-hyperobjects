# Physical instruments · Instrumentos físicos

[Playable graphs](../../README.md#play-a-physical-instrument) · [Selection](selection/README.md) · [Measurements](references/README.md) · [Methods](METHODS.md) · [Held-out results](evaluation/README.md) · [Record a specimen](bench/README.md) · [Additional notes](bench/observations/README.md)

A gesture names a part of the solid instrument and the sources it excites. A
hammer can set three piano strings in motion. Two frets can excite the same
wire over different lengths. This distinction survives compilation. The graph
contains everything a player needs for a new gesture, including relative spatial
motion. It requires no recording, network connection, CAD kernel or audio plugin.

Cada gesto conecta un control del instrumento con uno o más elementos que
vibran. Un martillo puede golpear tres cuerdas a la vez. El grafo conserva la
geometría necesaria para calcular una ejecución nueva sin reproducir muestras.
La onda describe la señal digital estéreo. El movimiento relativo representa
una predicción del modelo, sin unidades de presión ni de desplazamiento reales.

[Playing gestures](playing/README.md) explains how the current player
shapes tone and decay and moves a pick across paired or tripled strings.
Use the [comparison command](playing/README.md#compare-a-single-response)
to hear it beside the reference player below.

## Play one contact

Use Python 3.11 or later and Node.js 22. The shared compiler only needs its
base dependencies. From the root of this repository, with a clean output
directory outside the source tree, run the following commands.

```sh
python -m pip install "hyperobjects-spec @ git+https://github.com/madfam-org/hyperobjects-spec.git@e13c4e7f87bc246eda9b32d32227d8ffb1f41d58"
out=$(mktemp -d)
ho-sound program classical-guitar/sound.graph.json --out "$out/guitar.json"
player=docs/instruments/player/play.mjs
node "$player" "$out/guitar.json" --list
node "$player" "$out/guitar.json" 100 --velocity 0.65 --seconds 4 \
  --rate 48000 --out "$out/open-E2.wav"
node "$player" "$out/guitar.json" 112 --velocity 0.65 --seconds 4 \
  --calibration 0 --out "$out/fret-12.wav"
```

Each result is a stereo signed 24-bit PCM WAV. Ports start at zero. The list
gives the two names, the target and the responding nodes. Hold the port and
effort fixed when comparing two settings. A lower string's open E and twelfth
fret differ in length, stiffness effects and bridge coupling. A 12-semitone
transposition alone cannot reproduce all three changes.

The CLI accepts `--rate` (24000–192000), `--seconds` (0.015–60), `--gate` (seconds
until release), `--velocity`, `--hardness`, `--contact` and `--calibration`
(unit interval), `--cents` (±1200), `--seed` and `--technique`. Contact moves
along a string or bar, along a shell profile, or radially across a membrane.
A fixed support bounds the effective contact. A flute uses its sounding length
and fingering. Technique labels are instrument-specific, e.g. `pizzicato` for
bowed strings, `nail` for a brighter pluck or `short` for a short gate.

To hear the [electric guitar](../../electric-guitar/docs/README.md) on the
same part of the same string, play A3 twice. Use the two paths on their own
or repeat both at `--velocity 0.60`. The pickup is the default. The clean
setting selects a separate fitted response. Both use the same mechanical
model and need no recorded audio.

```sh
ho-sound program electric-guitar/sound.graph.json --out "$out/electric.json"
for path in main clean
do
  node "$player" "$out/electric.json" 48 --velocity 0.30 --technique "$path" \
    --rate 96000 --seconds 2 --out "$out/A3-$path.wav"
done
```

En la [prueba de intensidades](bench/transfer/effort/README.md) elige
`main` para la señal directa de la pastilla o `clean` para la respuesta
del amplificador en limpio. Compara la misma nota al 30 % y al 60 %.
La geometría y el punto de contacto son iguales en ambas versiones.

For a wind or free reed, add `--airRiseMs 400` to bring up the air supply
over 400 ms. The option accepts 0–2,000 ms. The default of zero keeps the
original attack. Use `airRiseMs` in the JavaScript settings. The motion and
audio use the same rising drive. A bellows uses an exponential fill over
four time constants. The other air gestures use a half cosine. Jet noise can
precede the sustained tone. Releasing during the rise stops the increase.
This is a controllable approximation. Read the [isolated comparisons](bench/observations/README.md)
for timing, spectral tradeoffs and alternative gestures on two instruments.

## Read the sound and the field together

The file produced by `ho-sound program` is a lowered graph. Every player uses
the same pure ECMAScript modules. No native bindings or package manager are
required to play it. In the following code `program` is the parsed JSON.

```js
import { prepare } from "./player/perform.mjs"
import { Renderer } from "./player/audio.mjs"
import { observer, trace } from "./player/motion.mjs"

const voice = prepare(program, 100, { rate: 48000, seconds: 4, velocity: 0.65 })
const audio = new Renderer(voice)
const [left, right] = audio.read(12000)
const at = observer(voice)
const sample = 1920
const frame = at(sample / voice.c.rate)
const pressure = trace(left, sample, 480, 320)
const snapshot = structuredClone(frame)
const earlier = at((sample - 1) / voice.c.rate)
```

- `Renderer.read(n)` returns the next frames on both channels. The upper
  bound is `remaining`. The same seed and rate produce identical samples
  across different chunk sizes on the same runtime. Keep the actual rendered
  frames for the waveform, including noise, release and any output processing.
- `observer` evaluates any time independently. It reuses its arrays. Each
  span specifies the emitting part, field kind and local coordinates. Use
  `radial` only for angular expansions. An asymmetric loaded head supplies
  a ray. A circuit has a voltage trace. A vessel can have a scalar pressure.
  The plate field includes its mask. Holes are outside the vibrating material.
- `trace` gives the min, max and interpolated value in each column and marks
  gaps outside the capture. Its levels are digital full scale. A generated
  signal cannot establish sound pressure in pascals at the listener.
- `pitchColour` assigns each semitone 30° of hue, repeating by octave with
  C at 32°. This is an optional perceptual convention. The strongest partial,
  nominal note and estimated fundamental can differ.
- For responsive preview, `live: true` keeps up to 144 energetic modes per
  gesture. Offline playback retains up to 2,048. The solver stores modes to
  21.8 kHz, with a guard band at lower sample rates. A higher output rate
  changes the time grid and leaves the model's acoustic bandwidth unchanged.
  Above 48 kHz the diffuse excitation shares a 48 kHz timebase, so air, friction
  and contact noise keep their timing across exports. The [207-position
  comparison](bench/rates/) includes both channels and checks streaming
  against complete renders at 48, 96 and 192 kHz.

## What the comparisons tell us

On the [tone and decay replay](bench/balance/README.md), the median
spectral error across the same 478 top-50 pairs went from 9.16 to
8.73 dB with the additional adjustment. It fell on 306 pairs, rose on
54 and stayed the same on 118. Across the 35 represented instruments,
21 had lower median spectral error, 13 were unchanged and one, the
recorder, had higher error. Six had higher median level error. These
are regression checks against earlier observations of other instruments.

The [reference player replay](evaluation/README.md) includes the matched observations,
per-instrument results, misses and cases where calibration made an error larger.
The fifty selected designs have 2,716 playing positions. For 35 designs with
reserved observations, median spectral error across 478 matched comparisons
fell from 13.45 to 9.16 dB with calibration. The
[effort study](bench/transfer/effort/README.md) left each development
pitch out in turn. Against the previous release, the four revised models
improved on 55 of 80 reserved comparisons and worsened on nine. All
reserved figures revisit published results. The other 15 designs have
no reserved comparison.

See the [grouped development tests](bench/transfer/README.md) for all
44 fits. Separate studies test [mallet decay](bench/mallets/README.md) and
[air rise time](bench/observations/README.md).
[146 additional strikes](bench/strikes/README.md) test the published
decay settings on other recordings. A further [38 positions](bench/notes/README.md)
compare bağlama, mandolin and synthesizer graphs with CC0 recordings,
including the saw and pulse oscillators separately. These numbers describe
digital signals. No build has been checked against a physical specimen.

[Moving the theremin hand](bench/aerial/README.md) follows the pitch rod’s
field between positions. A separate study reports pitch ranges from
28 moving tones across six CC0 effects.

Los cincuenta diseños seleccionados permiten 2.716 posiciones de ejecución.
El [informe de evaluación](evaluation/README.md) incluye las 478 comparaciones
de 35 diseños con muestras reservadas, los casos sin correspondencia y las
diferencias que aumentaron tras la calibración. El error espectral mediano
pasó de 13,45 a 9,16 dB. En los cuatro modelos revisados bajó en
55 casos de 80 y subió en nueve. Volvimos a evaluar tomas con resultados
ya publicados. En los otros quince diseños faltan tomas reservadas.

La [prueba por grupos](bench/transfer/README.md) abarca los 44 ajustes.
Los estudios de [percusión](bench/mallets/README.md)
y [entrada de aire](bench/observations/README.md) se presentan por separado.
En otra [prueba con 146 golpes](bench/strikes/README.md) comparamos las dos
versiones publicadas con grabaciones ajenas al ajuste.
En [otras 38 posiciones](bench/notes/README.md) se comparan el bağlama,
la mandolina y el sintetizador con grabaciones CC0. En este último se
pueden examinar los dos osciladores por separado.
Falta contrastar los modelos con mediciones de instrumentos físicos concretos.

[El recorrido de la mano en el theremín](bench/aerial/README.md) sigue el
campo de la antena entre posiciones. Otro estudio describe el registro de
28 pasajes móviles en seis efectos CC0.

## Inspect the source

The final `perform` node binds both the conventional probe and the full
performance network. Each vibrating element has a typed graph node. Surface
grids, relative phases and radiation paths are data. A graph carries no
executable mappings. `meta.study` supplies the small frequency preview.
It is a single calibration-free contact with at most 32 spectral lines.
The existing fixed guitar bank and recording-study player remain separate.

The [per-instrument notes](../../README.md#play-a-physical-instrument) name the
assembly commit, contacts and calibration IDs. The [MIT licence](../../LICENSE)
covers this repository's original graphs and player. Meshes, cartridge source
and drawings keep [their own terms](https://github.com/madfam-org/solid-hyperobjects).
The records in the fit have separate [credits and terms](../../NOTICE.md).
Vibes provides frequency exploration and measurement. Nuit One owns musical
performance and practice. The same graph can serve both without exporting a
recording of a composition.


## Rebuild from a solid

When rebuilding the synthesizer, the ladder solver rounds its effort
slope to six decimal places before it writes the optional field. The
original graph includes an explicit zero on 49 of the 74 fundamentals.
A fresh solve now omits all of those zeros. Both forms decode to the
same modes. A new export therefore has different bytes. Use the stored
graph for a release that requires its exact digest.

Reproduction involves two checkouts of the [specification](https://github.com/madfam-org/hyperobjects-spec).
The assembly validator and analysis exporter use the geometry revision printed below.
The sound compiler includes the later performance nodes. A different CAD kernel
or tessellation may give a different mesh. Keep the certificate from the run.
The recorded exports used Python 3.13.7, CadQuery 2.7.0 and OCP 7.8.1.1.post1.

1. Check out the [solid commons](https://github.com/madfam-org/solid-hyperobjects)
   at the revision linked in the instrument notes. Use a clean tree for each
   export. Set `SOLIDS` to its absolute path and `TWINS` to an empty scratch directory.
2. Use a clean checkout of [the export revision](https://github.com/madfam-org/hyperobjects-spec/tree/e303c166107fe08136845d23d86d35a264b841c8)
   with the `geometry` extra installed. From the solid root, run the example below.
   Other instruments use defaults without `--preset`. The euphonium uses 0.009 mm
   and 0.06 radians. The rest use 0.018 mm and 0.09 radians. The analysis profile
   uses absolute deflection in millimetres and float positions.

```sh
y4d-spec twin build assemblies/classical-guitar/assembly.json \
  --commons . --preset assemblies/classical-guitar/classical-650.preset.json \
  --analysis --tolerance 0.018 --angular-tolerance 0.09 \
  --out "$TWINS/classical-guitar"
```

3. Return to this directory with the [sound compiler](https://github.com/madfam-org/hyperobjects-spec/tree/e13c4e7f87bc246eda9b32d32227d8ffb1f41d58),
   Node.js 22, NumPy 1.26.4 and SciPy 1.17.0. The solver checks the assembly
   digest, local transforms, named components and actual mesh. It writes a
   fresh directory per instrument. `--physics-only` works without source
   material. To reproduce a published calibration, use `--cache "$MEASUREMENTS"`
   instead, following the [measurement protocol](references/README.md). Keep
   the cache outside the repository. Its checksums are mandatory.

```sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
out=$(mktemp -d)
python -m design.solve "$TWINS/classical-guitar" --commons "$SOLIDS" \
  --out "$out" --physics-only
ho-sound program "$out/classical-guitar/sound.graph.json" \
  --twin "$TWINS/classical-guitar" --out "$out/check.json"
```

4. Audit the published checkout offline. The optional `--packs "$TWINS"`
   on `design.audit` verifies every graph against its own exported pack.
   `--cache "$MEASUREMENTS"` repeats the fit. A deliberately uncalibrated
   local variant of a calibrated graph will differ from the publication.

```sh
python -m references.catalog
python -m unittest discover -t . -s references
python -m unittest discover -t . -s design
python -m design.audit --complete --playback sample
python -m design.evaluate --check evaluation
python -m design.index --check
node --test player/player.test.mjs
```

Read [how the approximations work](METHODS.md) before comparing different
builds. Small changes in a mesh, linear algebra library or eigenvector basis
can alter the last digits or the ordering of nearly degenerate modes. Verify
the new hashes and inspect the response before accepting a regenerated graph.

For a release, use `python -m design.audit --complete --playback all` to
exercise every position at five settings. The short renders cover soft and
hard contacts, detuning, live and offline detail and rates from 24 to 96 kHz.
Each trial checks both channels, a stream boundary, finite motion on each
axis and a backwards seek. The quicker `sample` check covers the first,
middle and last positions at 48 kHz. These tests catch missing or invalid
signals. Use the separate evaluation report to assess acoustic agreement.
