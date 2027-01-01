# Tone and decay during a single note · Timbre y decaimiento de una nota

[Listen to a pair](../../playing/README.md#compare-a-single-response) · [Development](development.csv) · [First replay](screen.csv) · [Product replay](pairs.csv) · [Results and source hashes](snapshot.json) · [Credits](../../references/README.md)

The [gesture player](../../playing/gesture.mjs) can adjust a fitted response
during the attack, body and decay of a note. The correction changes the
levels of existing modes and diffuse bands. It leaves the solved
frequencies, control locations, random seed and mode shapes intact.
The optional movement of a pick across a course is a separate timing
control. None of the comparisons below uses a moving pick.

## Replay on earlier observations

The top 50 have **478 matched pairs on 35 models**, from 471 distinct
observations. Of these, 372 are same-type comparisons, 90 compare a
kit component and 16 use a related instrument. We report the earlier
fitted player and the current one, both at full calibration. All
unfitted controls have their original scores.

| Matched population | Pairs | Spectral error ↓ | Level error ↓ | Overlap ↑ |
|---|---:|---:|---:|---:|
| Top 50 | 478 | 9.16 → 8.73 dB | 4.60 → 4.32 dB | 0.844 → 0.856 |
| Top 50 with an adjustment | 360 | 9.34 → 8.83 dB | 4.57 → 4.00 dB | 0.843 → 0.859 |
| All 62 | 547 | 9.10 → 8.70 dB | 4.63 → 4.38 dB | 0.847 → 0.858 |

These are medians of pairs. The full collection has matches for 43 models. The second row is a subset of the first.
For the top 50, spectral error fell in 306 cases, rose in 54 and stayed
the same in 118. Level error fell in 227 and rose in 133. Overlap increased
in 252 and declined in 108. The median absolute pitch error went from
1.04 to 1.05 cents. All 340 pitched pairs remained within 50 cents.
Unpitched events have no pitch score.

The drum kit and electric guitar supply 138 of the 478 pairs. Giving
each of the 35 models the same weight, the **mean of the individual
median spectral errors** fell from 9.98 to 9.58 dB. The median fell on
21 instruments, stayed the same on 13 and rose on one. Level error
improved on 15 instruments and worsened on six. Overlap increased
on 16 and decreased on seven.

The recorder illustrates why we report both comparisons. Six of its seven
pairs had lower spectral error. The middle value came from the remaining
pair in both runs and rose from 8.95 to 8.99 dB. Median level error rose
from 2.16 to 2.94 dB. See the [model rows](snapshot.json) for the full
trade-offs and [individual pairs](pairs.csv) for each playing position.

Fifteen ranked instruments have no matched reserved pair. They are
bağlama, balalaika, cimbalom, dombra, hurdy-gurdy, lute, lyre, mandolin,
morin khuur, oud, reed organ, shamisen, synthesizer, theremin and veena.
The 51 out-of-range cases remain visible. Do not add the sample counts
from this study to the other [comparisons](../README.md).

The replay uses the [same observations](../../evaluation/README.md),
ports and effort values as the earlier evaluation. These recordings were
excluded from fitting. Their earlier scores have been public, so this is a
regression comparison. It gives no estimate of agreement with a physical
build of one of the designs. Treat the models as **unmeasured**.

Spectral error compares the level of each of 46 frequency bands after
normalising each spectrum. Level error compares envelopes relative to
each signal's own peak. Both errors are in dB and smaller is better.
Overlap compares the two normalised spectra and a larger value is better.
The [scorer](../../design/compare.py) measures the first 740 ms at 48 kHz.
It compares spectra only when the reference envelope exceeds −35 dB.
The level comparison also counts quieter windows. The last colour and
level adjustments continue into the tail, beyond the measured interval.

## How the adjustments were chosen

Development used 2,392 model and observation combinations across
44 calibrated instruments. Of these, 2,193 had a matching position
and 1,935 of those belong to the top 50. Every row records its
assignment, including observations outside the model's range. The same
source can be used by related models. The counts describe comparisons,
and may include repeated recordings or different articulations of one note.

1. Within an instrument, keep every [pitch or event group](../../references/groups.py)
   together across dynamics and articulations. Sort the groups and hold out
   every fourth one in turn, using fewer folds if needed. Rebuild the original
   response from the remaining groups for each fold. The development
   program contains none of the omitted observation IDs.
2. Use the reduced fit to render the **training** positions. Measure
   the spectral and envelope residuals against those training observations.
   For timbre, ignore silent windows, reduce the weight of bands near
   the floor and limit each residual to 21 dB. Collapse the 15 analysis
   windows into three groups for colour. Keep all 15 windows for level.
   Combine the repeated takes within each group before combining groups.
3. Require at least three contributing groups to fit a technique. Combine
   their results using 60% median and 40% mean, scaling down estimates
   supported by fewer than five groups. Smooth along frequency and time
   and retain every third spectral band. The [stored tables](../../playing/profiles.mjs)
   use quarter-decibel steps, up to ±14 dB for colour and ±6 dB for level.
   Each technique has 3 × 16 colour entries and 15 envelope entries.
4. Score the omitted observations with and without the adjustment.
   Require six matched examples spanning five or more groups and an
   available fit in each trial. Require a mean spectral error reduction
   of at least 0.10 dB and a positive median reduction. The mean and
   median increase in level error may each be at most 0.08 dB.
   Mean overlap may fall by at most 0.003. Reject any new missing pitch
   or error above 50 cents on a pitched trial. These are development
   criteria, with no guarantee for an individual note or library.
5. Refit the chosen techniques using the full development population.
   The [candidate table](candidates.json) includes 47 techniques on 28
   models, including 38 techniques on 23 ranked models. No curve changes
   after this step.

## Pitch regression check

An earlier version produced a new octave discrepancy for one **companion**
viola pluck. We added a release check in response. Withhold the entire
technique if any previously valid pitched observation has a missing
estimate or an error beyond 50 cents. Do not alter the player's pitches,
refit its curve or choose a subset of notes. This decision uses a known
regression set. It is a reason to obtain fresh observations before making
an independent accuracy claim.

All 47 proposals passed with the separate power estimates described
below. At port 4, effort 0.28, the target-free pitch estimate for the
viola pizzicato changed from +0.22 to +0.23 cents. The nearest strong
peak was within one cent of E3. All three reserved viola plucks had
absolute pitch errors under one cent.

Across all 62 models, four of 409 pitched pairs were already outside
50 cents. They involve one cello and three double bass plucks. The
proposal and product replays both retain these misses and add none.
Their two results files match byte for byte.

The [player](../../playing/balance.mjs) interpolates colour at 6, 52 and
290 ms, scales the raw coefficients by the fit strength and confidence,
and limits the first three matched harmonics to ±1.5 dB before applying
common level changes.

Oscillators and diffuse bands have separate power estimates. At each
envelope sample, restore the original sum of squared levels within each
group after the colour adjustment. Apply the decay curve, then scale
each group to preserve its own original peak power estimate. A combined
peak can change because the two peaks can occur at different times.
These bounds do not limit the final change in an individual partial or
guarantee equal perceived loudness.

An earlier implementation used one power estimate for both groups.
Changing the amount of mallet noise changed partial levels on marimba,
glockenspiel and vibraphone. The spatial displacement stayed the same.
After separating the groups, we repeated development, screening and
replay with the same folds and selection rules. The [regression
tests](../../playing/gesture.test.mjs) check the independence of the
groups and distinguish the physical displacement from emitted levels.

Setting `balance: false` retains the preceding fit. Setting
`calibration: 0` disables both layers. A missing fit, a different
assembly, an unsupported technique or a different observation count
also suppresses this adjustment. Consumers verify the complete
program and player separately.

## Reproduce

Use the [instrument environment](../../README.md#play-one-contact)
from `docs/instruments`. The recorded run used Node 22.19.0, Python
3.12.4, NumPy 1.26.4 and SciPy 1.17.0. The first commands check
the committed evidence and the two players without any recordings.

```sh
python -m bench.balance
python -m unittest bench.test_balance
node --test player/player.test.mjs playing/gesture.test.mjs
python -m design.audit --complete --playback sample --player playing
```

For a full rerun set `features` to a verified, local
[feature cache](../../references/README.md) outside this checkout.
Check the fitted table before replaying. Replay uses the table in the
player, never an unreviewed file from the output folder.

```sh
out=$(mktemp -d)
python -m bench.balance --develop "$features" --out "$out"
cmp "$out/development.csv" bench/balance/development.csv
cmp "$out/candidates.json" bench/balance/candidates.json
python -m bench.balance --screen "$features" --out "$out"
cmp "$out/screen.csv" bench/balance/screen.csv
cmp "$out/profiles.mjs" playing/profiles.mjs
python -m bench.balance --replay "$features" --out "$out"
cmp "$out/pairs.csv" bench/balance/pairs.csv
cmp "$out/snapshot.json" bench/balance/snapshot.json
```

## Cómo interpretar la comparación

La tabla ajusta el timbre y el decaimiento de una nota sin añadir
muestras ni cambiar las frecuencias del modelo. Para cada técnica
se retiraron grupos completos de notas o golpes antes de reconstruir
la calibración. El ajuste quedó fijado antes de repetir la evaluación.
Las 47 técnicas propuestas para 28 instrumentos superaron la comprobación
de afinación. De ellas, 38 corresponden a 23 de los 50 seleccionados.
En una versión anterior apareció una discrepancia de octava en la viola.
Con el cálculo por separado, el error de los tres pizzicatos de viola
quedó por debajo de una centésima de semitono.

En las 478 comparaciones de 35 de los 50 instrumentos, la mediana del
error espectral bajó de 9,16 a 8,73 dB y la del error de envolvente de
4,60 a 4,32 dB. El error espectral disminuyó en 306 casos, aumentó en
54 y no cambió en 118. La mediana por instrumento mejoró en 21 casos,
se mantuvo en 13 y empeoró en la flauta dulce. La mediana del error de
envolvente aumentó en seis instrumentos. Quince instrumentos carecen
de comparaciones en este conjunto.

La corrección conserva por separado la potencia máxima estimada de
los modos y del ruido. Así, cambiar el ruido de la baqueta mantiene
intactos los niveles de los parciales. El máximo de la mezcla puede
variar porque los dos grupos alcanzan sus máximos en momentos distintos.

Los análisis cubren los primeros 740 ms. Un error espectral o de
envolvente menor y una coincidencia mayor indican más cercanía a esas
grabaciones. Los resultados previos ya eran públicos. Ninguna de estas
pruebas mide un ejemplar construido a partir de los planos.
