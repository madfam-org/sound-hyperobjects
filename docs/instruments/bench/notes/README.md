# Three more instruments · Tres instrumentos más

[Source ledger](sources.jsonl) · [Measurements](measurements.csv) · [Digests and medians](snapshot.json) · [Method](../notes.py)

How close does the published player come to recordings of a bağlama, a
mandolin and an analogue synthesizer? We compared 38 distinct positions
with the same effort setting of 68%. The graph supplies every sound in the
model. We use the recordings only on the reference side of the comparison.
All 42 sources are dedicated to the public domain under [CC0](../../../licences/CC0-1.0.txt).
This repository contains their credits and derived measurements.

Comparamos 38 posiciones de tres diseños con grabaciones de otros instrumentos.
Las 49 observaciones proceden de 42 archivos. Nueve notas quedaron fuera del
registro o de los trastes del modelo y dos tomas tenían saturación. El esfuerzo
del 68 % es un ajuste del modelo. Desconocemos la fuerza de la ejecución real.
Los resultados son exploratorios y se mantienen separados del ajuste y de la
[evaluación con muestras reservadas](../../evaluation/).

## What the recordings show

| Model | Files | Compared / assigned | Window | Band error | Level error | Overlap | Rise to 90%, recording / model |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Bağlama | 30 | 26 / 30 | 740 ms | 12.97 dB | 4.96 dB | 0.720 | 22.5 / 7.5 ms |
| Mandolin | 1 | 8 / 8 | 210 ms | 15.93 dB | 12.97 dB | 0.607 | 37.5 / 5 ms |
| Synthesizer, both oscillators | 11 | 4 / 11 | 740 ms | 9.08 dB | 4.41 dB | 0.921 | 7.5 / 480 ms |

Each figure is the median of the compared positions. Smaller errors and
overlap closer to one indicate closer spectra. The [common analysis](../../design/compare.py)
aligns attacks and compares the mono mid signal at 48 kHz. Rise time is a
separate measure. It locates the first 5 ms RMS bin to reach 90% of the
peak within the rise window. Oscillator beating can move that peak well into
a sustained note. Treat the mandolin as an attack comparison only.

### Bağlama

[fcerim's single notes](https://freesound.org/people/fcerim/packs/40093/)
are the high-quality MP3 previews. We assigned the pitches from the descriptions
before comparing the signals. We read “Base A” as A2, with D3 and G3 on the
other courses, and apply the octave indicated by Low or High. For the numbered
accidentals we use the model's intermediate fret between neighbouring
semitones. This [fret naming convention](https://dizek.app/en/baglama-frets-chart/)
does not establish the exact tuning of the recorded instrument.

The lookup uses each course's open pitch and `interval_cents`. If several
positions match, take the lowest fret, then the lowest port number.
Four labels have no match. We keep the five compared notes marked for pitch
review in the table and medians. See `review` for the individual checks.

### Mandolin

[Taku19810729's scale](https://freesound.org/people/Taku19810729/sounds/255837/)
is one MP3 preview with eight usable attacks. For the ascending C4–C5
exercise the ledger gives eight disjoint 400 ms intervals in source frames,
starting 35 ms before the marked attacks. Each comparison needs at least
282 ms of signal after onset preparation. Limiting the score to 210 ms
avoids measuring a following attack or padding a short tail. All eight
observations share the same instrument and recording conditions.

### Synthesizer

We matched the [Modular Samples Saw Basic entries](https://freesound.org/people/modularsamples/packs/17449/)
to the named 24-bit, 44.1 kHz AIFFs in [release 1.0](https://github.com/publicsamples/Moog-Minitaur/releases/tag/1.0)
by Richard Taylor ([public-domain dedication](https://github.com/publicsamples/Moog-Minitaur/blob/5f3d3371ce477560402dc34a0644638586fed2e1/PD%20License.txt)).
The AIFF root key determines the position. Five notes are below the model's
range. Keys 64 and 69 fail the clipping check. The four remaining notes
use the same source and model settings for all three oscillator balances.

| Balance | Band error | Level error | Overlap | Model rise to 90% |
| --- | ---: | ---: | ---: | ---: |
| Saw only | 10.03 dB | 3.13 dB | 0.983 | 10 ms |
| Both, default | 9.08 dB | 4.41 dB | 0.921 | 480 ms |
| Pulse only | 10.16 dB | 2.99 dB | 0.972 | 7.5 ms |

The reference is a saw patch. Isolating the saw improves overlap and the
rise measurement while increasing band error. The original balance remains
the default. These are three views of the same four notes.

**Lectura de los resultados.** En los dos instrumentos de cuerda, las
referencias son MP3. En la mandolina solo se compara el ataque. Las ocho
notas provienen de una sola escala. En el sintetizador, aislar el diente
de sierra acerca el tiempo de subida a la grabación pero aumenta el error
por bandas. Conservamos las tres mezclas y las cinco alertas de afinación
del bağlama. Sigue pendiente la medición física de cada diseño.

## Reproduce

Use the [bench environment](../README.md) from `docs/instruments`.
`python -m bench.notes` checks assignments, source and method locks,
program digests, exclusions, unique PCM windows, scores and summary offline.
For an independent replay add curl and `soundfile==0.13.1` with libsndfile
1.2.2. Keep the cache and results outside the checkout.

```sh
work=$(mktemp -d)
python -m bench.notes --fetch --cache "$work/audio" --out "$work/replay"
cmp bench/notes/measurements.csv "$work/replay/measurements.csv"
cmp bench/notes/snapshot.json "$work/replay/snapshot.json"
```

Omit `--fetch` to reuse a verified cache. Each preview or individual archive
member must match its byte count and SHA-256 digest. The AIFF reader also
checks the archive entry name and CRC. Join on `id` and use `segment` to
distinguish the mandolin attacks. The PCM digest includes rate, channel count
and the selected little-endian float32 frames. Decoder changes can alter it.
A missing or changed file stops the replay.
