# Replaying isolated gestures on the reserved set

[All pairs](pairs.csv) · [Coverage and distributions](summary.json) · [Program fingerprints](snapshot.json) · [Method](../METHODS.md) · [Recording ledger](../references/README.md)

The [first run](https://github.com/madfam-org/sound-hyperobjects/tree/a1231129f0fd4460326e57551295d2ba4cad3a0b/docs/instruments/evaluation)
tested pitches and hits omitted from calibration. The
[air control release](https://github.com/madfam-org/sound-hyperobjects/tree/7da66de750e0444b64b50a3b1108647abb55ac7f/docs/instruments/evaluation)
reproduced those results exactly at the default setting. The original
pairs, summaries and player versions are available at both links.

The table below uses the current player. One setting changes between
members of each pair, the strength of the fitted response. Geometry,
control, graph, seed and stereo renderer stay fixed. The player synthesises the signal from the graph alone. The [air study](../bench/observations/README.md) and
[development comparisons](../bench/transfer/README.md) stay separate.

## Changes since the first test

The [paired-effort fit](../bench/transfer/effort/README.md) changes
bassoon, electric guitar, harmonica and saxophone. We kept the two
observed main effort levels and separated direct pickup from clean amp.
Against the [previous release](https://github.com/madfam-org/sound-hyperobjects/tree/9caa4603f9c54b9b26a21ffc6d746a04cd26e9cd/docs/instruments/evaluation)
the 80 fitted comparisons for these four instruments had lower spectral
error in 55 cases, higher in nine and equal in 16. Median spectral error
fell from 8.70 to 7.99 dB, median level error fell from 4.83 to 4.60 dB
and median overlap rose from 0.852 to 0.865. All uncalibrated scores
stayed the same. Electric guitar signal labels now distinguish the two
paths. The [per-effort results](../bench/transfer/effort/replay.json)
include four regressions on firmer clean guitar notes, three on bassoon
and two on saxophone.

Two earlier changes still apply. A [noise study](../bench/transfer/residual/README.md)
compared nine fitted responses after the attack. A separate
[mallet study](../bench/mallets/README.md) compared the decay of four
bar instruments. For different recordings and independent strikes see
the [additional test](../bench/strikes/README.md). Results from those
studies overlap with some of these rows. Do not add the sample counts.

This release treats the entire reserved replay as a **regression check**.
The recordings remained outside the calibration fit. Earlier scores were
public during development. The effort selection was fixed before this
replay. A fresh test requires other takes or a measured physical specimen.

Conservamos dos intensidades en cuatro instrumentos. En la guitarra
eléctrica separamos la señal directa y la señal procesada en limpio.
El error espectral bajó en 55 de 80 comparaciones, aumentó en nueve y
quedó igual en 16. Los nueve retrocesos se detallan por instrumento e
intensidad. Ya conocíamos los resultados anteriores de las grabaciones
reservadas. Esta repetición permite detectar cambios en el modelo.

## Effect of calibration

Across **35 of the 50 selected instruments**, 478 matched comparisons
covered 471 distinct observations. The other 15 instruments have no
reserved comparison in this release. A held-out pitch or hit tests
interpolation within these libraries. The player has no measurement of
a particular physical specimen, and a different library, room, player or
microphone can give a different result.

| Population | Matched pairs | Spectral error, dB ↓ | Level envelope error, dB ↓ | Spectral overlap ↑ |
|---|---:|---:|---:|---:|
| Top 50, all evaluated cases | 478 | 13.45 → 9.16 | 8.15 → 4.60 | 0.708 → 0.844 |
| Full collection, including 12 additional designs | 547 | 13.36 → 9.10 | 8.24 → 4.63 | 0.712 → 0.847 |
| Same instrument type, full collection | 441 | 12.89 → 8.95 | 8.00 → 4.32 | 0.737 → 0.868 |

Each cell compares medians before and after calibration. The underlying
rows each count once. A model with more recordings contributes more rows.
For the top 50, 453 of 478 comparisons improved on spectral error, 405 on
the envelope and 405 on overlap. The overlap is a cosine similarity of
level-normalised band vectors. It has no interpretation as a percentage
of realism. The published results cover the full offline renderer at
48 kHz. Real-time clients may use fewer partials.

## Coverage and limitations

Of 685 reserved observations, 540 had at least one playable counterpart,
51 requested pitches outside every matching model and 94 had no matching
instrument. The latter labels and counts are in [summary.json](summary.json).
The 547 pairs include seven repeated uses across models, e.g. a cymbal
played alone and as a kit component. The rows include 441 same-type,
90 kit-component and 16 related-instrument comparisons. The banjo uses
a ganjo reference. We keep this distinction in the table.

**Pitch.** The spectral estimator runs without a pitch label. Its median
absolute error on 340 pitched top-50 gestures is 1.04 cents. None exceed
50 cents on this replay. Over the full set the median is 0.99 cents and
four of 409 estimates exceed 50 cents, on cello and double bass.
The six earlier disagreements on xylophone G5 disappear. Even in the
first version the strongest line was near G5. Other lines had led
the estimator towards a subharmonic. The second, guided check finds
the strongest peak within a semitone of the expected frequency. All
409 peaks fell within 50 cents. Neither test can establish the perceived
pitch. Events without a requested note stay outside these statistics.

**Timbre.** Xylophone still has higher median band error after calibration
than with mechanics alone, despite better overlap and envelope agreement.
The marimba improves on that metric. Tabla has the lowest median
calibrated overlap (0.46). Small groups and repeated takes of one pitch
have especially limited scope.

## By model

A plus in the first column denotes an additional design. A dash means no
applicable observation. An untested model can still have a calibrated
response. Follow its name for the source relationship and geometry.

| Rank | Model | Reference | Pairs | Out of range | Bands, dB ↓ | Envelope, dB ↓ | Overlap ↑ | Blind > 50 cents |
|---:|---|---|---:|---:|---:|---:|---:|---:|
| 1 | [Classical guitar](../../../classical-guitar/docs/README.md) | direct | 8 | 2 | 9.46 → 7.83 | 4.48 → 3.30 | 0.88 → 0.93 | 0/8 |
| 2 | [Piano](../../../piano/docs/README.md) | direct | 39 | 0 | 14.86 → 9.67 | 5.16 → 3.35 | 0.73 → 0.91 | 0/39 |
| 3 | [Violin](../../../violin/docs/README.md) | direct | 15 | 0 | 12.27 → 8.64 | 11.96 → 7.02 | 0.78 → 0.88 | 0/15 |
| 4 | [Transverse flute](../../../flute/docs/README.md) | direct | 13 | 0 | 11.28 → 8.91 | 10.70 → 3.66 | 0.91 → 0.91 | 0/13 |
| 5 | [Tenor saxophone](../../../saxophone/docs/README.md) | direct | 8 | 2 | 8.56 → 7.42 | 7.48 → 3.73 | 0.87 → 0.87 | 0/8 |
| 6 | [Pipe organ](../../../pipe-organ/docs/README.md) | direct | 7 | 1 | 21.52 → 10.99 | 10.13 → 2.35 | 0.84 → 0.92 | 0/7 |
| 7 | [Accordion](../../../accordion/docs/README.md) | direct | 2 | 1 | 15.34 → 12.61 | 8.59 → 2.96 | 0.51 → 0.61 | 0/2 |
| 8 | [Drum kit](../../../drum-kit/docs/README.md) | components | 90 | 0 | 15.24 → 8.95 | 10.90 → 5.53 | 0.51 → 0.77 | — |
| 9 | [Clarinet](../../../clarinet/docs/README.md) | direct | 8 | 0 | 11.77 → 11.66 | 13.20 → 5.81 | 0.92 → 0.89 | 0/8 |
| 10 | [Trumpet](../../../trumpet/docs/README.md) | direct | 21 | 0 | 11.76 → 9.81 | 6.63 → 3.88 | 0.62 → 0.84 | 0/21 |
| 11 | [Pedal harp](../../../harp/docs/README.md) | direct | 20 | 0 | 12.74 → 10.12 | 5.33 → 4.79 | 0.87 → 0.91 | 0/20 |
| 12 | [Theremin](../../../theremin/docs/README.md) | — | 0 | 0 | — | — | — | — |
| 13 | [Electric guitar](../../../electric-guitar/docs/README.md) | direct | 48 | 0 | 11.01 → 7.83 | 7.23 → 4.64 | 0.86 → 0.87 | 0/48 |
| 14 | [Harpsichord](../../../harpsichord/docs/README.md) | direct | 12 | 0 | 11.54 → 9.00 | 3.71 → 3.12 | 0.79 → 0.85 | 0/12 |
| 15 | [Oboe](../../../oboe/docs/README.md) | direct | 12 | 0 | 14.62 → 13.51 | 8.84 → 4.79 | 0.60 → 0.81 | 0/12 |
| 16 | [Bassoon](../../../bassoon/docs/README.md) | direct | 16 | 0 | 13.78 → 7.79 | 12.18 → 3.85 | 0.57 → 0.87 | 0/16 |
| 17 | [Bagpipe](../../../bagpipe/docs/README.md) | direct | 4 | 1 | 21.86 → 11.81 | 3.09 → 2.62 | 0.32 → 0.86 | 0/4 |
| 18 | [Mandolin](../../../mandolin/docs/README.md) | — | 0 | 0 | — | — | — | — |
| 19 | [French horn](../../../horn/docs/README.md) | direct | 5 | 0 | 17.79 → 7.92 | 9.04 → 5.08 | 0.60 → 0.91 | 0/5 |
| 20 | [Trombone](../../../trombone/docs/README.md) | direct | 28 | 3 | 12.65 → 6.64 | 9.72 → 3.81 | 0.72 → 0.90 | 0/28 |
| 21 | [Tabla](../../../tabla/docs/README.md) | direct | 6 | 0 | 20.77 → 14.65 | 7.80 → 9.60 | 0.33 → 0.46 | — |
| 22 | [Synthesizer](../../../synthesizer/docs/README.md) | — | 0 | 0 | — | — | — | — |
| 23 | [Six-course lute](../../../lute/docs/README.md) | — | 0 | 0 | — | — | — | — |
| 24 | [Oud](../../../oud/docs/README.md) | — | 0 | 0 | — | — | — | — |
| 25 | [Tuba](../../../tuba/docs/README.md) | direct | 9 | 0 | 16.80 → 9.18 | 9.09 → 6.20 | 0.75 → 0.89 | 0/9 |
| 26 | [Harmonica](../../../harmonica/docs/README.md) | direct | 8 | 2 | 11.70 → 9.74 | 16.03 → 6.06 | 0.75 → 0.81 | 0/8 |
| 27 | [Sitar](../../../sitar/docs/README.md) | direct | 4 | 1 | 12.85 → 6.89 | 2.41 → 1.62 | 0.65 → 0.91 | 0/4 |
| 28 | [Xylophone](../../../xylophone/docs/README.md) | direct | 6 | 6 | 9.08 → 9.34 | 13.91 → 4.40 | 0.92 → 0.93 | 0/6 |
| 29 | [Recorder](../../../recorder/docs/README.md) | direct | 7 | 3 | 14.51 → 8.95 | 2.95 → 2.16 | 0.92 → 0.97 | 0/7 |
| 30 | [Seven-string lyre](../../../lyre/docs/README.md) | direct | 0 | 28 | — | — | — | — |
| 31 | [Jaw harp](../../../jaw-harp/docs/README.md) | direct | 10 | 0 | 27.07 → 17.88 | 16.07 → 17.72 | 0.09 → 0.62 | — |
| 32 | [Five-string banjo](../../../banjo/docs/README.md) | related | 16 | 0 | 18.95 → 13.96 | 7.90 → 6.39 | 0.60 → 0.67 | 0/16 |
| 33 | [Dombra](../../../dombra/docs/README.md) | — | 0 | 0 | — | — | — | — |
| 34 | [Hurdy-gurdy](../../../hurdy-gurdy/docs/README.md) | — | 0 | 0 | — | — | — | — |
| 35 | [Handbell](../../../bell/docs/README.md) | direct | 1 | 0 | 14.39 → 11.40 | 7.84 → 11.26 | 0.71 → 0.66 | — |
| 36 | [Ocarina](../../../ocarina/docs/README.md) | direct | 2 | 1 | 16.22 → 9.70 | 7.56 → 2.28 | 0.96 → 0.97 | 0/2 |
| 37 | [Prima balalaika](../../../balalaika/docs/README.md) | — | 0 | 0 | — | — | — | — |
| 38 | [Sarasvati veena](../../../veena/docs/README.md) | — | 0 | 0 | — | — | — | — |
| 39 | [Tambourine](../../../tambourine/docs/README.md) | direct | 4 | 0 | 29.78 → 12.62 | 9.37 → 7.73 | 0.25 → 0.75 | — |
| 40 | [Concert zither](../../../zither/docs/README.md) | direct | 18 | 0 | 12.13 → 6.87 | 8.96 → 4.35 | 0.65 → 0.85 | 0/18 |
| 41 | [Qanun](../../../qanun/docs/README.md) | direct | 4 | 0 | 14.46 → 8.71 | 4.36 → 5.71 | 0.49 → 0.75 | 0/4 |
| 42 | [Reed organ](../../../reed-organ/docs/README.md) | — | 0 | 0 | — | — | — | — |
| 43 | [Didgeridoo](../../../didgeridoo/docs/README.md) | direct | 1 | 0 | 17.16 → 7.83 | 8.93 → 4.52 | 0.48 → 0.77 | — |
| 44 | [Gong](../../../gong/docs/README.md) | direct | 2 | 0 | 25.85 → 12.32 | 11.96 → 2.69 | 0.41 → 0.71 | — |
| 45 | [Short-neck bağlama](../../../baglama/docs/README.md) | — | 0 | 0 | — | — | — | — |
| 46 | [Timpani](../../../timpani/docs/README.md) | direct | 14 | 0 | 19.32 → 9.72 | 5.46 → 3.97 | 0.61 → 0.76 | — |
| 47 | [Hand cymbal](../../../cymbal/docs/README.md) | direct | 10 | 0 | 13.72 → 8.39 | 14.18 → 4.67 | 0.73 → 0.85 | — |
| 48 | [Morin khuur](../../../morin-khuur/docs/README.md) | — | 0 | 0 | — | — | — | — |
| 49 | [Concert cimbalom](../../../cimbalom/docs/README.md) | — | 0 | 0 | — | — | — | — |
| 50 | [Shamisen](../../../shamisen/docs/README.md) | — | 0 | 0 | — | — | — | — |
| + | [Electric bass](../../../bass-guitar/docs/README.md) | direct | 6 | 0 | 9.82 → 6.81 | 2.99 → 3.33 | 0.90 → 0.93 | 0/6 |
| + | [Celesta](../../../celesta/docs/README.md) | — | 0 | 0 | — | — | — | — |
| + | [Cello](../../../cello/docs/README.md) | direct | 12 | 0 | 15.06 → 10.63 | 10.47 → 4.92 | 0.66 → 0.79 | 1/12 |
| + | [Charango](../../../charango/docs/README.md) | — | 0 | 0 | — | — | — | — |
| + | [Double bass](../../../double-bass/docs/README.md) | direct | 18 | 0 | 13.68 → 7.56 | 7.02 → 5.51 | 0.74 → 0.86 | 3/18 |
| + | [Euphonium](../../../euphonium/docs/README.md) | — | 0 | 0 | — | — | — | — |
| + | [Glockenspiel](../../../glockenspiel/docs/README.md) | direct | 3 | 0 | 12.18 → 9.56 | 5.64 → 4.65 | 0.66 → 0.86 | 0/3 |
| + | [Marimba](../../../marimba/docs/README.md) | direct | 6 | 0 | 11.16 → 10.51 | 12.30 → 6.29 | 0.95 → 0.95 | 0/6 |
| + | [Pan flute](../../../pan-flute/docs/README.md) | — | 0 | 0 | — | — | — | — |
| + | [Ukulele](../../../ukulele/docs/README.md) | direct | 3 | 0 | 9.48 → 6.98 | 2.98 → 2.21 | 0.88 → 0.93 | 0/3 |
| + | [Vibraphone](../../../vibraphone/docs/README.md) | direct | 9 | 0 | 10.33 → 8.50 | 10.48 → 3.27 | 0.96 → 0.97 | 0/9 |
| + | [Viola](../../../viola/docs/README.md) | direct | 12 | 0 | 12.84 → 9.47 | 12.04 → 8.18 | 0.74 → 0.84 | 0/12 |

## Protocol

[compare.py](../design/compare.py) assigns an available port from the label,
using the smallest stop where several ports play the same pitch. It fixes
event identities, touch and technique before rendering each pair. Read
each non-empty port in [pairs.csv](pairs.csv) twice, with `fit` equal to
0 for mechanics and 1 for calibration. Rows with an unavailable port have
blank measurements. Join `id` to the [ledger](../references/sources.jsonl.gz)
for the original recording, licence and source revision.

Each render lasts 1.12 seconds. After independent onset detection the
comparison uses reference windows through 740 ms. Envelope error is the
root mean square difference in dB of peak-normalised level tracks.
Spectral error is the root mean square difference over the normalised
46-band magnitudes at active reference times. Both dB metrics have
a −60 dB floor. Positive improvement in the JSON means lower error
or higher overlap. The comparison also records the timing of the
loudest window, the spectral centroid ratio in octaves, blind confidence
and the guided peak level relative to the strongest detected peak.

From `docs/instruments`, with the [solver environment](../README.md)
and the verified [feature cache](../references/README.md), use

```sh
python -m design.evaluate --check evaluation
python -m design.evaluate --cache /path/to/features --out /tmp/new-comparison
```

The first command verifies graph fingerprints, player and measurement
sources, the disjoint fit and test sets, pair coverage, saved values and
aggregates without fetching audio. Only the source commit identifier is
removed from each compiled program fingerprint to allow an unchanged
assembly to move into the public history. Model, assembly and twin digests
remain. The second command creates a new report from source features.
Runtime versions are in [snapshot.json](snapshot.json). Small numerical
differences across maths libraries can affect a peak near a decision
boundary.
