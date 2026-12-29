"""Rebuild selected licensed probes from verified local WAVs or review a new batch."""
import argparse
import json
import time
from pathlib import Path

from analysis import extract
from synthesis import METHOD, PASSES, fit
from sources import (CALIBRATIONS, LOCK, ROOT, METADATA, TEXTURE_SEEDS, ZENODO, check_credit,
                     check_source, metadata, provenance, read_lock, request, require, retrieve,
                     sha, verify_audio)

# Compare with a stable hand-authored control. Never substitute its model for the source.
CONTROLS = {'nature': 'rain-on-glass', 'animals': 'warbler-call',
            'instruments': 'bronze-bowl', 'voices': 'open-vowel'}


def encode(value):
    return (json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + '\n').encode()


def render(row, raw):
    p = row['provenance']
    verify_audio(p, raw)
    modes, attack, study, analysis = extract(raw)
    calibration = row.get('calibration')
    compensate = row.get('high_band_compensation', False)
    layers = fit(raw, analysis, modes, study['hz'], attack, calibration=calibration,
                 texture_seed=row.get('texture_seed', TEXTURE_SEEDS[0]),
                 high_band_compensation=compensate)
    analysis['synthesis'] = METHOD
    analysis['refinement_passes'] = PASSES
    if calibration:
        analysis['calibration'] = calibration
        analysis['joint_passes'] = CALIBRATIONS[calibration].passes
    if compensate:
        analysis['high_band_compensation'] = True
    settings = dict(family=row['family'], tags=row['tags'], **study)
    graph = {
        'version': '1.2.0', 'kernel': 'sound', 'units': 'mm',
        'nodes': [
            {'id': 'input', 'type': 'drive'},
            {'id': 'contact', 'type': 'excite', 'inputs': {'drive': 'input'}},
            {'id': 'partials', 'type': 'partials', 'params': {'modes': modes}},
            {'id': 'damping', 'type': 'decay', 'inputs': {'modes': 'partials'}, 'params': {'factor': 1}},
            {'id': 'body', 'type': 'resonate', 'inputs': {'excitation': 'contact', 'modes': 'damping'}},
            {'id': 'output', 'type': 'envelope', 'inputs': {'spectrum': 'body'}, 'params': {'attack_ms': attack}},
            *layers,
        ],
        'outputs': {'voice': 'voice'},
        'meta': {'licence': 'MIT', 'notice': (ROOT/'LICENSE').read_text().strip(),
                 'study': settings, 'provenance': provenance(row, analysis)},
    }
    basis = (f"Spectral model from {p['library']} ({p['member']}). "
             f"{len(modes)} peaks from frames {analysis['start_frame']} to {analysis['end_frame']} "
             f"at {analysis['rate_hz']} Hz. The lowest retained peak sets the reference. "
             "Moving oscillators, short transients, noise bands and a shared level contour "
             "approximate the excerpt independently. The reference need not be a musical pitch.")
    project = dict(contract='sound.complex.v1', slug=row['slug'], version='0.2.2' if calibration else '0.2.1',
                   name=row['name'],
                   licence='MIT', basis=basis, graph_file='sound.graph.json')
    return {'project.json': encode(project), 'sound.graph.json': encode(graph),
            'docs/README.md': notes(row, graph).encode()}


def notes(row, graph):
    p, study = row['provenance'], graph['meta']['study']
    a = graph['meta']['provenance']['analysis']
    peer = CONTROLS[row['family']]
    ref = json.loads((ROOT/peer/'project.json').read_text())['name']
    control = json.loads((ROOT/peer/'sound.graph.json').read_text())['meta']['study']['noise']
    modes = graph['nodes'][2]['params']['modes']
    loud = max(modes, key=lambda m: m['gain'])
    hz = study['hz']
    peak = round(hz*loud['ratio'], 2)
    noise = round(study['noise']*100, 1)
    compare = round(control*100, 1)
    extra = ('FSD50K v1.0 · Eduardo Fonseca, Xavier Favory, Jordi Pons, Frederic Font and Xavier Serra.\n'
             'Selected and relabelled for spectral analysis. [Dataset](https://doi.org/10.5281/zenodo.4060432) · '
             '[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).'
             if p['library'] == 'FSD50K' else
             '[VSCO 2 Community Edition](https://versilian-studios.com/vsco-community/). '
             'Sample editing by Elan Hickler / Soundemote.')
    return f"""# {row['name']['en']} / {row['name']['es']}

[Open in Vibes](https://vibes-lab.madfam.io/#{row['slug']}) · [Graph](../sound.graph.json) · [Manifest](../project.json)

The model starts at {hz} Hz. The strongest of its {len(modes)} modes is near {peak} Hz
and takes an estimated {loud['t60_s']} s to fall 60 dB. Try [{ref['en']}](../../{peer}/docs/README.md)
at the same frequency. The compact probe estimates {noise}% noise here and
{compare}% in the comparison. The full graph generates moving tones, transients
and noise across 48 bands, following the dynamics of the excerpt.

El modelo comienza en {hz} Hz. El modo de mayor amplitud está cerca de {peak} Hz
y tarda aproximadamente {loud['t60_s']} s en caer 60 dB. Prueba [{ref['es']}](../../{peer}/docs/README.md)
a la misma frecuencia. Compara el ruido estimado por la sonda de este modelo
({noise}%) con el del otro ({compare}%). El grafo completo genera tonos variables,
transitorios y ruido en 48 bandas con la dinámica del fragmento.

## Source / Origen

[{p['library']} · {p['id']}]({p['url']}) by {p['creator']} · [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/)

{extra}

Analysis uses frames [{a['start_frame']}, {a['end_frame']}) at {a['rate_hz']} Hz.
The [method](../../docs/importer/README.md) produces a simulation from a short excerpt.
La simulación resume un fragmento del audio original. No contiene la grabación.

WAV SHA-256 `{p['sha256']}`

[MIT graph](../../LICENSE) · [Attribution and source terms](../../NOTICE.md)
"""


