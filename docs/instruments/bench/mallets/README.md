# What rings after the mallet leaves the bar?

[Pitch omissions](folds.csv) · [Results and hashes](folds.json) · [Reproduction code](../mallets.py) · [Reserved replay](../../evaluation/README.md) · [Separate strikes](../strikes/README.md)

In the [previous player](https://github.com/madfam-org/sound-hyperobjects/tree/7da66de750e0444b64b50a3b1108647abb55ac7f/docs/instruments/player),
a xylophone G5 had a strong line at 784 Hz, yet the blind pitch estimate
could settle near 87 Hz. Quieter lines supported a false subharmonic.
That estimate alone cannot tell us what a listener heard.

The bar model already accounts for the first bending mode. A short
analysis window spreads some of its energy into neighbouring bands.
Pooling strikes at nearby pitches spreads it further. Treating the entire
difference as sustained random noise can count that energy twice.

The [new player](../../player/noise.mjs) preserves the broadband strike.
As contact ends it reduces the *additional fitted noise* around the first
mode, leaving the bar, resonator and native excitation intact. It uses
the playing pitch after tuning and the attack time from the contact
model. It does not search for a note in the rendered signal. The same
rule applies to all 174 calibrated positions across four instruments.
A celesta with no fitted response has no such residual.

## Development results

We took each sounding pitch out of the fit in turn. Each omission removes
all its microphones, strikes and effort levels together. Both players
then receive the same reduced response, playing position, effort and seed.
The original reference split stays fixed. This test helped choose the
decay and frequency range. It estimates performance on these libraries
and cannot establish generalisation to new instruments or rooms.

| Instrument | Pitches omitted in turn | Matched / total | Lower band error | Bands, dB ↓ | Level, dB ↓ | Overlap ↑ | Blind estimates over 50 cents ↓ |
|---|---:|---:|---:|---:|---:|---:|---:|
| Glockenspiel | 6 | 15 / 15 | 13 | 14.85 → 13.47 | 6.83 → 6.81 | 0.857 → 0.853 | 11 → 3 |
| Marimba | 8 | 24 / 24 | 19 | 13.35 → 11.12 | 5.55 → 5.44 | 0.922 → 0.930 | 9 → 3 |
| Vibraphone | 9 | 41 / 41 | 37 | 10.79 → 7.51 | 3.25 → 3.27 | 0.971 → 0.973 | 5 → 0 |
| Xylophone | 6 | 29 / 35 | 28 | 12.43 → 8.58 | 8.01 → 7.71 | 0.884 → 0.899 | 26 → 0 |
| All | 29 | 109 / 115 | 97 | 12.40 → 9.47 | 5.90 → 5.80 | 0.919 → 0.922 | 51 → 6 |

The arrows compare medians across matched takes except for the last
column, which counts spectral estimates. Glockenspiel overlap fell and
vibraphone level error rose slightly. The six remaining large pitch
disagreements deserve inspection. Six xylophone strikes lie outside
the design range. Each appears in the CSV with blank measurements.
These tests use the [same time windows and scales](../../evaluation/README.md#protocol)
as the reserved comparison. No take here belongs to that partition.

En los cuatro instrumentos retiramos una altura completa de la calibración
en cada prueba. Bajó el error espectral en 97 de 109 casos. La coincidencia
espectral del glockenspiel empeoró ligeramente y aumentó un poco el error
de nivel del vibráfono. Usamos estas tomas para elegir los parámetros.
Aún falta contrastar los resultados con ejemplares físicos medidos.

## Reproduce

From `docs/instruments`, run `python -m bench.mallets` offline to check
the assignments, feature inventory, program and method digests, counts
and aggregates. To recompute every fold, use the
[verified feature cache](../../references/README.md) and a checkout
containing the previous player. No WAVs or network calls are required.

```sh
work=$(mktemp -d)
base=7da66de750e0444b64b50a3b1108647abb55ac7f
git archive "$base" player | tar -x -C "$work"
python -m bench.mallets --previous "$work/player" \
  --features /path/to/features --out "$work/replay"
cmp "$work/replay/folds.csv" bench/mallets/folds.csv
```

The command checks the digest of all runtime modules before running the
previous player. Different numerical libraries may affect the last digits.
Review every difference before replacing a published result.
