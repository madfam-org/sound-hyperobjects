# Sound hyperobjects

A public collection of vibratory sound complexes for Vibes. Each cartridge
owns an executable graph. A geometry twin supplies the physical target, its tuning
and, for a string, the length that actually vibrates. The same graph can also be
driven by a frequency in the Vibes lab.

| Cartridge | Excitation | Try it |
| --- | --- | --- |
| [Finger pluck](finger-pluck/docs/README.md) | 112 mm from the saddle | String 3, fret 5 |
| [Bridge pluck](bridge-pluck/docs/README.md) | 36 mm from the saddle | Compare the same position |
| [Struck tine](reed-tine/docs/README.md) | Four inharmonic modes | Free input at 220 Hz |

All three studies are original simulations. The geometry pack is unmeasured.
The [MIT licence](LICENSE) covers the original sound graphs and documentation.
The geometry retains its own notice and licence.

## Pair a graph with geometry

Run from this directory with the sound-enabled
[hyperobjects-spec](https://github.com/madfam-org/hyperobjects-spec) checkout and
a verified classical guitar twin. The [CI workflow](.github/workflows/ci.yml) pins the validator. Use Python 3.11 or later with the spec's base dependencies.

```sh
export PYTHONPATH=../hyperobjects-spec/src
python=../hyperobjects-spec/.venv/bin/python
pack=../nuit-one/apps/web/static/twins/fretted-neck-assembly/classical-650
out=$(mktemp -d)
"$python" -m hyperobjects_sound.cli check .
"$python" -m graph_census.cli . --list --gate graph-waiting.json
"$python" -m hyperobjects_sound.cli build . --twin "$pack" --out "$out/guitar.json"
"$python" -m hyperobjects_sound.cli verify . --twin "$pack" --bank "$out/guitar.json"
"$python" -m hyperobjects_sound.cli render . --twin "$pack" --complex finger-pluck \
  --playable string_3 --fret fret_5 --out "$out/C4.wav"
echo "$out"
```

The two string graphs each yield 120 voices for this six-string neck. Their
pluck distances sample different points on the standing wave. Compare C4 on
string 3 at fret 5 with C4 on string 2 at fret 1. The pitch stays fixed while
the effective length and the relative strengths of the modes change.
The tine graph joins a bank only when the twin has a pitched tine.

## Author a cartridge

1. Start a lowercase, hyphenated directory at the root. Its name must match
   the `slug` in `project.json`. Supply a version, English and Spanish names,
   the origin and limits of the values in `basis`, and `"licence": "MIT"`.
2. Point `graph_file` to `sound.graph.json`. Use the native graph envelope
   with `kernel` set to `sound`, units in millimetres, and one output named
   `voice`. Keep all synthesis parameters in the graph.
3. Wire `drive` into `pluck` or `strike`. Feed that excitation and a `partials`
   branch into `resonate`, then connect `envelope`. A `decay` node may scale
   the branch's times before resonance. The graph accepts literal data only.
4. Give every mode a frequency ratio, relative gain and time in seconds to
   fall 60 dB. Begin at ratio 1, increase strictly, and use integer ratios for
   strings. Document a listening comparison under `docs/`.
5. Check the collection and compile against every intended twin. Keep banks,
   recordings and derived files outside the source cartridges and twin packs.

Boundary — [public ecosystem contracts](https://github.com/madfam-org/solarpunk-foundry).
This collection contains source studies only. Vibes handles vibration and frequency,
and Nuit One handles performance and listening.
