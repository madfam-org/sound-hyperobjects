# How well does a response carry over to an omitted pitch or hit?

[Every omission](folds.csv) · [Summary and fingerprints](snapshot.json) · [Two efforts and two guitar paths](effort/README.md) · [Earlier study of noise](residual/README.md) · [Source credits](../../references/README.md) · [Reserved replay](../../evaluation/README.md)

We took turns removing one whole pitch or identified group of takes
from the calibration of each of 44 models. We rebuilt the fit from the
remaining recordings, then asked the graph to play the omitted gesture.
We kept the position, effort, source, seed and clock fixed. The new
electric guitar can use the signal path identified by the source credit. The graph
never receives a recording. These are **development tests**. The results
informed the current player.

Each arrow compares the median with calibration off to the median
with the reduced fit. Each scored pair counts once. Lower error and
higher overlap mean closer agreement with these recordings. The last
column counts individual pairs with strictly lower spectral error.
The first two populations overlap. Pitched and event rows partition
the full collection.

| Population | Scored / listed | Groups scored | Positions | Spectral error, dB ↓ | Level error, dB ↓ | Overlap ↑ | Lower spectral error |
|---|---:|---:|---:|---:|---:|---:|---:|
| Top 50 | 1,935 / 2,134 | 947 | 425 | 13.65 → 9.11 | 8.85 → 4.65 | 0.697 → 0.842 | 1,820 |
| All models | 2,193 / 2,392 | 1,021 | 499 | 13.55 → 9.12 | 8.94 → 4.70 | 0.706 → 0.844 | 2,054 |
| Pitched | 1,645 / 1,844 | 478 | 478 | 12.89 → 8.91 | 8.59 → 4.26 | 0.756 → 0.867 | 1,527 |
| Events | 548 / 548 | 543 | 21 | 16.45 → 9.76 | 9.93 → 5.79 | 0.510 → 0.765 | 527 |

The 2,193 scored comparisons represent 2,166 distinct recordings.
A drum can contribute to its own model and a kit. Each reduced fit
retained at least one observation of the requested technique. We kept
199 cases without an exact position in the table with blank scores.

The top 50 include 36 designs with a grouped comparison. Coverage varies
within a model. For example, all 14 playable lyre comparisons come from
one pitch, E4.

## By model

