"""Bind only installed furniture voices to the identical current source package."""
import hashlib
import json
from pathlib import Path

from official_apk import ROOT
from official_bundle_reader import OfficialBundleReader


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bind():
    historical_path = ROOT / 'assets/reference/home-furniture-unlock-story-audio-source-manifest.json'
    historical_raw = historical_path.read_bytes()
    historical = json.loads(historical_raw)
    pending, prior, outputs = {}, {}, []
    with OfficialBundleReader() as reader:
        source = reader.source
        package = reader.read('WwiseBnk', historical['package']['name'])
        if sha(package.data) != historical['package']['sha256']:
            raise ValueError('Changed furniture voice package requires migration')
        for row in historical['outputs']:
            path = ROOT / row['path']
            raw = path.read_bytes()
            prior[path] = sha(raw)
            if path.suffix == '.json':
                old = ('"manifest": "' + historical['manifest'] + '"').encode()
                new = ('"manifest": "' + source.version + '"').encode()
                normalized = raw.replace(b'\r\n', b'\n')
                restored = normalized.replace(new, old)
                if sha(restored) != row['sha256'] or restored.count(old) != 1:
                    raise ValueError('Furniture voice configuration changed')
                raw = normalized.replace(old, new)
                if sha(raw) != prior[path]:
                    pending[path] = raw
            elif sha(raw) != row['sha256']:
                raise ValueError('Furniture voice output changed: ' + row['path'])
            outputs.append(dict(path=row['path'], sha256=sha(raw)))
            meta = Path(str(path) + '.meta')
            metadata = meta.read_bytes()
            if sha(metadata) != row['meta_sha256'] and sha(metadata.replace(b'\r\n', b'\n')) != row['meta_sha256']:
                raise ValueError('Furniture voice importer changed: ' + row['path'])
            prior[meta] = sha(metadata)
            outputs.append(dict(path=row['path'] + '.meta', sha256=sha(metadata)))
        proof = dict(manifest=source.version, apk_sha256=source.apk_sha256,
            generator=dict(path=Path(__file__).resolve().relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())),
            conversion=dict(path=historical_path.relative_to(ROOT).as_posix(), sha256=sha(historical_raw)),
            package=dict(name=historical['package']['name'], sha256=sha(package.data), source=dict(package.provenance)),
            outputs=outputs, format_comparison=dict(source_package_byte_identical=True,
                audio_and_importer_bytes_preserved=True),
            operation='Existing furniture story voices only. Identical current source package reuses '
                'historical PCM conversions; only the audio catalog manifest changes. '
                'Story definitions and UI retain their separate source provenance.')
    if sha(historical_path.read_bytes()) != sha(historical_raw):
        raise ValueError('Furniture conversion receipt changed during binding')
    for path, expected in prior.items():
        if sha(path.read_bytes()) != expected:
            raise ValueError('Furniture audio changed during binding: ' + str(path))
    for path, raw in pending.items():
        path.write_bytes(raw)
    target = ROOT / 'assets/reference/current-furniture-story-audio-source-manifest.json'
    target.write_bytes((json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print('Bound', len(historical['entries']), 'existing furniture voice clips.')


if __name__ == '__main__':
    bind()
