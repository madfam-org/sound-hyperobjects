# What changes after the attack?

[Model selection and summaries](selection.json) · [All 1,536 trial renders](trial.csv) · [Earlier reserved scores](prior.csv) · [Released scores](../prior/pairs.csv.gz) · [Reproduce](../README.md#reproduce)

This report describes the [earlier player release](https://github.com/madfam-org/sound-hyperobjects/tree/9caa4603f9c54b9b26a21ffc6d746a04cd26e9cd/docs/instruments/bench/transfer).
Its tables are archived before the [effort study](../effort/README.md).

When a sound is strongly periodic, the fitted bands can still contain
energy around its harmonics. Supplying that entire difference as random
noise can add a hiss to the steady part of a note. We tried a single
[change](../../../METHODS.md) that reduces only the extra noise after the
initial contact. It follows the estimated harmonic share of the fit.
The model still generates the contact, air movement and periodic motion.

We investigated saxophone and bassoon alongside clarinet, oboe and
bagpipe. The first two motivated the candidate and the last three were
controls. We fixed the rule and screening thresholds before trying the
other 26 pitched models. These are engineering criteria chosen during
development. The [four bars](../../mallets/README.md) have a distinct
decay rule. Unpitched events stayed outside this trial.

## Development

We compared each trial with the [previous player](https://github.com/madfam-org/sound-hyperobjects/tree/ce2be81b60acb97ae90bb04c00e8508532a0cf8a/docs/instruments/player)
using the same omitted pitch, reduced calibration, position and gesture.
[Omission rows](../prior/folds.csv.gz) provide the baseline for each pair. Join on
`model` and `id`. For models we retained, the experimental scores in
`trial.csv` differ from the shipped scores in `folds.csv`. Every row
refers to the [same locked sources](../../../references/README.md).

A model needed a same-type reference (`direct`), at least 20 comparisons
(`pairs`) and four pitches (`pitches`). Spectral error had to fall on
at least 80% of pairs (`bands`) and the median paired change had to be
negative for at least 75% of pitches (`groups`). The overall median
paired improvement had to reach 0.5 dB (`change`). The median paired
increase in level error could be at most 0.15 dB (`level`). The median
paired decline in overlap could be at most 0.005 (`overlap`). No case
could newly miss the pitch estimate or exceed 50 cents (`pitch`).

The last column names any criteria missed. Negative change means lower
spectral error. A control stays outside the release regardless of score.

| Instrument | Pairs | Pitches | Lower error | Improved pitches | Paired change, dB | Result |
|---|---:|---:|---:|---:|---:|---|
| classical-guitar | 30 | 30 | 27 | 27 | -0.590 | Selected |
| piano | 158 | 47 | 113 | 35 | -0.236 | bands, groups, change |
| violin | 93 | 16 | 56 | 11 | -0.090 | bands, groups, change |
| flute | 47 | 8 | 46 | 8 | -0.931 | Selected |
| saxophone | 26 | 13 | 26 | 13 | -0.893 | Selected in pilot |
| pipe-organ | 25 | 22 | 16 | 15 | -0.061 | bands, groups, change |
| accordion | 11 | 11 | 11 | 11 | -0.013 | pairs, change |
| clarinet | 36 | 9 | 17 | 5 | +0.017 | Control, bands, groups, change |
| trumpet | 61 | 10 | 44 | 7 | -0.375 | bands, groups, change |
| harp | 83 | 36 | 67 | 30 | -0.387 | change |
| electric-guitar | 180 | 14 | 178 | 14 | -1.259 | Selected |
| harpsichord | 45 | 23 | 35 | 18 | -0.228 | bands, change |
| oboe | 38 | 7 | 33 | 6 | -0.350 | Control, change |
| bassoon | 44 | 16 | 44 | 16 | -1.093 | Selected in pilot |
| bagpipe | 5 | 3 | 3 | 2 | -0.028 | Control, pairs, pitches, bands, groups, change |
| horn | 39 | 9 | 38 | 9 | -0.992 | Selected |
| trombone | 184 | 16 | 175 | 16 | -0.943 | Selected |
| tuba | 25 | 6 | 24 | 6 | -0.741 | Selected |
| harmonica | 31 | 8 | 29 | 8 | -0.418 | change |
| sitar | 17 | 17 | 15 | 15 | -0.431 | pairs, change |
| recorder | 25 | 11 | 25 | 11 | -0.925 | Selected |
| lyre | 14 | 1 | 8 | 1 | -0.041 | pairs, pitches, bands, change |
| banjo | 45 | 22 | 0 | 0 | +0.169 | direct, bands, groups, change |
| ocarina | 11 | 7 | 11 | 7 | -0.972 | pairs |
| zither | 72 | 24 | 47 | 15 | -0.142 | bands, groups, change |
| qanun | 13 | 13 | 10 | 10 | -0.093 | pairs, bands, change |
| bass-guitar | 19 | 10 | 15 | 9 | -0.439 | pairs, bands, change |
| cello | 43 | 10 | 32 | 8 | -0.201 | bands, change |
| double-bass | 64 | 11 | 39 | 6 | -0.131 | bands, groups, change |
| ukulele | 10 | 10 | 5 | 5 | -0.078 | pairs, bands, groups, change |
| viola | 42 | 10 | 33 | 9 | -0.131 | bands, change |

For the nine selected models, spectral error fell on 583 of 600
comparisons and rose on 17. Of 123 omitted pitches, 120 improved by
median paired change. Frequent pitches and instruments with many
recordings contribute more pairs.

| Measure | Previous median | Revised median | Improved | Worsened |
|---|---:|---:|---:|---:|
| Spectral error, dB | 9.44 | 8.36 | 583 | 17 |
| Level error, dB | 4.257 | 4.225 | 300 | 300 |
| Overlap | 0.8799 | 0.8801 | 454 | 146 |

Level error moved in both directions equally often. All these cases
contributed to development. A listening comparison is a separate test.

## Recheck on previously published cases

After selecting the nine models we applied the same change to the
complete fits and replayed their reserved cases. Each model needed
at least four pairs on two pitches, a lower median spectral error,
an improvement in a strict majority of cases, and no new pitch misses.
Median level error could rise at most 0.25 dB and median overlap could
fall at most 0.005. This time we compare the two medians directly.
The player was not retuned on these cases.

| Instrument | Pairs | Spectral error, dB ↓ | Level error, dB ↓ | Overlap ↑ | Lower spectral error |
|---|---:|---:|---:|---:|---:|
| classical-guitar | 8 | 8.737 → 7.827 | 3.333 → 3.302 | 0.932 → 0.933 | 8 |
| flute | 13 | 9.612 → 8.909 | 3.702 → 3.662 | 0.912 → 0.914 | 12 |
| saxophone | 8 | 8.358 → 7.623 | 4.073 → 4.083 | 0.865 → 0.866 | 8 |
| electric-guitar | 48 | 10.507 → 9.607 | 4.690 → 4.648 | 0.864 → 0.865 | 48 |
| bassoon | 16 | 9.466 → 8.131 | 4.419 → 4.287 | 0.858 → 0.858 | 16 |
| horn | 5 | 8.479 → 7.924 | 5.133 → 5.080 | 0.913 → 0.913 | 4 |
| trombone | 28 | 7.667 → 6.642 | 3.812 → 3.813 | 0.898 → 0.898 | 27 |
| tuba | 9 | 10.376 → 9.175 | 6.187 → 6.197 | 0.894 → 0.894 | 8 |
| recorder | 7 | 10.086 → 8.948 | 2.127 → 2.159 | 0.965 → 0.966 | 7 |

Spectral error increased for four recordings, on flute E6, horn E♭4,
trombone C3 and tuba F3. Across all 142 the median level error rose
from 4.202 to 4.203 dB. The reserved scores were already visible.
They informed the release decision. An independent assessment needs
new recordings and listening comparisons.

## Cómo elegimos el cambio

Probamos una reducción del ruido añadido después del ataque. Comparamos
31 modelos con la misma nota excluida del ajuste. Los dos pilotos fueron
el saxofón y el fagot. Usamos clarinete, oboe y gaita como controles.
La tabla muestra todos los resultados, incluidos los criterios que no se
cumplieron. Nueve modelos pasaron las dos revisiones. En las tomas
reservadas, el error espectral bajó en 138 de 142 comparaciones y subió
en cuatro. El error mediano de nivel aumentó en 0,001 dB. Ya conocíamos
la evaluación anterior de estas tomas. Para generalizar los resultados
hacen falta grabaciones independientes.
