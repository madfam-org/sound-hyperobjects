# Contributing a sound study

Read the [authoring guide](README.md#author-a-cartridge) and
[governance](GOVERNANCE.md). Provide original parameters with a stated basis,
English and Spanish names and a numerical example in the cartridge's docs.
A graph declares one voice and uses literal parameters only.
For a recording-based study follow the [import guide](docs/importer/README.md),
include licence evidence and a source-lock entry, and keep all audio outside
the checkout. Run `python docs/importer/audit.py` before submitting.
Use the pinned public validator in CI. Run `ho-sound check .` and
`graph-census . --list --gate graph-waiting.json` before review.

For an instrument, start with the [physical modelling guide](docs/instruments/README.md).
Link its geometry to an exact public revision. Supply a clean export, retain
the geometry licences and mark the build's measurement status. Exercise all
ports and compare their spatial fields before publishing. From `docs/instruments`,
run `python -m design.index` to list new models, then `python -m design.audit`.
A calibrated graph must match the reviewed fit partition and identify every
source. Keep evaluation recordings apart from fitting.

Boundary — [public repository policy](docs/PUBLIC_REPO_BOUNDARY.md).