| Instrument | Recordings scored / listed | Groups scored | Positions | Spectral error, dB ↓ | Level error, dB ↓ | Overlap ↑ | Lower spectral error |
|---|---:|---:|---:|---:|---:|---:|---:|
| [Classical guitar](../../../../classical-guitar/docs/README.md) | 30 / 38 | 30 | 30 | 9.96 → 8.30 | 7.88 → 5.57 | 0.884 → 0.932 | 24 |
| [Piano](../../../../piano/docs/README.md) | 158 / 158 | 47 | 47 | 15.79 → 10.27 | 5.45 → 3.42 | 0.735 → 0.902 | 157 |
| [Violin](../../../../violin/docs/README.md) | 93 / 93 | 16 | 16 | 11.65 → 8.92 | 12.72 → 6.86 | 0.717 → 0.843 | 84 |
| [Transverse flute](../../../../flute/docs/README.md) | 47 / 47 | 8 | 8 | 11.58 → 8.95 | 11.18 → 4.62 | 0.896 → 0.882 | 46 |
| [Tenor saxophone](../../../../saxophone/docs/README.md) | 26 / 36 | 13 | 13 | 9.53 → 7.09 | 6.79 → 2.60 | 0.666 → 0.883 | 20 |
| [Pipe organ](../../../../pipe-organ/docs/README.md) | 25 / 30 | 22 | 22 | 20.43 → 12.01 | 10.33 → 2.70 | 0.783 → 0.846 | 22 |
| [Accordion](../../../../accordion/docs/README.md) | 11 / 14 | 11 | 11 | 16.19 → 12.15 | 12.07 → 2.87 | 0.437 → 0.553 | 11 |
| [Drum kit](../../../../drum-kit/docs/README.md) | 366 / 366 | 363 | 9 | 15.69 → 9.14 | 10.44 → 6.09 | 0.501 → 0.771 | 347 |
| [Clarinet](../../../../clarinet/docs/README.md) | 36 / 36 | 9 | 9 | 12.93 → 11.86 | 15.69 → 7.45 | 0.740 → 0.756 | 28 |
| [Trumpet](../../../../trumpet/docs/README.md) | 61 / 67 | 10 | 10 | 11.50 → 9.92 | 6.67 → 3.72 | 0.676 → 0.815 | 54 |
| [Pedal harp](../../../../harp/docs/README.md) | 83 / 83 | 36 | 36 | 11.99 → 9.18 | 5.04 → 3.34 | 0.849 → 0.896 | 68 |
| [Electric guitar](../../../../electric-guitar/docs/README.md) | 180 / 196 | 14 | 14 | 10.75 → 7.97 | 5.75 → 3.57 | 0.821 → 0.888 | 176 |
| [Harpsichord](../../../../harpsichord/docs/README.md) | 45 / 46 | 23 | 23 | 12.01 → 9.46 | 4.47 → 3.18 | 0.736 → 0.807 | 41 |
| [Oboe](../../../../oboe/docs/README.md) | 38 / 38 | 7 | 7 | 16.90 → 16.01 | 10.61 → 4.74 | 0.579 → 0.776 | 36 |
| [Bassoon](../../../../bassoon/docs/README.md) | 44 / 44 | 16 | 16 | 14.92 → 7.60 | 11.58 → 5.65 | 0.549 → 0.879 | 44 |
| [Bagpipe](../../../../bagpipe/docs/README.md) | 5 / 17 | 3 | 3 | 21.53 → 11.75 | 4.80 → 2.89 | 0.343 → 0.843 | 5 |
| [French horn](../../../../horn/docs/README.md) | 39 / 41 | 9 | 9 | 15.45 → 8.34 | 10.43 → 5.75 | 0.687 → 0.907 | 36 |
| [Trombone](../../../../trombone/docs/README.md) | 184 / 190 | 16 | 16 | 13.00 → 7.49 | 9.88 → 4.19 | 0.733 → 0.889 | 184 |
| [Tabla](../../../../tabla/docs/README.md) | 22 / 22 | 22 | 4 | 17.97 → 12.82 | 9.05 → 4.69 | 0.441 → 0.540 | 22 |
| [Tuba](../../../../tuba/docs/README.md) | 25 / 28 | 6 | 6 | 16.80 → 9.95 | 10.00 → 5.17 | 0.847 → 0.865 | 25 |
| [Harmonica](../../../../harmonica/docs/README.md) | 31 / 35 | 8 | 8 | 11.61 → 10.40 | 12.62 → 5.62 | 0.797 → 0.823 | 23 |
| [Sitar](../../../../sitar/docs/README.md) | 17 / 21 | 17 | 17 | 13.47 → 8.47 | 3.05 → 2.08 | 0.611 → 0.874 | 17 |
| [Xylophone](../../../../xylophone/docs/README.md) | 29 / 35 | 5 | 5 | 8.79 → 8.58 | 14.36 → 7.71 | 0.913 → 0.899 | 16 |
| [Recorder](../../../../recorder/docs/README.md) | 25 / 40 | 11 | 11 | 13.87 → 8.11 | 4.28 → 3.21 | 0.927 → 0.960 | 23 |
| [Seven-string lyre](../../../../lyre/docs/README.md) | 14 / 101 | 1 | 1 | 14.10 → 8.97 | 13.02 → 5.11 | 0.784 → 0.817 | 12 |
| [Jaw harp](../../../../jaw-harp/docs/README.md) | 38 / 38 | 38 | 1 | 24.88 → 16.22 | 10.51 → 15.22 | 0.279 → 0.655 | 37 |
| [Five-string banjo](../../../../banjo/docs/README.md) | 45 / 45 | 22 | 22 | 17.11 → 12.21 | 9.27 → 7.90 | 0.585 → 0.653 | 45 |
| [Handbell](../../../../bell/docs/README.md) | 2 / 2 | 2 | 1 | 19.09 → 17.35 | 6.17 → 10.37 | 0.436 → 0.449 | 2 |
| [Ocarina](../../../../ocarina/docs/README.md) | 11 / 21 | 7 | 7 | 16.88 → 9.20 | 9.21 → 3.79 | 0.954 → 0.981 | 11 |
| [Tambourine](../../../../tambourine/docs/README.md) | 17 / 17 | 15 | 2 | 28.98 → 12.70 | 10.63 → 6.64 | 0.300 → 0.808 | 17 |
| [Concert zither](../../../../zither/docs/README.md) | 72 / 72 | 24 | 24 | 12.23 → 7.24 | 6.70 → 4.29 | 0.603 → 0.851 | 72 |
| [Qanun](../../../../qanun/docs/README.md) | 13 / 14 | 13 | 13 | 14.95 → 9.56 | 5.76 → 3.95 | 0.531 → 0.790 | 13 |
| [Didgeridoo](../../../../didgeridoo/docs/README.md) | 2 / 2 | 2 | 1 | 15.21 → 7.61 | 6.82 → 2.86 | 0.623 → 0.804 | 2 |
| [Gong](../../../../gong/docs/README.md) | 6 / 6 | 6 | 1 | 25.62 → 14.03 | 10.55 → 1.83 | 0.425 → 0.701 | 6 |
| [Timpani](../../../../timpani/docs/README.md) | 57 / 57 | 57 | 1 | 19.27 → 9.25 | 5.78 → 3.53 | 0.595 → 0.788 | 57 |
| [Hand cymbal](../../../../cymbal/docs/README.md) | 38 / 38 | 38 | 1 | 13.98 → 9.42 | 11.57 → 4.84 | 0.745 → 0.838 | 37 |
| [Electric bass](../../../../bass-guitar/docs/README.md) | 19 / 19 | 10 | 10 | 10.01 → 7.25 | 3.21 → 3.44 | 0.914 → 0.932 | 19 |
| [Cello](../../../../cello/docs/README.md) | 43 / 43 | 10 | 10 | 13.62 → 8.65 | 10.45 → 5.55 | 0.727 → 0.833 | 42 |
| [Double bass](../../../../double-bass/docs/README.md) | 64 / 64 | 11 | 11 | 15.21 → 8.84 | 9.15 → 4.74 | 0.684 → 0.844 | 64 |
| [Glockenspiel](../../../../glockenspiel/docs/README.md) | 15 / 15 | 6 | 6 | 14.80 → 13.47 | 9.59 → 6.81 | 0.780 → 0.853 | 10 |
| [Marimba](../../../../marimba/docs/README.md) | 24 / 24 | 8 | 8 | 11.94 → 11.12 | 11.61 → 5.44 | 0.924 → 0.930 | 18 |
| [Ukulele](../../../../ukulele/docs/README.md) | 10 / 10 | 10 | 10 | 10.13 → 9.94 | 5.79 → 4.14 | 0.831 → 0.844 | 6 |
| [Vibraphone](../../../../vibraphone/docs/README.md) | 41 / 41 | 9 | 9 | 10.05 → 7.51 | 9.17 → 3.27 | 0.976 → 0.973 | 35 |
| [Viola](../../../../viola/docs/README.md) | 42 / 42 | 10 | 10 | 12.12 → 8.96 | 12.60 → 7.50 | 0.756 → 0.847 | 40 |

