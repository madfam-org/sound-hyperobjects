"""Offline provenance gates and opt-in retrieval of individual CC0 audio files."""
import hashlib
import json
import re
import struct
import subprocess
import zipfile
import zlib
from pathlib import Path
from typing import NamedTuple
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[2]
LOCK = ROOT / 'docs/sources.jsonl'
VSCO = '52ceb8232052f43e60090dbdccc6eff7d0252ac2'
GITHUB = 'sgossner/VSCO-2-CE'
ZENODO = 'https://zenodo.org/api/records/4060432/files/'
METADATA = '9a738e032546f9a2c6e3d04566928d04a65fb79b422cc9d78bb781723537bd19'
CC0 = 'https://creativecommons.org/publicdomain/zero/1.0/'
CCBY = 'https://creativecommons.org/licenses/by/4.0/'
CREDITS = 'Eduardo Fonseca, Xavier Favory, Jordi Pons, Frederic Font and Xavier Serra'
VSCO_CREDIT = 'Versilian Studios / Sam Gossner, Ivy Audio / Simon Dalzell'
# A small, shared set of noise realizations. A review can select one without
# changing the measured band powers, coherence, or any oscillator.
TEXTURE_SEEDS = (9374, 18043, 28127, 41047, 63521)


class Calibration(NamedTuple):
    """Importer settings for reproducing a reviewed graph from its source lock."""
    pursuit: bool
    short_floor: float
    passes: int
    momentum: float


