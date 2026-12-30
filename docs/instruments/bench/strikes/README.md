# Do the new decay settings carry over to other strikes?

We set aside 146 isolated strikes from six Freesound contributors to compare
[two](https://github.com/madfam-org/sound-hyperobjects/tree/7da66de750e0444b64b50a3b1108647abb55ac7f/docs/instruments/player)
[published players](https://github.com/madfam-org/sound-hyperobjects/tree/ce2be81b60acb97ae90bb04c00e8508532a0cf8a/docs/instruments/player).
We fixed the [selection](sources.jsonl), players and [analysis plan](plan.txt)
locally before decoding these WAVs. The players use identical graphs, contact,
effort, seed and calibration. The recordings never enter synthesis. Do not
fit to these results or combine them with the [development folds](../mallets/README.md)
or [reserved replay](../../evaluation/README.md).

## Reading the results

[Individual rows](measurements.csv) · [Summary and digests](snapshot.json) ·
[Analysis code](../strikes.py)

The revised player reduced spectral error in **88 of 121** comparisons
through 210 ms and **102 of 112** through 740 ms. The longer comparison
reuses a subset of the strikes. Do not add the counts. Median spectral
error fell from 12.29 to 11.42 dB in the first window and from 12.25 to
10.91 dB in the longer window. The median paired changes were −0.54 and
−1.23 dB respectively.

**Bamboo marimba is the exception.** Spectral error rose on all twelve
early strikes and on all three that lasted long enough for the second
comparison. Only two pitches remained in that longer group. The median
envelope error exceeded 20 dB in both versions there. One small instrument
does not establish how well the model represents other marimbas. Retain
these misses and use a separate specimen for future changes.

The median early overlap fell slightly. The longer median level error
rose by 0.11 dB. Each arrow in the tables compares the previous and revised
medians for the same matched strikes. Lower band and level errors and
higher overlap mean closer agreement. A comparison can improve on one
measure and worsen on another.

### First 210 ms

| Instrument | Pairs | Positions | Lower band error | Band error / dB ↓ | Level error / dB ↓ | Overlap ↑ |
|---|---:|---:|---:|---:|---:|---:|
| Xylophone | 24 | 8 | 24 | 12.34 → 9.99 | 6.15 → 6.17 | 0.900 → 0.909 |
| Marimba | 12 | 6 | 0 | 10.56 → 12.61 | 10.23 → 10.33 | 0.899 → 0.894 |
| Glockenspiel | 46 | 12 | 26 | 12.97 → 12.88 | 3.86 → 3.92 | 0.844 → 0.845 |
| Vibraphone | 39 | 37 | 38 | 10.88 → 9.74 | 1.72 → 1.70 | 0.966 → 0.966 |
| All | 121 | 63 | 88 | 12.29 → 11.42 | 3.75 → 3.74 | 0.896 → 0.892 |

| Contributor | Pairs | Positions | Lower band error | Band error / dB ↓ | Level error / dB ↓ | Overlap ↑ |
|---|---:|---:|---:|---:|---:|---:|
| Komponist | 2 | 2 | 2 | 9.00 → 7.79 | 1.85 → 1.82 | 0.877 → 0.879 |
| atonia | 37 | 37 | 36 | 11.03 → 9.76 | 1.72 → 1.70 | 0.966 → 0.966 |
| cabled_mess | 46 | 12 | 26 | 12.97 → 12.88 | 3.86 → 3.92 | 0.844 → 0.845 |
| juancamiloorjuela | 0 | 0 | — | — | — | — |
| stamperadam | 24 | 8 | 24 | 12.34 → 9.99 | 6.15 → 6.17 | 0.900 → 0.909 |
| stomachache | 12 | 6 | 0 | 10.56 → 12.61 | 10.23 → 10.33 | 0.899 → 0.894 |

### First 740 ms

| Instrument | Pairs | Positions | Lower band error | Band error / dB ↓ | Level error / dB ↓ | Overlap ↑ |
|---|---:|---:|---:|---:|---:|---:|
| Xylophone | 24 | 8 | 22 | 12.88 → 11.22 | 7.82 → 8.03 | 0.905 → 0.912 |
| Marimba | 3 | 2 | 0 | 12.51 → 14.78 | 20.68 → 20.73 | 0.807 → 0.795 |
| Glockenspiel | 46 | 12 | 41 | 12.57 → 11.64 | 4.08 → 4.17 | 0.883 → 0.884 |
| Vibraphone | 39 | 37 | 39 | 10.70 → 8.74 | 1.86 → 1.70 | 0.974 → 0.975 |
| All | 112 | 59 | 102 | 12.25 → 10.91 | 4.28 → 4.39 | 0.905 → 0.912 |

| Contributor | Pairs | Positions | Lower band error | Band error / dB ↓ | Level error / dB ↓ | Overlap ↑ |
|---|---:|---:|---:|---:|---:|---:|
| Komponist | 2 | 2 | 2 | 9.34 → 7.40 | 1.93 → 1.92 | 0.905 → 0.907 |
| atonia | 37 | 37 | 37 | 10.72 → 8.83 | 1.86 → 1.70 | 0.974 → 0.975 |
| cabled_mess | 46 | 12 | 41 | 12.57 → 11.64 | 4.08 → 4.17 | 0.883 → 0.884 |
| juancamiloorjuela | 0 | 0 | — | — | — | — |
| stamperadam | 24 | 8 | 22 | 12.88 → 11.22 | 7.82 → 8.03 | 0.905 → 0.912 |
| stomachache | 3 | 2 | 0 | 12.51 → 14.78 | 20.68 → 20.73 | 0.807 → 0.795 |

### Register and coverage

| Contributor | Rows | Octave shift | Within 2 semitones | No usable register | Outside range | Too short | Early | Longer |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Komponist | 2 | +0 | 2 | 0 | 0 | 0 | 2 | 2 |
| atonia | 37 | +0 | 36 | 0 | 0 | 0 | 37 | 37 |
| cabled_mess | 46 | +3 | 46 | 0 | 0 | 0 | 46 | 46 |
| juancamiloorjuela | 16 | -1 | 0 | 16 | 0 | 0 | 0 | 0 |
| stamperadam | 33 | +2 | 33 | 0 | 9 | 0 | 24 | 24 |
| stomachache | 12 | +1 | 12 | 0 | 0 | 0 | 12 | 3 |

Sixteen wood-box strikes had no consistent register under the fixed
rule. Nine more xylophone pitches fell outside the design. The test kept
the one matched strike whose strongest peak differed from its note by
more than two semitones (116348). Four files had samples at or very near
full scale (348908, 348919, 348921 and 130529). These are review flags.
All source WAVs were at 44.1 kHz.

### Resultados

En 146 golpes de seis colaboradores, el error espectral disminuyó en
88 de las 121 comparaciones de los primeros 210 ms y en 102 de las 112
que alcanzaron 740 ms. Esas 112 tomas pertenecen al primer grupo.
El error de nivel de la ventana larga aumentó de 4,28 a 4,39 dB.

En la marimba de bambú aumentó el error espectral en los doce golpes
y en los tres que alcanzaron la segunda ventana. En el xilófono, 16
grabaciones quedaron sin registro fiable y nueve fuera del rango del
modelo. Conservamos todas las filas. Ninguna grabación se usó para
ajustar el modelo y ninguna corresponde a un ejemplar físico de estos
diseños.

## Where the comparisons come from

| Contributor | Instrument | Individual strikes | How we read the notes |
|---|---|---:|---|
| atonia | Vibraphone | 37 | MIDI numbers |
| Komponist | Vibraphone | 2 | F4 and B4, mezzo forte with a hard stick |
| cabled_mess | Glockenspiel | 46 | Named pitches |
| juancamiloorjuela | Xylophone | 16 | Wood box, named pitches |
| stamperadam | Xylophone | 33 | Kelon bars, named pitches |
| stomachache | Marimba | 12 | Bamboo bars, two strikes at each of six pitches |

The [ledger](sources.jsonl) gives the title, creator, licence, source page
and archive location for each recording. Join to the table on `sound`.
Only the selected clips have been checked for
[CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/).
The selection uses the [FSD50K v1.0](https://doi.org/10.5281/zenodo.4060432)
curation by Eduardo Fonseca, Xavier Favory, Jordi Pons, Frederic Font and
Xavier Serra under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
We selected and grouped the rows, assigned pitches and efforts and computed
timings, signal measurements and differences. Retain the
[credit and dataset notice](../../../../NOTICE.md#freesound-and-fsd50k).
The repository includes no audio.

We checked the IDs, links, archive members and file hashes against the
3,479 original references and 76 additional observations. We also checked
decoded PCM digests within the selection and against the 76. The earlier
mallet references came from different contributors. These checks cannot
exclude edits, copies under other names or shared equipment. Several
strikes come from the same bar or recording session. Treat the counts as
descriptive. None of these sources measures the specific object in the
geometry pack.

## Protocol

1. Decode the verified files. Preserve the original rate, channels, peak,
   count of samples close to full scale, length and onset in the table.
   Use the [reference preprocessing](../../references/measure.py) to align
   and analyse the mid channel at 48 kHz.
2. Use the named pitch, with C4 = MIDI 60. Start the bamboo sequence on
   F3. For each of the last four sets, choose a single octave correction
   by rounding the median distance in octaves from the label to the
   strongest source peak in the first 320 ms or the available interval.
   Require a majority within two semitones after that correction. Mark
   disagreements and keep them in the results. A strong partial can be
   louder than the fundamental. Never correct a single note by ear.
3. Require an exact playable note. Use 32% effort for soft or low, 84%
   for hard, 68% otherwise. Keep the current and previous players at full
   calibration with their main gesture for 1.12 s. The renderer never sees
   the recorded frequency or envelope.
4. Use the [same metrics](../../evaluation/README.md#protocol) through
   210 ms (11 centres, at least 282 ms available from onset) and again
   through 740 ms (15 centres, at least 820 ms available). Only use complete
   windows. Do not pad short tails. Rows outside the range, too short or
   without a usable register remain in the table with empty comparisons.
5. At active centres (reference envelope above −35 dB), compare the
   normalised spectrum across 46 logarithmically spaced bands from
   32.7 Hz to 19.34 kHz. Report the RMS difference in dB and the mean
   cosine overlap. Compare relative RMS envelopes across all included
   centres. The level floor is −60 dB. Lower errors and higher overlap
   indicate a closer match on these measures. The primary measure is
   median band error. Count improvements on the individual pairs.
   The median paired change can differ from the change between medians.

## Reproduce

The [first report](https://github.com/madfam-org/sound-hyperobjects/tree/bb4e9c9a09a0b92564f4a37e92e57751de94bfef/docs/instruments/bench/strikes)
retains the exact players and hashes used for this test. The later
[noise change](../transfer/README.md) excludes all four bars. We repeated
the experiment and checked the entire CSV against its original SHA-256.
Every assignment and measurement stayed identical. The snapshot records
both player hashes. This rerun adds no new evidence.

Run `python -m bench.strikes` in `docs/instruments` for an offline check.
It verifies the selection, plan, assignments, module digests, program
digests, source receipts, paired rows and summaries. This is the CI check.

For an independent replay, use the [reference environment](../../references/README.md)
with Node and a writable directory outside this checkout. Set `FSD_METADATA`
to the unchanged [metadata archive](https://zenodo.org/api/records/4060432/files/FSD50K.metadata.zip/content).
The tool verifies its digest and checks the original title, uploader and
licence. The optional fetch reads only the named members, spaces requests
and can resume from verified files. Omit the fetch if the directory already
contains the verified `<sound>.wav` files. Keep this cache outside Git.

```sh
work=$(mktemp -d)
base=7da66de750e0444b64b50a3b1108647abb55ac7f
git archive "$base" player | tar -x -C "$work"
export FSD_METADATA=/path/to/FSD50K.metadata.zip
python -m bench.strikes --cache "$work/wav" --fetch
python -m bench.strikes --cache "$work/wav" --previous "$work/player" \
  --out "$work/replay"
cmp bench/strikes/measurements.csv "$work/replay/measurements.csv"
cmp bench/strikes/snapshot.json "$work/replay/snapshot.json"
```

The manifest checks the previous player before it runs. Other numerical
libraries may affect the last digits. Investigate differences before
drawing conclusions.
