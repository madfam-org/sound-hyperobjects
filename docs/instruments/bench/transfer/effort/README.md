# What changes between a light and a firm note?

[Try both paths](../../../README.md#play-one-contact) · [Trial pairs](trial.csv) · [Development results](selection.json) · [Released fits](../folds.csv) · [Reserved replay](replay.json)

At a fixed fret and plucking point, compare the electric guitar at 30% and
60% effort. Repeat the comparison with the clean amplifier response.
With calibration off both settings give identical signals at the same
effort. With calibration on they use separate estimates of how relative
level, band energy and harmonic balance evolve. The graph still generates
the sound from its strings. There is no recording in the player.

The [direct pickup](https://github.com/freepats/electric-guitar-FSBS-direct)
and [clean amplifier](https://github.com/freepats/electric-guitar-FSBS-clean)
are two versions of the same performances. Their [CC0 credits](../../../../../electric-guitar/docs/README.md#sources--fuentes)
are retained separately. A processed version does not count as a second
performer or an independent session. There are 98 fit files on each path.
Effort is a relative control derived from source labels. We have no
measurement of force in newtons or of this particular amplifier circuit.

## Development choices

We explored the change using only the fit partition. The thresholds are
engineering choices made during development. They are not a preregistered
test. In each fold we removed every take at one sounding pitch, including
alternate articulations, strengths and signal paths. We fitted the remaining
files, then rendered each omitted case with a playable position. The source
ID and the hash of the remaining IDs join the trials to [all omissions](../folds.csv).
The [implementation](../../effort.py) checks the assignments before scoring.

The earlier surface could pool two nearby efforts into a single estimate.
We looked at five main articulations with two levels separated by at least
0.20 and less than 0.31, and at least six distinct pitches present at both.
We kept the original smoothing across pitch and effort. Exploratory fits
with a narrower effort width and with no sharing between levels produced
more regressions on some firmer notes. The reproducible trial below covers
the original smoothing at both levels. At this step we still pooled the
guitar paths.

Each effort group needed at least five scored comparisons, at least as many
spectral improvements as regressions, and a nonpositive median change in
spectral error. Median level error could rise at most 0.15 dB and median
overlap could fall at most 0.005. A previously detected pitch could not go
missing or cross the 50-cent threshold. Each selected model needed at least
one improvement. The viola missed the group test. Seven of its ten firmer
comparisons got worse despite an improvement in the combined median.

Arrows compare previous and candidate medians. Counts refer to the spectral
error of each pair, with lower error counted as closer.

| Instrument | Paired pitches | Pairs | Spectral error, dB ↓ | Level error, dB ↓ | Overlap ↑ | Closer / worse / tied | Selected |
|---|---:|---:|---:|---:|---:|---:|---|
| [Tenor saxophone](../../../../../saxophone/docs/README.md) | 18 | 26 | 7.47 → 7.09 | 3.36 → 2.60 | 0.881 → 0.883 | 22 / 4 / 0 | Yes |
| [Electric guitar](../../../../../electric-guitar/docs/README.md) | 11 | 180 | 9.58 → 8.52 | 4.02 → 3.54 | 0.860 → 0.881 | 70 / 0 / 110 | Yes |
| [Bassoon](../../../../../bassoon/docs/README.md) | 12 | 33 | 7.95 → 7.55 | 4.52 → 4.06 | 0.880 → 0.883 | 12 / 3 / 18 | Yes |
| [Harmonica](../../../../../harmonica/docs/README.md) | 8 | 31 | 10.63 → 10.40 | 6.27 → 5.62 | 0.804 → 0.823 | 8 / 0 / 23 | Yes |
| [Viola](../../../../../viola/docs/README.md) | 10 | 20 | 8.31 → 8.29 | 4.80 → 4.94 | 0.860 → 0.865 | 13 / 7 / 0 | No |

## Published response

Splitting the two guitar paths reduced median spectral error further, from
8.52 to 7.97 dB. We required the same paired pitches on both paths and
repeated the checks for each path and effort. The other selected models
use the trial fit unchanged. Bassoon short notes kept their previous
response. The 11 short-note comparisons are outside this table.

| Instrument | Pairs | Spectral error, dB ↓ | Level error, dB ↓ | Overlap ↑ | Closer / worse / tied |
|---|---:|---:|---:|---:|---:|
| [Tenor saxophone](../../../../../saxophone/docs/README.md) | 26 | 7.47 → 7.09 | 3.36 → 2.60 | 0.881 → 0.883 | 22 / 4 / 0 |
| [Electric guitar](../../../../../electric-guitar/docs/README.md) | 180 | 9.58 → 7.97 | 4.02 → 3.57 | 0.860 → 0.888 | 155 / 25 / 0 |
| [Bassoon](../../../../../bassoon/docs/README.md) | 33 | 7.95 → 7.55 | 4.52 → 4.06 | 0.880 → 0.883 | 12 / 3 / 18 |
| [Harmonica](../../../../../harmonica/docs/README.md) | 31 | 10.63 → 10.40 | 6.27 → 5.62 | 0.804 → 0.823 | 8 / 0 / 23 |

The following changes are medians of paired differences. They can differ
from differences of medians above. A lower error and higher overlap are
preferable. On the clean amp at 60%, 25 of 55 comparisons got worse. The
harmonica had eight individual improvements at the lighter effort. Its
median change across takes within each pitch did not improve.

| Instrument | Path | Effort | Pairs | Closer / worse / tied | Δ bands, dB | Δ level, dB | Δ overlap | New pitch misses |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Tenor saxophone | Main | 54% | 13 | 13 / 0 / 0 | -0.340 | -0.755 | +0.0108 | 0 |
| Tenor saxophone | Main | 76% | 13 | 9 / 4 / 0 | -0.038 | -0.641 | +0.0009 | 0 |
| Electric guitar | Clean amp | 30% | 35 | 35 / 0 / 0 | -3.103 | -1.294 | +0.1039 | 0 |
| Electric guitar | Clean amp | 60% | 55 | 30 / 25 / 0 | -0.050 | +0.053 | +0.0066 | 0 |
| Electric guitar | Pickup | 30% | 35 | 35 / 0 / 0 | -2.361 | -1.058 | +0.0746 | 0 |
| Electric guitar | Pickup | 60% | 55 | 55 / 0 / 0 | -0.645 | -0.008 | +0.0103 | 0 |
| Bassoon | Main | 28% | 15 | 12 / 3 / 0 | -0.452 | -0.596 | +0.0043 | 0 |
| Bassoon | Main | 54% | 18 | 0 / 0 / 18 | +0.000 | +0.000 | +0.0000 | 0 |
| Harmonica | Main | 27% | 8 | 8 / 0 / 0 | -0.320 | -2.624 | +0.0573 | 0 |
| Harmonica | Main | 58% | 23 | 0 / 0 / 23 | +0.000 | +0.000 | +0.0000 | 0 |

## Recheck using the reserved recordings

We locked the [selection](selection.json) before running this comparison.
The [previous release](https://github.com/madfam-org/sound-hyperobjects/tree/9caa4603f9c54b9b26a21ffc6d746a04cd26e9cd/docs/instruments/evaluation)
had already published scores on these cases. The [recheck](../../effort_replay.py)
is descriptive. It neither selects models nor changes fits. It checks the
original sources, positions, efforts and uncalibrated scores. It also
checks every unchanged instrument. The only new label is `clean` for the
processed guitar path, including when the fitted response is disabled.

| Instrument | Pairs | Spectral error, dB ↓ | Level error, dB ↓ | Overlap ↑ | Closer / worse / tied |
|---|---:|---:|---:|---:|---:|
| [Tenor saxophone](../../../../../saxophone/docs/README.md) | 8 | 7.62 → 7.42 | 4.08 → 3.73 | 0.866 → 0.866 | 6 / 2 / 0 |
| [Electric guitar](../../../../../electric-guitar/docs/README.md) | 48 | 9.61 → 7.83 | 4.65 → 4.64 | 0.865 → 0.874 | 44 / 4 / 0 |
| [Bassoon](../../../../../bassoon/docs/README.md) | 16 | 8.13 → 7.79 | 4.29 → 3.85 | 0.858 → 0.867 | 3 / 3 / 10 |
| [Harmonica](../../../../../harmonica/docs/README.md) | 8 | 9.94 → 9.74 | 6.76 → 6.06 | 0.772 → 0.809 | 2 / 0 / 6 |
| All four | 80 | 8.70 → 7.99 | 4.83 → 4.60 | 0.852 → 0.865 | 55 / 9 / 16 |

| Instrument | Path | Effort | Pairs | Closer / worse / tied | Δ bands, dB | Δ level, dB | Δ overlap | New pitch misses |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Tenor saxophone | Main | 54% | 4 | 4 / 0 / 0 | -0.378 | -0.492 | +0.0205 | 0 |
| Tenor saxophone | Main | 76% | 4 | 2 / 2 / 0 | -0.204 | -0.898 | -0.0001 | 0 |
| Electric guitar | Clean amp | 30% | 8 | 8 / 0 / 0 | -2.741 | -0.728 | +0.1268 | 0 |
| Electric guitar | Clean amp | 60% | 16 | 12 / 4 / 0 | -0.109 | +0.073 | +0.0008 | 0 |
| Electric guitar | Pickup | 30% | 8 | 8 / 0 / 0 | -2.940 | -1.137 | +0.0798 | 0 |
| Electric guitar | Pickup | 60% | 16 | 16 / 0 / 0 | -0.641 | -0.046 | +0.0155 | 0 |
| Bassoon | Main | 28% | 6 | 3 / 3 / 0 | -0.151 | -1.599 | +0.0135 | 0 |
| Bassoon | Main | 54% | 7 | 0 / 0 / 7 | +0.000 | +0.000 | +0.0000 | 0 |
| Bassoon | Short | 28% | 2 | 0 / 0 / 2 | +0.000 | +0.000 | +0.0000 | 0 |
| Bassoon | Short | 54% | 1 | 0 / 0 / 1 | +0.000 | +0.000 | +0.0000 | 0 |
| Harmonica | Main | 27% | 2 | 2 / 0 / 0 | -0.629 | -3.138 | +0.1089 | 0 |
| Harmonica | Main | 58% | 6 | 0 / 0 / 6 | +0.000 | +0.000 | +0.0000 | 0 |

Only eight reserved files cover each of harmonica and saxophone. Two
harmonica comparisons improved, while all six firmer ones tied. The
saxophone has slightly lower median overlap than before at full precision.
Neither these comparisons nor their development counterparts are a
listening panel or a measurement of a particular build.

## Intensidad y señal

En la guitarra eléctrica comparamos la señal directa y la señal procesada
en limpio. Cada par procede de una misma ejecución. Al retirar una altura
para la prueba retiramos todas sus tomas, en ambas intensidades y por
ambas vías. Se conservaron los dos niveles en la guitarra eléctrica, el
fagot, la armónica y el saxofón. En la viola mantuvimos el ajuste anterior
porque aumentó el error en siete de las diez tomas más fuertes.

En la repetición con 80 casos reservados, el error espectral fue menor en
55, mayor en nueve e igual en 16. Las cuatro regresiones de guitarra
corresponden a la señal en limpio al 60 %. Son comparaciones digitales.
Sigue pendiente medir cada ejemplar físico.

[Commands and environment · Reproducción](../README.md#reproduce)
