"""Check every source-to-graph binding offline, including the pinned licence texts."""
import json
from collections import Counter

from sources import CALIBRATIONS, LICENCES, ROOT, TEXTURE_SEEDS, provenance, read_lock, require, sha


def check():
    rows = read_lock()
    for name, digest in LICENCES.items():
        require(sha((ROOT/'docs/licences'/name).read_bytes()) == digest, name)
    observed = Counter()
    for file in ROOT.glob('*/sound.graph.json'):
        slug = file.parent.name
        graph = json.loads(file.read_bytes())
        p = graph['meta'].get('provenance')
        if not p:
            require(slug not in rows and not slug.startswith(('fsd-', 'vsco-')), slug)
            continue
        row = rows[slug]
        require(sha(file.read_bytes()) == row['graph_sha256'], 'graph digest ' + slug)
        require(p == provenance(row, p['analysis']), 'unverified origin ' + slug)
        a = p['analysis']
        require(a['method'] == 'modal-sketch-v1' and
                0 <= a['start_frame'] < a['end_frame'] <= a['source_frames'] and
                a['end_frame']-a['start_frame'] <= 4*a['rate_hz'], slug)
        require(a['peak_bins'] == sorted(set(a['peak_bins'])), slug)
        require(len(graph['nodes'][2]['params']['modes']) == len(a['peak_bins']), slug)
        require(a.get('synthesis') == 'sinusoidal-noise-v1' and a.get('refinement_passes') == 7
                and a['rate_hz'] == 44100, slug)
        require([n['type'] for n in graph['nodes']] == [
            'drive', 'excite', 'partials', 'decay', 'resonate', 'envelope',
            'sinusoids', 'sinusoids', 'transients', 'noise_bands', 'contour', 'resynthesize',
        ], slug)
        motion = graph['nodes'][-2]['params']
        require(graph['nodes'][-3]['params']['seed'] == row.get('texture_seed', TEXTURE_SEEDS[0]),
                'noise realization ' + slug)
        require(motion['samples'] == a['end_frame']-a['start_frame']
                and motion['channels'] == a['channels'], slug)
        study = graph['meta']['study']
        project = json.loads((file.parent/'project.json').read_bytes())
        joint = 'calibration' in row
        passes = CALIBRATIONS[row['calibration']].passes if joint else None
        require(a.get('calibration') == row.get('calibration') and a.get('joint_passes') == passes,
                slug)
        require(a.get('high_band_compensation') is row.get('high_band_compensation'), slug)
        require(project['version'] == ('0.2.2' if joint else '0.2.1') and graph['outputs'] == {'voice': 'voice'}
                and graph['nodes'][-1]['params']['reference_hz'] == study['hz'], slug)
        require(row['name'] == project['name'] and row['family'] == study['family']
                and row['tags'] == study['tags'], slug)
        require(project['licence'] == graph['meta']['licence'] == 'MIT', slug)
        notes = (file.parent/'docs/README.md').read_text()
        require(all(p[key] in notes for key in ('sha256', 'url', 'creator')), slug)
        observed[p['library']] += 1
    require(sum(observed.values()) == len(rows), 'missing or untracked source-backed graphs')
    for path in ROOT.rglob('*'):
        if '.git' not in path.parts:
            require(path.suffix.lower() not in {'.wav', '.ogg', '.mp3', '.flac', '.aif', '.aiff', '.m4a'},
                    'recordings stay outside the commons')
    print(f'{len(rows)} locked CC0 sources: {dict(observed)}')


if __name__ == '__main__':
    check()
