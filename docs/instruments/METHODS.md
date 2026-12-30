# From an assembly to a field

[Player and rebuild commands](README.md) · [Selection](selection/README.md) · [Reference ledger](references/README.md)

These models answer a conditional question. Given this shape, a chosen set of
materials and a gesture at this contact, which frequencies and moving parts
could contribute to the sound? They are unmeasured designs. Absolute loudness,
maximum safe load, feel, radiation at a particular microphone and agreement
with an individual manufactured specimen remain unknown.

## Graph and coordinate system

[The reader](design/geometry.py) checks the pack, component declarations,
assembly digest, component transforms and mesh. Coordinates use millimetres
in the assembly frame. Equations use SI units unless a field names another
unit. Positions in the GLB are kept at analysis precision. The display rotation
at the GLB root does not enter the solve. The [compiler](design/author.py)
lowers the graph again and compares the network with the solver output and the
source certificate. Opening the graph runs no CAD code.

A port is a playable control, such as a key, fret, hand position or stroke. It
can refer to several systems. A system binds a part to one acoustic state. It
can represent a bore with a specific set of open holes or a wire held at a
specific stop. A single solid part can therefore support many systems.

The [field records](design/field.py) store modal frequency in Hz, amplitude
decay to −60 dB in seconds, signed gain, order and contact axis. Optional fields
carry a sampled shape, phase in radians and effort exponent. The fixed,
longitudinal, torsional, radial and lateral axes have different interpretations.
Order is angular on round parts. Samples are signed and normalised per shape.
Where the graph carries an analytical string law, the player computes partials
from the active span. A lack of tabulated modes on a wire is intentional.

## Strings and soundboards

