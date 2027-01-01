# Compare a take · Comparar una toma

A maker can follow a key, string, fret, valve or impact site from its 3D
parts to an exact sound graph. Choose the playing position **before**
recording. The same gesture and effort go to the player for every repeat.
The player receives no recording. All audio stays outside this checkout.

Elige primero la posición y el esfuerzo. El plan vincula la pieza real que
vas a tocar con sus nodos, etiquetas y frecuencias. Conserva una toma por
archivo y anota la configuración. El informe permite revisar las diferencias
sin modificar el grafo ni certificar una medición física.

[Tone and decay](balance/README.md) · [Four attack comparisons](observations/README.md) · [Bağlama, mandolin and synthesizer](notes/README.md) · [Reserved set](../evaluation/README.md) · [Model limits](../METHODS.md)

The measurement commands below use the nine-module reference player.
For a side-by-side test with the additional technique profiles or a
moving pick, use the [single-note comparison](../playing/README.md#compare-a-single-response).

## Start at one playing position

Use the [pinned compiler](../README.md#play-one-contact), Node.js 22 and a
Python environment with NumPy 1.26.4 and SciPy 1.17.0. Run these commands
from `docs/instruments`. Point `work` at a new location outside the checkout.

```sh
work=$(mktemp -d)
python -m bench plan "$work/guitar" --instrument classical-guitar \
  --port 62 --effort 32 68 84 --repeats 2
```

1. Use `schedule.csv` to find the sounding element and the primary and
   related parts. Port numbers start at zero. A hammer can excite several
   elements. A reed can be inactive in the chosen bellows direction. Keep
   the filenames, plan and schedule unchanged.
2. Fill in `setup.json` with strings. Include the specimen ID, string or
   reed setup, tuning reference, room, temperature, microphones, placement,
   gain, source and permission to use the recordings. Leave unknown fields
   empty. Use a fresh session if the setup changes.
3. Capture one isolated gesture per file under `takes/`. Prefer 24-bit PCM
   at 48 or 96 kHz with a fixed microphone and gain. Allow about 100 ms of
   quiet lead, then an uncut attack and decay. Hold a sustained gesture
   for at least 1.4 seconds. Leave headroom. Disable automatic gain, pitch
   correction, compression, denoising and reverb. The effort settings are
   performance instructions in percent, without a measured force scale.
4. Compare as many takes as you have. A partial session keeps empty slots
   visible. Use a fresh output directory for each report.

```sh
python -m bench compare "$work/guitar" --out "$work/results"
```

Each local plan pins the graph, compiled program, solid assembly revision,
model, twin, measurement status, player and analysis code. Keep a session
with its original checkout. The plan supports one to five distinct integer
efforts (1–100), one to ten repeats per effort, and multiple ports on one
instrument. Omit `--port` to cover every position. Schedule several
instruments together, or use `--all` for the full 62-instrument collection.

```sh
python -m bench plan "$work/pipes" --instrument pan-flute --air-rise-ms 400
python -m bench plan "$work/collection" --all
```

A positive rise applies only to wind or free-reed gestures. The range is
0–2,000 ms. Leave it at zero for the original articulation. Record the
intended setting in advance to avoid selecting the best match after
listening. A rise value describes the supply curve. The sound can peak
earlier or later.

## Read the report

`measurements.csv` lists each scheduled file as `missing`, `rejected`,
`duplicate` or `compared`. `summary.json` records counts, missing setup
fields and fingerprints of the plan, setup and results. It excludes setup
values and waveforms. Keep the plan, setup and originals together privately.
No report changes a graph, fits a response or verifies a specimen.

- Accept mono or stereo WAV, 24–192 kHz, 0.90–30 s, up to 40 MiB. Use
  16-, 24- or 32-bit integer PCM or floating point. A clipped, silent,
  non-finite, truncated or too short take can be rejected. Extra WAV files
  stop the comparison. Repeated decoded float32 samples at the same rate
  and channel count count once, even if file metadata differs.
- Review `flags` for bandwidth, gain, short lead, late peak or a channel
  substitution. The [meter](meter.py) uses the first 11 s, taking the stereo
  mean unless the side-to-mid standard deviation ratio exceeds 1.28, when
  it takes the left channel. It resamples to 48 kHz, removes low-frequency
  drift at 16 Hz and locates onset from a 3 ms energy trace. It renders a
  1.6 s gesture at full detail with the published response where available.
- `level_db` is the RMS difference of peak-normalised level curves at 15
  times through 740 ms. `bands_db` compares 46 normalised bands from
  32.7 Hz to 19.34 kHz while the reference exceeds −35 dB. Both apply a
  −60 dB floor. Lower errors are better. `overlap` averages the cosine
  between the same active spectra. One is exact directional agreement.
  These are relative digital comparisons. None measures sound pressure in
  the room or predicts how convincing a listener will find a performance.
- `t10_ms` and `t90_ms` are the first 5 ms RMS bin centres to reach 10%
  and 90% of the peak in the shared rise window, up to 1.4 s from onset.
  A noisy lead or short gate can change both. Inspect the recorded trace.
- `blind_hz` estimates a fundamental in the first 320 ms without a pitch
  hint. It is compared to the nearest eligible declared element. The
  separate `near_hz` is the strongest peak within 100 cents of the primary
  guide. Columns show signed deviations. Investigate missing estimates,
  deviations above 50 cents and a source guide peak over 35 dB below the
  strongest peak. A nearby harmonic can mislead either check. Event
  controls such as cymbal impacts have no pitch guide.
- `period_hz` checks repetition in the waveform without using a guide or
  the spectral estimate. [period.py](period.py) uses the Type II normalised
  square difference function from McLeod and Wyvill,
  [A Smarter Way to Find Pitch](https://quod.lib.umich.edu/cgi/p/pod/dod-idx/smarter-way-to-find-pitch.pdf?c=icmc%3Bidno%3Dbbp2372.2005.107%3Bformat%3Dpdf)
  (ICMC 2005). The following settings belong to this study. Five 96 ms
  windows start 56 ms apart. Skip those more than 40 dB below the loudest
  window. After the zero-lag lobe, take the first positive peak reaching
  0.65 and 90% of the strongest candidate. Interpolate the lag, then
  reject estimates outside 24–6,200 Hz. Choose the observed frequency
  with the smallest clarity-weighted distance to all others in cents.
- `period_clarity` is the selected peak height. `period_windows` counts
  accepted windows. `period_spread_cents` is the largest distance from
  that candidate, blank with fewer than two readings. Compare signed
  `period_delta_cents` against the nearest guide and
  `period_vs_blind_cents` against the spectral estimate. Missing readings
  stay blank. Multiple partials can share a period. Strong harmonics can
  also suggest an octave error. These columns supplement the existing
  review flags without changing them.

The [additional study](observations/README.md) illustrates common failures.
The [grouped development comparison](transfer/README.md) leaves one pitch
or identified take group out of 44 fits and reports every skipped position.
The [mallet study](mallets/README.md) separates development by pitch.
The [independent comparison](strikes/README.md) uses 146 additional strikes
to test the two published players without changing either.
Keep the measurements, listening notes and evidence about the object
separate. Review a new specimen against its own geometry before making
claims about physical accuracy.
