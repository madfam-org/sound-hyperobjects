# Playing gestures · Gestos de ejecución

[Physical instruments](../README.md) · [Player](../player/) · [Tests](gesture.test.mjs)

A course is a group of strings played together. On a mandolin, moving
the pick from one end of the vibrating span to the other changes the
distance it must travel **between** the two wires. The same geometry
also changes when a fret shortens both strings.

Use `prepareGesture` with a compiled program. Pass its result to the
same [renderer](../player/audio.mjs) and [observer](../player/motion.mjs).
An omitted stroke excites the strings simultaneously. The optional
`forward` and `reverse` instructions traverse the course in graph order
and in the opposite order. They describe a single note.

```js
import { prepareGesture } from "./gesture.mjs";
import { render } from "../player/audio.mjs";
import { observer } from "../player/motion.mjs";

const plan = prepareGesture(mandolin, 7, {
  stroke: "reverse", contact: 0.67, seconds: 1.5, rate: 48000,
});
const [left, right] = render(plan);
const field = observer(plan);
console.table(plan.crossings);
console.log(field(plan.crossings[1].seconds / 2).span);
```

The active line goes from the nut or stop to the bridge contact. At
a fraction of that line, interpolate all three coordinates in millimetres.
Accumulate the distances between successive points. The playing speed
is set to **1 m/s**, so a 3.1 mm crossing takes 3.1 ms. The speed is
an explicit modelling choice. It has no specimen measurement behind it.

Each direct mode uses the delayed phase, attack, body response and
displacement. Retaining the shifted control times avoids rounding an
arrival to a sample or audio block. The model has a single diffuse
field for the course, so it averages the delayed powers. Sympathetic
strings retain their shared bridge response. There is no finger or
plectrum geometry, collision solve, or estimate of hand orientation.

The tests cover all 517 multi-string positions on mandolin, lute, oud,
qanun, bağlama and charango. Single strings keep their original timing.
A piano hammer and a hurdy-gurdy wheel have different contact laws and
reject a pick stroke.

En la mandolina, el laúd, el oud, el qanun, la bağlama y el charango,
la púa puede recorrer las cuerdas de un orden en ambos sentidos. Cada
cuerda empieza a vibrar cuando la púa llega a ella. El recorrido se
calcula en tres dimensiones desde la cejuela o el punto de apoyo activo
hacia el puente. La velocidad de 1 m/s es una elección de interpretación.
Sin esa opción las cuerdas se excitan a la vez.

## Compare a single response

Compile the graph with the [pinned compiler](../README.md#play-one-contact).
From this directory, use Node 22 with an output folder that does not yet exist.

```sh
out=$(mktemp -d)
ho-sound program ../../../mandolin/sound.graph.json --out "$out/mandolin.json"
node compare.mjs "$out/mandolin.json" 7 --out "$out/pair" \
  --stroke reverse --contact 0.67 --velocity 0.37 --hardness 0.24
```

Listen to `reference.wav` and `playing.wav` at the same playback volume.
The files hold one stereo gesture each, at 24-bit resolution. They
use the same program, controls, duration and random seed. The reference
excites a course simultaneously and uses the original fit. The playing
path applies the requested stroke and any supported response adjustment.
The [comparison tool](compare.mjs) writes a JSON report with the applied
contact, arrivals, seed, sample rate and SHA-256 of the input and both
WAVs. A position without an adjustable contact reports `null`. The
tool rejects a contact override at such a position.

The two controls are independent.

- `stroke` changes the timing of direct sources in a course. Omit it for
  simultaneous excitation.
- `calibration` scales the fitted response and an optional, technique-specific
  adjustment to tone and decay. Zero uses the physical model alone.
  In JavaScript, `balance: false` keeps the original fit at any calibration.
  It still honours a stroke.

The [development and replay report](../bench/balance/) describes the
selection, limits and coverage. A missing profile, different twin, different
observation count or unsupported articulation uses the original response.
If a previously valid pitch goes missing or moves beyond 50 cents, the
pitch check withdraws that technique for the whole instrument. All 47
proposals passed after isolating the power of the partials from the noise.
The distribution checks the complete program and graph digests separately.
The new player does not change the stored graphs or the nine reference modules.

## Comparar una pulsación

El comando anterior genera dos archivos estéreo de 24 bits con la misma
posición, semilla y duración. En la referencia las cuerdas empiezan a
la vez. La ejecución aplica la dirección elegida y, cuando hay evidencia
suficiente, un ajuste de timbre y decaimiento propio de la técnica. El
informe muestra el instante de llegada a cada cuerda y si ambas señales
son idénticas. Con la calibración en cero solo se oye el modelo físico.
Se mantiene el estado de diseño sin medir.