- [Projection](design/projection.py) resolves boundaries, holes, thicknesses
  and stiffeners from mesh sections. The [plate](design/plate.py) uses a
  tensor product of cubic B-splines for bending, with an orthotropic material
  law and a condensed in-plane field on curved plates. Ribs and bridge seats
  affect the response. The [cavity](design/cavity.py) couples plates to a
  compressible volume, lateral pressure modes and aperture flow. The surface
  projection retains a subset of these modes on a masked spatial grid. It
  cannot resolve every valley of a high-order mode. Background includes
  [classical guitar soundboards](https://pubmed.ncbi.nlm.nih.gov/39937227/), [curved violin shells](https://violinacoustics.com/wp-content/uploads/2015/08/jasa-shell-paper.pdf#page=1)
  and [aperture conductance](https://pmc.ncbi.nlm.nih.gov/articles/PMC4353046/). The elastic assumptions use
  [Boutillon and colleagues, Table 1](https://perso.ensta.fr/~touze/PDF/Batwoman/BoutillonEtal_Piano_2013.pdf#page=4) as a reference for timber
  values. Grain, glue, humidity and actual losses need measurements.
- [Wires](design/filament.py) and [stops](design/stops.py) supply lengths,
  mass density, tension and bending stiffness. Check [nylon string data](https://www.daddario.com/en-gb/products/ej45-pro-arte-nylon-classical-guitar-strings-normal-tension),
  [bowed string tensions](https://shop.gamutmusic.com/pages/tension-table-violin) and [piano stretch](https://pubs.aip.org/asa/jasa/article/138/4/2359/900231/Explaining-the-Railsback-stretch-in-terms-of-the)
  for the scope of those estimates. An active partial uses the frequency
  ratio `n √((1+B n²)/(1+B))` before the small corrections from coupling.
  [Bridge contacts](design/structure.py) sample the shared modes. The
  [player](player/strings.mjs) uses a complex mobility and adds the transient
  response, weaker transverse polarisation and nearby passive strings. See
  [bridge interaction](https://euphonics.org/5-1-1-coupling-a-string-to-the-instrument-body/), [pluck synthesis](https://euphonics.org/5-3-synthesising-plucked-strings/)
  and [two coupled strings](https://euphonics.org/7-3-2-double-string-simulations/). Closely spaced unisons can
  beat. A passive string does not receive a second artificial attack.
- Bowed playing uses a reduced stick–slip excitation with finite width and
  separate attack and pitch motion. It cannot predict every unstable regime
  of [a real bow](https://caml.music.mcgill.ca/lib/exe/fetch.php?media=publications%3Amansour_stringmodellingpt1_aauwa_2016.pdf#page=2). A curved end contact is an approximation
  to [the moving termination](https://www.tud.ttu.ee/web/dmitri.kartofelev/publications/smacsmc2013.pdf#page=1) in a long bridge. Magnetic
  instruments include coil position, spatial averaging and electrical load.
  [Pickup position and plucking point](https://webspace.eecs.qmul.ac.uk/s.e.dixon/pub/2017/MohamadDixonHarte-JASA2017.pdf#page=1) constrain different
  families of spectral nulls.
- The [hammer](design/hammer.py) integrates dispersive string modes and
  compression of a nonlinear felt contact. It precomputes three impact
  strengths at 192 kHz and interpolates their complex responses. The
  rigid-target extremes use the A0 and F7 examples in [Russell and Rossing,
  p. 6](https://www.acs.psu.edu/drussell/Publications/pianohammer.pdf#page=6) to check the order of
  magnitude of the force spectra at 1 and 4 m/s. Intermediate stiffness,
  exponent and effective mass are estimates. This is a model of one action.

## Air columns, tongues and circuits

- [Transmission](design/transmission.py) propagates complex pressure and
  volume flow through changing cross sections, vents, loads and radiation
  boundaries. [Fingering](design/fingering.py) and the [driver](design/winds.py)
  select playable branches. Bore motion retains complex pressure samples for
  up to twelve prominent harmonics. The model uses a plane-wave approximation,
  simplified losses and limited pitch correction at the source. Read the
  [woodwind](https://www.phys.unsw.edu.au/jw/woodwind.html) and [brass](https://phys.unsw.edu.au/jw/brassacoustics.html) acoustics
  guides and the [flue discussion](https://www.phys.unsw.edu.au/music/people/publications/Fletcher1998b.pdf#page=2). [Vessels and ranks](design/pipes.py)
  use different boundary conditions. A compact vessel carries a single pressure.
- [Free reeds](design/reeds.py) use flexural modes of a profiled tongue and
  airflow direction. A bellows can select opposing tongues. Compare
  [free-reed acoustics](https://physicstoday.aip.org/features/acoustics-of-free-reed-instruments). A [jaw harp](design/mouth.py) uses a
  vibrating tongue coupled to a changing mouth filter. See the [experimental
  study](https://dael.euracoustics.org/confs/acoustics2008/data/articles/001184.pdf#page=1). The mouth is an assumed resonator.
- [Electronic sources](design/electronics.py) use antenna capacitance and
  difference frequency for the theremin, or two oscillator paths and a filter
  response for a subtractive instrument. The field view represents signal
  voltage on a relative scale. The [theremin notes](https://ocw.mit.edu/courses/21m-380-music-and-technology-contemporary-history-and-aesthetics-fall-2009/4c9f255eb012c3147cd9b2f12d156d2d_MIT21M_380F09_proj_mtech_1.pdf#page=8) and
  [ladder-filter analysis](https://cpb-us-w2.wpmucdn.com/sites.gatech.edu/dist/e/466/files/2016/11/P_061.pdf#page=1) inform the approximations. Board
  layout, temperature and a player's actual hand capacitance can change them.

## Impact and percussion

- [Bars](design/beam.py) include shear, rotary inertia and torsion. Milled
  relief alters bending stiffness. The [resonator](design/bars.py) calculation
  integrates the aperture interaction with signed motion along the bar and
  solves the coupled poles. See [a reduced model](https://www.sciencedirect.com/science/article/pii/S0003682X22004236) and
  [bar and resonator coupling](https://www.sciencedirect.com/science/article/pii/S0022460X22007118). For the vibraphone a rotating
  shutter varies the radiated level while the bar continues to move.
- [Membranes](design/membrane.py) use a circular basis with distributed mass,
  tension and chamber load. An offset patch mixes angular orders. The skin
  view shows only the available ray where symmetry is broken. [Paired
  strokes](design/drums.py) excite distinct skins. See [loaded drums](https://ed.iitm.ac.in/~raman/drums.pdf#page=7),
  [tabla terminology](https://www.ejournal.music.du.ac.in/pdf/2023/Tabla%20and%20Tombak%20-%20Fakhroddin%20Ghaffari.pdf#page=6), [timpani](https://newt.phys.unsw.edu.au/music/people/publications/Fletcher1999a.pdf#page=33) and
  [snare models](https://pubmed.ncbi.nlm.nih.gov/22280714/). The snare rattle and sympathetic
  interactions are reduced models of intermittent contact.
- [Shell modes](design/shell.py) use a solid harmonic expansion on the
  measured meridian of the mesh. [Radiation and loss](design/metals.py)
  weight those modes by shape and angular order. A finite footprint limits
  very short wavelengths. The transition from the initial strike to the
  bright tail of a gong or crash uses an empirical energy envelope. It
  cannot resolve a fully nonlinear shell collision. See [gong behaviour](https://phys.unsw.edu.au/music/people/publications/Leggeetal1989.pdf#page=2)
  and [handbell modes](https://pubs.aip.org/asa/jasa/article/83/S1/S119/647538/Dependence-of-vibrational-modes-of-a-handbell-on).

## Calibration and validation

[Fit surfaces](design/voicing.py) use only eligible observations assigned to
the fit partition. The [cache reader](references/cache.py) verifies the feature
and source digests. Robust, local averages of log energy across effort, pitch
and articulation give a time course, 46 bands and, for supported pitched
sources, up to 72 harmonic levels. A missing value is distinct from silence.
Articulation labels, related instruments and component recordings remain
explicit. A handbell uses handbell observations. A loose jingle, tubular chime
or unclassified bell is a different source. The banjo has a ganjo relative.

[Paired efforts](bench/transfer/effort/README.md) retain both observed
playing strengths when enough pitches were sampled at both levels and a
development replay favours the two-point fit. The neighbourhood still
spans 2.65 semitones and 0.20 in relative effort, expanding when support
is sparse. At playback we interpolate the estimates between effort levels.
Outside that interval the fit uses the nearest level. The physical
excitation still varies with the requested strength. The electric guitar
has separate surfaces for the pickup and the clean amp. Both use the same
strings and pickup geometry. Every omitted pitch removes both paths.

[Response calibration](player/response.mjs) controls the strength and decay
of the simulated components. It cannot change the geometry or supply a
recorded phase. The [residual](player/noise.mjs) uses independent seeded
bandpass excitations. [Phrasing](player/phrasing.mjs) integrates small changes
in effort and pitch once per gesture. Set `expression: 0, vibrato: 0` for a
steady comparison. Set `calibration: 0` for the underlying mechanical model.
The response of a musical family can vary much more than a fit on this
library suggests.

For a [calibrated bar](bench/mallets/README.md), let `p` be the tuned
playing frequency, `f` the band centre and `a` the mallet attack time.
Write `x = clamp(log2(f/p) − 0.5, 0, 1)` and
`b = 0.1 + 0.9 (1 − cos(π x)) / 2`. Multiply the extra fitted noise
amplitude by `b + (1 − b) exp(−t / (9 a))`. At contact the multiplier
is one. Below √2 times the playing frequency it approaches 0.1.
Above 2√2 times the playing frequency it remains one. This empirical
correction only affects the added noise contribution. The solved wave
levels, geometry, intrinsic texture and motion use their original rules.

For [nine pitched models](bench/transfer/residual/README.md), the fit adds less
noise once the contact settles. Let `c` be the interpolated ratio of
estimated harmonic RMS to total RMS, bounded to [0, 1]. Local peak offsets
reduce the weights of uncertain partials. Let `t` be elapsed seconds and
`u = exp(−t / 0.023)`. The fitted residual amplitude gets the additional
factor `u + (1 − u) √(1 − c²)`. This leaves the initial contact at full
strength. A predominantly harmonic response adds little broadband energy
to a sustained note. The native jet, scrape, hammer and string excitation,
phase, modal amplitudes and geometry keep their previous equations.
The time constant is empirical. The comparison includes the controls and
pitches where the earlier player did better.

The [comparison](design/compare.py) renders a preselected control with and
without calibration. It omits unavailable pitches explicitly. It compares
relative level, frequency distribution and onset through 740 ms. A blind
fundamental estimate and a separate search for the strongest peak within
one semitone answer different questions. The latter cannot prove a perceived
pitch. A different tension, material, microphone, playing style, edit or
room in a reference can dominate the difference. Neither comparison is a
claim of perceptual identity or a measurement of a physical twin.
