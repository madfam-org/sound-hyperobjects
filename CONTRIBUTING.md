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

Boundary — [public repository policy](docs/PUBLIC_REPO_BOUNDARY.md).
