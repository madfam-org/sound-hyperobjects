# Sound hyperobjects

Explore **1,221 native graphs** for instruments, nature, human voices and animals.
Open the [Vibes lab](https://vibes-lab.madfam.io/) to hear a short synthesis,
inspect the node graph and change its reference frequency. Every cartridge has
an English and Spanish name, an explanation of its origin and a listening comparison.

The original collection below also has a separate [instrument section](#play-a-physical-instrument) for geometry-driven synthesis.

| Family | Hand-authored | From CC0 recordings | Browse |
| --- | ---: | ---: | --- |
| Instruments | 8 | 500 | [Strings, brass, woodwinds, piano and percussion](https://vibes-lab.madfam.io/?family=instruments) |
| Nature | 8 | 250 | [Water, weather and other natural sounds](https://vibes-lab.madfam.io/?family=nature) |
| Animals | 8 | 250 | [Birds, insects, amphibians and mammals](https://vibes-lab.madfam.io/?family=animals) |
| Human voices | 8 | 127 | [Vowels, breathing and other nonverbal sounds](https://vibes-lab.madfam.io/?family=voices) |

The [recording directory](docs/CATALOGUE.md) lists all 1,127 source-based
models. Compare a [piccolo](vsco-piccolo-sustain-g6-9509e21/docs/README.md)
with [thunder](fsd-thunder-151849/docs/README.md). Both have a dominant
peak. Their weaker peaks sit at very different multiples of the reference.

The [MIT licence](LICENSE) covers the original graph definitions and tools.
[Source credits](NOTICE.md) preserve the separate CC0 terms and the CC BY 4.0
dataset attribution. No audio is distributed. The [source lock](docs/sources.jsonl)
and [analysis guide](docs/importer/README.md) let you verify and rebuild
models from the pinned sources. Geometry retains its own notice and licence.

## Listen from a single graph

Each of the 1,127 recording-based studies adds moving tones, fast details,
short bursts, stochastic texture and a loudness contour to the original
frequency probe. The 12 connected nodes can reproduce the selected interval
offline. The original recording is needed only to refit or compare it.
Versions 0.2.1 and 0.2.2 use the same graph format. Version 0.2.2 refines
the overlapping layers together where this improves the measured fit.

Install the [shared sound pack](https://github.com/madfam-org/hyperobjects-spec/blob/main/docs/SOUND_COMPLEXES.md)
with the base specification. Run this from the repository root, using a new
output path outside the checkout.

```sh
ho-sound audition fsd-bark-100032/sound.graph.json --out ../bark.wav
```

The result is a simulated mono or stereo 24-bit WAV at 44,100 Hz. The
[fit and replay guide](docs/importer/README.md) explains which information
is retained. The 32 authored studies below have no recording to reconstruct.
Use Vibes to play them or inspect their modal response.

<!-- physical:start -->
## Play a physical instrument

These **62 instruments** provide **3,575 gestures**. 50 belong to the [selection of 50](docs/instruments/selection/README.md).
A dash marks a companion model. The last column gives the source of the
optional calibration and its number of observations. All builds are unmeasured.
The [player guide](docs/instruments/README.md) explains how to play each contact,
see its motion and compare the spectrum with and without calibration.
Read the [reserved-set replay](docs/instruments/evaluation/README.md)
for the coverage, errors and limitations of each instrument.
Examine [pitch and take omissions](docs/instruments/bench/transfer/README.md),
[mallet decay](docs/instruments/bench/mallets/README.md),
[air rise time](docs/instruments/bench/observations/README.md) and
[a separate test on 146 new strikes](docs/instruments/bench/strikes/README.md).

| Rank | Instrument · Instrumento | Gestures | Calibration |
| ---: | --- | ---: | --- |
| 1 | [Classical guitar · Guitarra clásica](classical-guitar/docs/README.md) | 120 | Same instrument type (38) |
| 2 | [Piano · Piano](piano/docs/README.md) | 88 | Same instrument type (158) |
| 3 | [Violin · Violín](violin/docs/README.md) | 148 | Same instrument type (93) |
| 4 | [Transverse flute · Flauta travesera](flute/docs/README.md) | 37 | Same instrument type (47) |
| 5 | [Tenor saxophone · Saxofón tenor](saxophone/docs/README.md) | 33 | Same instrument type (36) |
| 6 | [Pipe organ · Órgano de tubos](pipe-organ/docs/README.md) | 49 | Same instrument type (30) |
| 7 | [Accordion · Acordeón](accordion/docs/README.md) | 37 | Same instrument type (14) |
| 8 | [Drum kit · Batería](drum-kit/docs/README.md) | 11 | Component recordings (366) |
| 9 | [Clarinet · Clarinete](clarinet/docs/README.md) | 42 | Same instrument type (36) |
| 10 | [Trumpet · Trompeta](trumpet/docs/README.md) | 31 | Same instrument type (67) |
| 11 | [Pedal harp · Arpa de pedales](harp/docs/README.md) | 137 | Same instrument type (83) |
| 12 | [Theremin · Theremín](theremin/docs/README.md) | 61 | Model only |
| 13 | [Electric guitar · Guitarra eléctrica](electric-guitar/docs/README.md) | 138 | Same instrument type (196) |
| 14 | [Harpsichord · Clave](harpsichord/docs/README.md) | 61 | Same instrument type (46) |
| 15 | [Oboe · Oboe](oboe/docs/README.md) | 34 | Same instrument type (38) |
| 16 | [Bassoon · Fagot](bassoon/docs/README.md) | 42 | Same instrument type (44) |
| 17 | [Bagpipe · Gaita](bagpipe/docs/README.md) | 9 | Same instrument type (17) |
| 18 | [Mandolin · Mandolina](mandolin/docs/README.md) | 80 | Model only |
| 19 | [French horn · Corno francés](horn/docs/README.md) | 43 | Same instrument type (41) |
| 20 | [Trombone · Trombón](trombone/docs/README.md) | 33 | Same instrument type (190) |
| 21 | [Tabla · Tabla](tabla/docs/README.md) | 7 | Same instrument type (22) |
| 22 | [Synthesizer · Sintetizador](synthesizer/docs/README.md) | 37 | Model only |
| 23 | [Six-course lute · Laúd de seis órdenes](lute/docs/README.md) | 54 | Model only |
| 24 | [Oud · Laúd árabe](oud/docs/README.md) | 150 | Model only |
| 25 | [Tuba · Tuba](tuba/docs/README.md) | 33 | Same instrument type (28) |
| 26 | [Harmonica · Armónica](harmonica/docs/README.md) | 20 | Same instrument type (35) |
| 27 | [Sitar · Sitar](sitar/docs/README.md) | 100 | Same instrument type (21) |
| 28 | [Xylophone · Xilófono](xylophone/docs/README.md) | 44 | Same instrument type (35) |
| 29 | [Recorder · Flauta dulce](recorder/docs/README.md) | 27 | Same instrument type (40) |
| 30 | [Seven-string lyre · Lira de siete cuerdas](lyre/docs/README.md) | 7 | Same instrument type (101) |
| 31 | [Jaw harp · Birimbao](jaw-harp/docs/README.md) | 15 | Same instrument type (38) |
| 32 | [Five-string banjo · Banjo de cinco cuerdas](banjo/docs/README.md) | 110 | Related instrument (45) |
| 33 | [Dombra · Dombra](dombra/docs/README.md) | 40 | Model only |
| 34 | [Hurdy-gurdy · Zanfona](hurdy-gurdy/docs/README.md) | 29 | Model only |
| 35 | [Handbell · Campana de mano](bell/docs/README.md) | 2 | Same instrument type (2) |
| 36 | [Ocarina · Ocarina](ocarina/docs/README.md) | 21 | Same instrument type (21) |
| 37 | [Prima balalaika · Balalaica prima](balalaika/docs/README.md) | 72 | Model only |
| 38 | [Sarasvati veena · Vina Sarasvati](veena/docs/README.md) | 103 | Model only |
| 39 | [Tambourine · Pandereta](tambourine/docs/README.md) | 2 | Same instrument type (17) |
| 40 | [Concert zither · Cítara de concierto](zither/docs/README.md) | 177 | Same instrument type (72) |
| 41 | [Qanun · Qanun](qanun/docs/README.md) | 117 | Same instrument type (14) |
| 42 | [Reed organ · Armonio](reed-organ/docs/README.md) | 49 | Model only |
| 43 | [Didgeridoo · Didyeridú](didgeridoo/docs/README.md) | 3 | Same instrument type (2) |
| 44 | [Gong · Gong](gong/docs/README.md) | 2 | Same instrument type (6) |
| 45 | [Short-neck bağlama · Bağlama de mástil corto](baglama/docs/README.md) | 60 | Model only |
| 46 | [Timpani · Timbales sinfónicos](timpani/docs/README.md) | 10 | Same instrument type (57) |
| 47 | [Hand cymbal · Platillo de choque](cymbal/docs/README.md) | 2 | Same instrument type (38) |
| 48 | [Morin khuur · Morin khuur](morin-khuur/docs/README.md) | 50 | Model only |
| 49 | [Concert cimbalom · Címbalo de concierto](cimbalom/docs/README.md) | 58 | Model only |
| 50 | [Shamisen · Shamisen](shamisen/docs/README.md) | 81 | Model only |
| — | [Electric bass · Bajo eléctrico](bass-guitar/docs/README.md) | 92 | Same instrument type (19) |
| — | [Celesta · Celesta](celesta/docs/README.md) | 56 | Model only |
| — | [Cello · Violonchelo](cello/docs/README.md) | 128 | Same instrument type (43) |
| — | [Charango · Charango](charango/docs/README.md) | 90 | Model only |
| — | [Double bass · Contrabajo](double-bass/docs/README.md) | 100 | Same instrument type (64) |
| — | [Euphonium · Bombardino](euphonium/docs/README.md) | 37 | Model only |
| — | [Glockenspiel · Glockenspiel](glockenspiel/docs/README.md) | 32 | Same instrument type (15) |
| — | [Marimba · Marimba](marimba/docs/README.md) | 61 | Same instrument type (24) |
| — | [Pan flute · Flauta de Pan](pan-flute/docs/README.md) | 22 | Model only |
| — | [Ukulele · Ukelele](ukulele/docs/README.md) | 76 | Same instrument type (10) |
| — | [Vibraphone · Vibráfono](vibraphone/docs/README.md) | 37 | Same instrument type (41) |
| — | [Viola · Viola](viola/docs/README.md) | 128 | Same instrument type (42) |
<!-- physical:end -->

## Browse the collection

These are the original 32 hand-authored studies. Try the three vowels at
154 Hz to compare their harmonics at a steady pitch.

### Instruments

| Study | Starting frequency | Compare |
| --- | ---: | --- |
| [Finger pluck](finger-pluck/docs/README.md) | From the twin | Bridge pluck at the same fret |
| [Bridge pluck](bridge-pluck/docs/README.md) | From the twin | Finger pluck at the same fret |
| [Struck tine](reed-tine/docs/README.md) | Try 220 Hz | Bronze bowl |
| [Bronze bowl](bronze-bowl/docs/README.md) | 232 Hz | Struck tine |
| [Woodblock](wooden-block/docs/README.md) | 758 Hz | Frame drum |
| [Frame drum](frame-drum/docs/README.md) | 144 Hz | Woodblock |
| [Bamboo flute](bamboo-flute/docs/README.md) | 526 Hz | Bowed string |
| [Bowed string](bowed-string/docs/README.md) | 196 Hz | Bamboo flute |

### Nature

| Study | Starting frequency | Compare |
| --- | ---: | --- |
| [Rain on glass](rain-on-glass/docs/README.md) | 1150 Hz | Cave drip |
| [Cave drip](cave-drip/docs/README.md) | 702 Hz | Rain on glass |
| [Brook bubble](brook-bubble/docs/README.md) | 480 Hz | Cave drip |
| [Wind in pines](pine-wind/docs/README.md) | 348 Hz | Breaking wave |
| [Breaking wave](shore-break/docs/README.md) | 108 Hz | Wind in pines |
| [Distant thunder](distant-thunder/docs/README.md) | 64 Hz | Cracking ice |
| [Cracking ice](ice-crack/docs/README.md) | 1560 Hz | Distant thunder |
| [Ember pop](fire-pop/docs/README.md) | 820 Hz | Cracking ice |

### Voices

| Study | Starting frequency | Compare |
| --- | ---: | --- |
| [Open vowel · ah](open-vowel/docs/README.md) | 154 Hz | Rounded vowel · oo |
| [Rounded vowel · oo](rounded-vowel/docs/README.md) | 154 Hz | Open vowel · ah |
| [Bright vowel · ee](bright-vowel/docs/README.md) | 154 Hz | Rounded vowel · oo |
| [Closed-mouth hum](nasal-hum/docs/README.md) | 182 Hz | Lip trill |
| [Soft whisper](soft-whisper/docs/README.md) | 310 Hz | Falling sigh |
| [Falling sigh](breath-sigh/docs/README.md) | 226 Hz | Soft whisper |
| [Lip trill](lip-trill/docs/README.md) | 136 Hz | Closed-mouth hum |
| [Falsetto glide](falsetto-glide/docs/README.md) | 378 Hz | Falling sigh |

### Animals

| Study | Starting frequency | Compare |
| --- | ---: | --- |
| [Warbler call](warbler-call/docs/README.md) | 2430 Hz | Owl hoot |
| [Owl hoot](owl-hoot/docs/README.md) | 386 Hz | Warbler call |
| [Cricket trill](cricket-trill/docs/README.md) | 4160 Hz | Bee buzz |
| [Bee buzz](bee-buzz/docs/README.md) | 212 Hz | Cricket trill |
| [Tree frog call](tree-frog/docs/README.md) | 938 Hz | Warbler call |
| [Wolf howl](wolf-howl/docs/README.md) | 321 Hz | Whale call |
| [Cat purr](cat-purr/docs/README.md) | 78 Hz | Bee buzz |
| [Whale call](whale-call/docs/README.md) | 134 Hz | Wolf howl |

## Inspect a study without a twin

The `excite` node takes a frequency directly. All 1,127 recording-based studies
and 29 hand-authored studies have the role `probe`. Each physical graph also
exposes a compact probe of one gesture. The performance graph is needed for
the full instrument. These probes stay out of the three-voice guitar bank.
With the sound-enabled specification installed,
run this from the repository root.

```python
from pathlib import Path
from hyperobjects_sound import catalog, response

bowl, = catalog(Path("bronze-bowl"))
hz = bowl["graph"]["meta"]["study"]["hz"]
print([mode["hz"] for mode in response(bowl, hz)["modes"][:2]])
```

The first two modes start at 232 and 234.552 Hz. Their difference produces
about 2.55 beats per second. The lab's short preview uses the graph's attack,
mode gains and decay times. The optional motion of the preview comes from
`meta.study`. The fixed-frequency response above gives the initial spectrum.
The decay time reported in the study can exceed the length of the preview.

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
"$python" .github/check_studies.py
"$python" -m hyperobjects_sound.cli build . --twin "$pack" --out "$out/guitar.json"
"$python" -m hyperobjects_sound.cli verify . --twin "$pack" --bank "$out/guitar.json"
"$python" -m hyperobjects_sound.cli render . --twin "$pack" --complex finger-pluck \
  --playable string_3 --fret fret_5 --out "$out/C4.wav"
echo "$out"
```

The two string graphs each yield 120 voices for this unmeasured six-string
neck. Their pluck distances of 112 and 36 mm from the saddle sample different
points on the standing wave. Compare C4 on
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
3. Wire `drive` into `excite` for a free probe, `pluck` for a string or
   `strike` for a pitched key, bar or tine. Feed that excitation and a `partials`
   branch into `resonate`, then connect `envelope`. A `decay` node may scale
   the branch's times before resonance. The graph accepts literal data only.
4. Give every mode a frequency ratio, relative gain and time in seconds to
   fall 60 dB. Begin at ratio 1, increase strictly, and use integer ratios for
   strings. Document a listening comparison under `docs/`.
5. For a probe, put the preview settings in `meta.study`. See the
   [bronze bowl graph](bronze-bowl/sound.graph.json). Keep the MIT licence
   and the complete notice from [LICENSE](LICENSE) in the graph's `meta`.
6. Check the collection and compile against every intended twin. Keep banks,
   recordings and derived files outside the source cartridges and twin packs.

| Preview field | Meaning |
| --- | --- |
| `family` | `instruments`, `nature`, `voices` or `animals` |
| `tags` | English search terms |
| `hz` | Starting frequency, 40–6,000 Hz |
| `duration_s` | Preview length, 0.2–4 seconds |
| `end_ratio` | Final frequency divided by starting frequency for a linear sweep, 0.4–2.5 |
| `noise` | Mix from sine modes (0) to filtered noise (1) |
| `pulse_hz`, `depth` | Amplitude modulation rate (0–50 Hz) and depth (0–1) |

Boundary — [public ecosystem contracts](https://github.com/madfam-org/solarpunk-foundry).
[Vibes](https://vibes.madfam.io/) handles vibration studies and previews.
[Nuit One](https://nuit.one/) handles musical playback and practice.
