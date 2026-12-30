# Same gesture, different clocks · Un gesto a distintas frecuencias de muestreo

[Positions](positions.csv) · [Paired results](pairs.csv) · [Method and summary](snapshot.json) · [Measurement](../rates.py) · [Render](../exports.mjs)

When exporting the same note at 48, 96 and 192 kHz, do we keep the same bow
stroke, air turbulence and contact noise? Previously each output clock advanced
the random source once per frame. Even with the same seed, the excitation
changed with the rate.

Se compara el mismo gesto a 48, 96 y 192 kHz. El roce del arco, el aire y el
ataque comparten ahora un reloj de 48 kHz. Cada exportación calcula las
oscilaciones y la presión estéreo a la frecuencia solicitada. Esta prueba mide
la coherencia entre archivos sintéticos. La [comparación con grabaciones](../../evaluation/)
responde a otra pregunta. Los diseños siguen pendientes de mediciones físicas.

## What changed

For exports above 48 kHz, keep the random excitation and band filters on the
48 kHz reference clock. Interpolate the two diffuse channels together in time
before applying the output envelope and protection. A 160-tap Blackman–Harris
windowed sinc at 22.8 kHz supplies even and odd phases at 96 kHz. Other output
rates use a second 20-tap interpolator with 1,024 fractional steps and linear
interpolation between adjacent kernels. Each block carries its filter margins.
Lookahead comes from the seeded model. Playback requires neither a recording nor
a stored 48 kHz render.

Phase, modal sums, pitch changes, gating, stereo pressure and output dither run
on the requested clock. The model still extends to 21.8 kHz. Rates at or below
48 kHz retain the previous path. Results apply to the tested rates and gestures.

## Selection

The fixed panel contains 62 starting positions and 145 additional contacts.
The second group came from a survey of an [earlier player](https://github.com/madfam-org/sound-hyperobjects/tree/9caa4603f9c54b9b26a21ffc6d746a04cd26e9cd/docs/instruments)
across 3,575 positions before this change. For each higher rate we included
the lowest overlap on each instrument and the ten largest differences in
each of band error, level error, RMS and time to 90% of peak. Repeated contacts
count once. This deliberately favours difficult cases. Medians describe the panel.

Render three seconds per position at 68% effort and zero cents offset. The
schedule enables the published fit where available. Keep the default seed and
technique. Both players receive the **same compiled program**. We compare against
[the previous player](https://github.com/madfam-org/sound-hyperobjects/tree/92bd6e3c8fde603daa2d3503355d00079f51c599/docs/instruments/player).
The script requires identical modal parameters at every rate, identical 24-bit
stereo WAVs at 48 kHz and exact equality between irregular reads and a full
render of the current version.

## How to read the scores

Decode each 24-bit export. Low-pass all three rates with a 22 kHz linear-phase
Kaiser filter (β = 9, length 112 times the decimation factor plus one).
Remove the common delay of 56 samples at 48 kHz. Keep all 144,000 stereo
frames. Agreement in dB is 20 log₁₀ of the reference norm divided by the norm
of the difference. Use both channels with no gain fitting, delay search or
onset correction. Higher is closer. The code calls this quantity `snr_db`.

The other three measures use the [common onset and spectral analysis](../../design/compare.py)
on the mono mid signal through 740 ms. Higher overlap and lower differences in
band balance and level indicate a closer match. One overlap per rate was
unchanged at six decimal places. Agreement, band error and level error improved
in all 414 pairs.

| Rate | Previous median agreement | Current median | Current minimum | Lowest current overlap |
| --- | ---: | ---: | ---: | ---: |
| 96 kHz | 17.32 dB | 77.85 dB | 50.75 dB | 0.999999 |
| 192 kHz | 17.32 dB | 76.38 dB | 50.47 dB | 0.999993 |

The agreement figures concern only the shared band of the synthetic exports.
They give no measure of a microphone noise floor or a physical specimen's fidelity.

## Reproduce from the checkout

Run these commands from `docs/instruments` with the pinned [compiler and
scientific dependencies](../../README.md). The previous source directory
must be outside the checkout. The replay keeps only one position's audio at
a time. It downloads no recordings.

```sh
python -m bench.rates
work="$(mktemp -d)"
old=92bd6e3c8fde603daa2d3503355d00079f51c599
git archive "$old" -- player | tar -x -C "$work"
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m bench.rates \
  --previous "$work/player" --out "$work/replay"
diff -u bench/rates/pairs.csv "$work/replay/pairs.csv"
```

The original comparison used Node 22.19.0, NumPy 1.26.4 and SciPy 1.17.0. The checked-in
table is pinned by its SHA-256 digest. Runtime and platform math can affect
the last digits. Review any differences before changing the snapshot.