CALIBRATIONS = {
    'joint-v1': Calibration(False, .4, 18, .70),
    'pursuit-v1': Calibration(True, .4, 18, .70),
    'joint-v2': Calibration(False, .2, 38, .82),
    'pursuit-v2': Calibration(True, .2, 38, .82),
}
LICENCES = {
    'CC0-1.0.txt': '36ffd9dc085d529a7e60e1276d73ae5a030b020313e6c5408593a6ae2af39673',
    'CC-BY-4.0.txt': 'd557539df68e771cc1eedcc91d13f70fca930e508d11eedcafa4b15db49e3744',
    'FSD50K-LICENSE-DATASET.txt': 'ebee1f320405cc09abfcc3c77e14fbc3adb9734d53f2ef5274d35eddcbb476f1',
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_source(row):
    if 'calibration' in row:
        require(isinstance(row['calibration'], str) and row['calibration'] in CALIBRATIONS,
                'unknown calibration')
    if 'texture_seed' in row:
        require('calibration' in row and type(row['texture_seed']) is int
                and row['texture_seed'] in TEXTURE_SEEDS[1:], 'unknown texture seed')
    if 'high_band_compensation' in row:
        require('calibration' in row and row['high_band_compensation'] is True,
                'unknown high band compensation')
    p, slug = row['provenance'], row['slug']
    require(re.fullmatch('[a-z][a-z0-9]*(-[a-z0-9]+)*', slug) and len(slug) <= 80, 'slug')
    require(p['licence'] == 'CC0-1.0' and re.fullmatch('[a-f0-9]{64}', p['sha256']), slug)
    require(p['creator'].strip() and row['name']['en'] and row['name']['es'], slug)
    common = {'id', 'creator', 'revision', 'licence', 'url', 'sha256', 'member', 'library'}
    if p['library'] == 'VSCO 2 CE':
        require(set(p) == common and p['revision'] == VSCO and slug.startswith('vsco-'), slug)
        require(p['creator'] == VSCO_CREDIT and row['family'] == 'instruments', slug)
        require(re.fullmatch('[a-f0-9]{40}', p['id']), slug)
        require(p['member'].endswith('.wav') and '..' not in p['member'].split('/'), slug)
        require(p['url'] == f'https://github.com/{GITHUB}/blob/{VSCO}/' + quote(p['member']), slug)
    elif p['library'] == 'FSD50K':
        require(set(p) == common | {'part', 'offset', 'compressed_size'}, slug)
        require(p['revision'] == '4060432' and re.fullmatch('[0-9]+', p['id']), slug)
        require(slug.startswith('fsd-') and slug.endswith('-' + p['id']), slug)
        require(row['family'] in ('nature', 'animals', 'voices'), slug)
        require(re.fullmatch(r'[a-zA-Z0-9_.-]+', p['creator']), slug)
        require(p['url'] == f"https://freesound.org/people/{p['creator']}/sounds/{p['id']}/", slug)
        m = re.fullmatch(r'FSD50K\.(dev|eval)_audio\.(?:zip|z0[1-5])', p['part'])
        require(m and p['member'] == f"FSD50K.{m[1]}_audio/{p['id']}.wav", slug)
        require(type(p['offset']) is int and 0 <= p['offset'] < 3221225472, slug)
        require(type(p['compressed_size']) is int and 0 < p['compressed_size'] <= 5000000, slug)
    else:
        raise ValueError('unknown source ' + slug)


def provenance(row, analysis):
    p = row['provenance']
    # Candidate metadata and sorted JSONL have different key orders. Both must
    # emit the same bytes for the graph digest.
    fields = ('library', 'id', 'creator', 'licence', 'url', 'revision', 'member', 'sha256')
    if p['library'] == 'FSD50K':
        fields += ('part', 'offset', 'compressed_size')
    result = {key: p[key] for key in fields}
    result.update(licence_url=CC0, analysis=analysis)
    if p['library'] == 'FSD50K':
        result.update(licence_evidence=ZENODO+'FSD50K.metadata.zip/content',
                      metadata_sha256=METADATA,
                      dataset={'title': 'FSD50K v1.0', 'creator': CREDITS,
                               'source': 'https://doi.org/10.5281/zenodo.4060432',
                               'licence': 'CC-BY-4.0', 'licence_url': CCBY,
                               'changes': 'Selected clips, grouped and translated labels, extracted spectral parameters.'})
    else:
        result.update(licence_evidence=f'https://github.com/{GITHUB}/blob/{VSCO}/LICENSE',
                      credits='Sample editing by Elan Hickler / Soundemote',
                      homepage='https://versilian-studios.com/vsco-community/')
    return result


def read_lock():
    rows = {}
    digests = set()
    for line in LOCK.read_text(encoding='utf-8').splitlines():
        row = json.loads(line)
        check_source(row)
        digest = row['provenance']['sha256']
        require(row['slug'] not in rows and digest not in digests, 'duplicate study or WAV')
        rows[row['slug']] = row
        digests.add(digest)
    require(rows and list(rows) == sorted(rows), 'source lock must be sorted')
    return rows


def metadata(archive):
    require(sha(archive.read_bytes()) == METADATA, 'FSD50K metadata digest')
    with zipfile.ZipFile(archive) as z:
        return {s: json.loads(z.read(f'FSD50K.metadata/{s}_clips_info_FSD50K.json'))
                for s in ['dev', 'eval']}


def check_credit(p, index):
    if p['library'] == 'FSD50K':
        entry = index[p['part'].split('.')[1].split('_')[0]][p['id']]
        require(entry['license'] in (CC0, CC0.replace('https:', 'http:'))
                and entry['uploader'] == p['creator'], 'clip rights or uploader mismatch')


def verify_audio(p, data):
    require(sha(data) == p['sha256'], 'unexpected source bytes')
    if p['library'] == 'VSCO 2 CE':
        blob = b'blob %d\0' % len(data) + data
        require(hashlib.sha1(blob, usedforsecurity=False).hexdigest() == p['id'], 'Git blob mismatch')


def request(url, limit, start=None):
    cmd = ['curl', '--fail', '--silent', '--show-error', '--location', '--proto', '=https',
           '--max-time', '60', '--max-filesize', str(limit),
           '--user-agent', 'Vibes/1.0 (https://github.com/madfam-org/sound-hyperobjects)']
    if start is not None:
        cmd += ['--range', f'{start}-{start+limit-1}']
    return subprocess.check_output(cmd+[url])


def retrieve(row, index):
    check_source(row)
    p = row['provenance']
    check_credit(p, index)
    if p['library'] == 'VSCO 2 CE':
        url = f'https://raw.githubusercontent.com/{GITHUB}/{VSCO}/' + quote(p['member'])
        data = request(url, 16000000)
    else:
        # Read one reviewed member, never a whole multipart collection.
        size = 30 + len(p['member']) + 28 + p['compressed_size']
        block = request(ZENODO + p['part'] + '/content', size, p['offset'])
        sig, _, flags, method, _, _, crc, clen, ulen, name, extra = struct.unpack_from('<4s5H3I2H', block)
        require(len(block) == size and sig == b'PK\x03\x04' and not flags and method == 8,
                'unexpected archive header')
        require(block[30:30+name].decode() == p['member'] and extra == 28, 'unexpected sound ID')
        require(clen == p['compressed_size'] and ulen <= 8000000, 'invalid member size')
        dec = zlib.decompressobj(-15)
        data = dec.decompress(block[30+name+extra:], ulen+1)
        require(dec.eof and len(data) == ulen and zlib.crc32(data) == crc, 'incomplete audio')
    verify_audio(p, data)
    return data
