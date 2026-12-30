# How much does the attack change the result?

[Measurements](measurements.csv) · [Source ledger](sources.jsonl) · [Model, method and result hashes](snapshot.json) · [Record another instrument](../README.md)

A pan flute and a reed organ can take hundreds of milliseconds to reach
full tone. Try the same playing position and effort with a different air
supply. The table shows the median on each group of matched notes. Timing
is measured from each signal's own detected onset.

| Instrument | Notes | Reference time to 90% | Original → slower drive | Air rise | Relative level error, dB | Band error, dB | Spectral overlap |
|---|---:|---:|---:|---:|---:|---:|---:|
| Pan flute | 6 | 327.5 ms | 7.5 → 347.5 ms | 400 ms | 19.87 → 3.66 | 13.31 → 13.55 | 0.741 → 0.773 |
| Reed organ | 39 | 777.5 ms | 12.5 → 787.5 ms | 1,400 ms | 14.61 → 3.99 | 11.72 → 11.53 | 0.758 → 0.753 |

Relative level error fell on each of the 45 notes. The pan flute's median
band error rose slightly. The organ's median overlap fell slightly.
These examples informed the timing choices. They show what a change in
gesture can do on this material and cannot establish how it generalises
to other performers. The original attack remains available at zero.

La entrada gradual de aire redujo el error de la envolvente en estas
45 tomas. Algunos indicadores espectrales empeoraron. Elegimos los tiempos
con estas mismas tomas. Para validar el resultado hacen falta otros
intérpretes, instrumentos y registros.

## Scope and limitations

These four models had no fitted response. We compared 72 of 76 isolated
sounds at 60 distinct positions. The four outside the published ranges
remain visible. The second gesture uses the same source and counts once.
This study changes no fit, geometry, default setting or
[reserved result](../../evaluation/README.md). The sound graphs remain independent of the comparison data.

| Instrument | Sources | Matched | Positions | Review pitch | Median band error, dB | Level error, dB | Overlap |
|---|---:|---:|---:|---:|---:|---:|---:|
| Celesta | 24 | 24 | 12 | 3 | 16.42 | 4.70 | 0.933 |
| Oud | 3 | 3 | 3 | 0 | 9.43 | 15.34 | 0.749 |
| Pan flute | 10 | 6 | 6 | 0 | 13.31 | 19.87 | 0.741 |
| Reed organ | 39 | 39 | 39 | 9 | 11.72 | 14.61 | 0.758 |

The supplementary time-domain estimate differs from the label by more
than 50 cents on two celesta recordings. The independent spectral
estimate crosses that threshold on three. Both estimates are within
50 cents of a declared element on all 72 corresponding renders. The
guided peak also checks the level of a specific rank. A strong upper
rank can mask a weak or absent bass component.

Read the [definitions](../README.md#read-the-report) before comparing
columns. The groups differ in room, register, instrument, performer,
encoding and articulation. A high overlap can coexist with large errors in
quiet bands. Forty-two measurements use lossy previews. Repeated notes
from one session share the same room and setup. No physical specimen has
been tested against the published solid.

## Provenance

Each source has a [CC0 dedication](../../../licences/CC0-1.0.txt). The
ledger links individual pages and download locations, describes the
decoded material and fixes the exact bytes used. Credit follows the
recordings independently of the MIT graphs.

- **Celesta** — [stamperadam, Celeste Samples](https://freesound.org/people/stamperadam/packs/6166/).
  Use the 24 stereo 44.1 kHz, 24-bit single notes in the
  [versioned distribution](https://github.com/miskibin/synkopa/releases/tag/samples-celesta-v1).
  The ledger pins the included per-file licence notice. Omit the
  mechanism sample. Follow sounding register in the distribution,
  two octaves above the original filenames. C, E and G♯ in octaves
  4–7 each have soft and hard strikes (32% and 84% effort). Review the
  blind estimate on soft C6 and both G♯7 takes, about 61 cents sharp.
- **Oud** — hammondman's individual [G2](https://freesound.org/people/hammondman/sounds/172682/),
  [A2](https://freesound.org/people/hammondman/sounds/172683/) and
  [C3](https://freesound.org/people/hammondman/sounds/172684/).
  Use each original posting's 44.1 kHz mono MP3 preview once.
  Choose the smallest absolute stop position then the first port
  when several strings have the same note.
- **Pan flute** — [pattingthestar, WIP Raw Pan Flute Audio](https://opengameart.org/content/wip-raw-pan-flute-audio).
  Measure the ten 44.1 kHz stereo, 32-bit PCM WAVs from the archive.
  Exclude parallel encodings. G3, B3, D4 and E4 fall outside this model.
- **Reed organ** — [Donya Quick, Euterpea Studio harmonium](https://freesound.org/people/donyaquick/sounds/330410/)
  and [cabled_mess, 39 edited notes](https://freesound.org/people/cabled_mess/packs/29512/).
  Use the edited 48 kHz mono MP3 previews, C2–D5. The instrument key
  addresses the upper rank. Assign the labelled bass to the second rank
  and keep both sounding. Seven source peaks near the bass guide are
  absent or displaced and two are very weak. The other rank can dominate.

Unmarked takes use 68% effort. Assign the port from its label before
analysis. Inspect `review` alongside `flags`. Retain uncertain matches.
Source and PCM digests are unique within the new set. Source IDs and file
hashes are also checked against the [original ledger](../../references/README.md).
This cannot rule out every possible edit of the same performance.

## Reproduce

Run from `docs/instruments` in the [comparison environment](../README.md).
The default check validates source identities, program and method hashes,
assignments, file integrity and summary statistics offline.

```sh
python -m bench.study
```

To recompute locally, install `soundfile==0.13.1` with libsndfile 1.2.2.
An explicit `--fetch` asks curl to obtain missing files from the reviewed
ledger. Use a new external cache or omit `--fetch` to use existing files.
Changed bytes stop the analysis. Keep all audio outside version control.

```sh
work=$(mktemp -d)
python -m bench.study --cache "$work/sources" --out "$work/report" --fetch
```

The [snapshot](snapshot.json) records the analysis versions. Decoders and
numerical libraries can affect the last digits. Check every difference
before updating the evidence.