def cached_audio(row, cache, index, fetch):
    p = row['provenance']
    check_credit(p, index)
    path = cache/row['slug'].split('-')[0]/(row['slug']+'.wav')
    if fetch and not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(retrieve(row, index))
        time.sleep(.6)
    return path.read_bytes()


def directory(rows):
    lines = ['# Recording-based models', '',
             'Open a study for its two listening examples, source credit and licence. '
             'Every preview is a synthesis. [Analysis method](importer/README.md).', '']
    for family in ('instruments', 'nature', 'animals', 'voices'):
        members = sorted((r for r in rows if r['family'] == family), key=lambda r: r['name']['en'])
        lines.extend([f"## {family.title()} ({len(members)})", '',
                      '| Study | Estudio | Source |', '| --- | --- | --- |'])
        for row in members:
            slug, names, p = row['slug'], row['name'], row['provenance']
            lines.append(f"| [{names['en']}](../{slug}/docs/README.md) | {names['es']} | "
                         f"[{p['library']}]({p['url']}) |")
        lines.append('')
    return '\n'.join(lines)


def build(args):
    cache = args.cache.resolve()
    require(not cache.is_relative_to(ROOT), 'use a cache outside the repository')
    if args.candidates:
        require(not args.slug and not args.fetch, 'candidates must be a reviewed local batch')
        files = [p for d in ('fsd', 'vsco') for p in (cache/d).glob(d+'-*.json')]
        rows = [json.loads(path.read_bytes()) for path in sorted(files)]
        require(rows, 'empty batch')
    else:
        lock = read_lock()
        rows = [lock[s] for s in args.slug] if args.slug else list(lock.values())
    if any(r['provenance']['library'] == 'FSD50K' for r in rows):
        archive = cache/'metadata.zip'
        if args.fetch and not archive.exists():
            cache.mkdir(parents=True, exist_ok=True)
            data = request(ZENODO+'FSD50K.metadata.zip/content', 7000000)
            require(sha(data) == METADATA, 'metadata digest')
            archive.write_bytes(data)
        index = metadata(archive)
    else:
        index = {}
    seen, rendered = set(), {}
    for row in rows:
        check_source(row)
        slug, digest = row['slug'], row['provenance']['sha256']
        require(digest not in seen and slug not in rendered, f'duplicate WAV or slug: {slug}')
        seen.add(digest)
        try:
            data = cached_audio(row, cache, index, args.fetch)
            files = render(row, data)
        except Exception as e:
            raise ValueError(f'{slug}: {e}') from e
        checksum = sha(files['sound.graph.json'])
        if args.candidates:
            row['graph_sha256'] = checksum
        else:
            require(row['graph_sha256'] == checksum, f'graph mismatch: {slug}')
        rendered[slug] = files
    # Validate the complete batch before writing. Originals are never import targets.
    for slug, files in rendered.items():
        folder = ROOT/slug
        require(not folder.is_symlink() and not (folder/'docs').is_symlink(), slug)
        for name, data in files.items():
            file = folder/name
            require(not file.is_symlink(), slug)
            if file.exists():
                require(file.read_bytes() == data, f'change needs review: {file}')
            elif not args.write:
                require(args.candidates, f'file missing: {file}')
    if args.write:
        if args.candidates and LOCK.exists():
            old = read_lock()
            require(all(old[s] == r for r in rows if (s := r['slug']) in old)
                    and old.keys() <= rendered.keys(), 'refusing to replace or drop an existing study')
        for slug, files in rendered.items():
            (ROOT/slug/'docs').mkdir(parents=True, exist_ok=True)
            for name, data in files.items():
                file = ROOT/slug/name
                if not file.exists():
                    file.write_bytes(data)
        if args.candidates:
            LOCK.write_text(''.join(json.dumps(r, ensure_ascii=False, sort_keys=True)+'\n'
                                     for r in sorted(rows, key=lambda r:r['slug'])), encoding='utf-8')
            (ROOT/'docs/CATALOGUE.md').write_text(directory(rows), encoding='utf-8')
    if not args.candidates and not args.slug:
        require((ROOT/'docs/CATALOGUE.md').read_text() == directory(rows), 'stale directory')
    print(f"{len(rendered)} sources checked, {'written' if args.write else 'no changes'}")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path, required=True)
    parser.add_argument('--slug', action='append', help='replay just this source, repeatable')
    parser.add_argument('--fetch', action='store_true', help='retrieve missing locked inputs only')
    parser.add_argument('--write', action='store_true', help='also create missing files')
    parser.add_argument('--candidates', action='store_true', help='admit a reviewed local batch')
    build(parser.parse_args())