## Reading a row

- Look up `id` in the [source ledger](../../references/README.md).
  Join on `model` and `id` together. The same recording can appear in
  more than one model. See `relation` for a direct, related or component
  reference. The banjo reference is a ganjo.
- `port` is the zero-based playing position, including position zero.
  `group` keeps all takes of one sounding pitch together. For events
  without a reliable note, we use a normalised take name, grouping
  related microphone positions. A whole recording session can still
  span many groups. This does not test a different make or player.
- `fit_ids_sha256` binds the sorted list of observations left in that
  fit. `fit_count` is its size. `gesture_count` counts the remaining
  observations for this specific technique. The attack and effort labels
  on the hidden case remain available to select a gesture.
- `base` turns off the response fit, `previous` uses the earlier fit and
  `current` uses the revised fit. All three omit exactly the same group.
  The synthesis modules are identical in both releases. Scores use the [same signal measures](../../evaluation/README.md#protocol)
  on 48 kHz renders. Overlap measures cosine similarity of the band vectors.
  Events have no pitch score. The blind pitch review flagged
  25 of 1,645 pitched cases as missing or more than 50 cents from the
  label. The guided peak estimate is separate.
- We computed each observation's measurements once, then recomputed
  every statistic that combines observations after excluding its group.
  We verified every new `base` and `previous` score against the
  [earlier table](prior/folds.csv.gz) including empty cells. The release
  snapshot records both the renderer and the fitter.

The [bar study](../mallets/README.md) investigates an earlier change on
overlapping development cases. [Extra strikes](../strikes/README.md) and
[additional instruments](../observations/README.md) use separate recordings.
Keep these populations separate. A digital comparison cannot establish
the accuracy of a physical build.

## Resultados por grupo

En cada prueba retiramos todas las tomas de una nota o de un golpe
identificable, volvimos a ajustar el modelo y comparamos la síntesis con
las tomas excluidas. La flecha compara el error mediano sin calibración
con el del ajuste reducido. Un error menor y una similitud mayor indican
más coincidencia en esa medida.

En 36 de los 50 instrumentos hay 1,935
comparaciones en 425 posiciones. El error espectral bajó
en 1,820. Los casos sin
posición exacta quedan en la tabla sin puntuación. Estas pruebas guiaron
el desarrollo. Las tomas de una misma sesión pueden parecerse entre sí.
Para evaluar un ejemplar construido hace falta medirlo por separado.

## Reproduce

Run in `docs/instruments`. The offline commands check assignments, score
tables and digests without downloading recordings. Use an external working
directory for rendering. Install the [reference environment](../../references/README.md)
and Node before repeating the fits. Supply a cache of verified development
features. The last two commands compare the regenerated files.

```sh
python -m bench.transfer
python -m bench.effort
python -m bench.residual
python -m design.evaluate --check evaluation
python -m bench.effort_replay
work=$(mktemp -d)
base=9caa4603f9c54b9b26a21ffc6d746a04cd26e9cd
git archive "$base" player | tar -x -C "$work"
python -m bench.transfer --features /path/to/features \
  --previous "$work/player" --out "$work/replay"
python -m bench.effort --features /path/to/features --out "$work/effort"
for file in folds.csv snapshot.json
do
  cmp "$work/replay/$file" "bench/transfer/$file"
done
for file in trial.csv selection.json
do
  cmp "$work/effort/$file" "bench/transfer/effort/$file"
done
```

For the earlier [noise experiment](residual/README.md) use the older
comparison table from `ce2be81b60acb97ae90bb04c00e8508532a0cf8a`.
The transfer and reserved results it produced are preserved under `prior/`
from [the previous release](https://github.com/madfam-org/sound-hyperobjects/tree/9caa4603f9c54b9b26a21ffc6d746a04cd26e9cd/docs/instruments).
The verifier checks the decompressed bytes against both pinned digests.

```sh
git show ce2be81b60acb97ae90bb04c00e8508532a0cf8a:docs/instruments/evaluation/pairs.csv > "$work/former.csv"
python -m bench.residual --features /path/to/features \
  --previous-pairs "$work/former.csv" --out "$work/screen"
for file in trial.csv prior.csv selection.json
do
  cmp "$work/screen/$file" "bench/transfer/residual/$file"
done
```

[Grouping and replay](../transfer.py) · [Development screen](../effort.py) · [Reserved comparison](../effort_replay.py)

A different numerical library can affect the last digits. Investigate
differences before updating a reference.
