# Playing a course · Pulsar un orden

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
