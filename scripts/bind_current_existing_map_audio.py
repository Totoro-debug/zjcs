"""Bind installed map audio whose complete source packages are byte-identical.

This deliberately refuses changed packages. It neither selects new clips nor
re-encodes existing audio, and leaves historical conversion receipts intact.
"""
import hashlib
import json
import subprocess
from pathlib import Path

from official_apk import ROOT
from official_bundle_reader import OfficialBundleReader


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bind():
    receipt_path = ROOT / 'assets/reference/official-map/current-existing-map-audio-source-manifest.json'
    modules = []
    packages = {}
    outputs = {}
    pending = {}
    with OfficialBundleReader() as reader:
        source = reader.source
        for map_id in (11, 12, 14):
            for kind in ('dialogue-audio', 'audio', *('playable-audio',) * (map_id == 14)):
                path = ROOT / f'assets/reference/official-map/map{map_id}-{kind}-source-manifest.json'
                raw = path.read_bytes()
                historical = json.loads(raw)
                inputs = historical['inputs']
                selected = inputs.get('packages', {}) if isinstance(inputs, dict) else {}
                if isinstance(inputs, dict) and 'package' in inputs:
                    selected = {inputs['package']['name']: inputs['package']}
                if kind == 'playable-audio':
                    # The historical media search visited unrelated packages.
                    # Bind only packages actually used by installed events/media.
                    names = {media['package'] for event in historical['events']
                             for action in event['actions'] for media in action.get('media', [])}
                    for event in historical['events']:
                        for bank in event['banks']:
                            matches = [name for name in historical['packages']
                                       if name.endswith('_' + bank.lower() + '_pck.rawfile')]
                            if len(matches) != 1:
                                raise ValueError('Ambiguous installed playable bank: ' + bank)
                            names.update(matches)
                    selected = {name: historical['packages'][name] for name in sorted(names)}
                if not selected:
                    raise ValueError('Missing historical audio package identities: ' + str(path))
                for name, old in selected.items():
                    if name not in packages:
                        current = reader.read('WwiseBnk', name)
                        packages[name] = dict(sha256=sha(current.data), bytes=len(current.data),
                                              source=dict(current.provenance))
                    if packages[name]['sha256'] != old['sha256']:
                        raise ValueError('Changed source package requires a separate migration: ' + name)
                module_outputs = []
                for row in historical['outputs']:
                    target = ROOT / row['path']
                    content = target.read_bytes()
                    installed_before = sha(content)
                    historical_match = installed_before == row['sha256'] or (
                        target.suffix in ('.json', '.meta')
                        and sha(content.replace(b'\r\n', b'\n')) == row['sha256'])
                    if target.suffix == '.json':
                        config = json.loads(content)
                        if config['manifest'] not in (historical['manifest'], source.version):
                            raise ValueError('Unexpected installed audio config version: ' + row['path'])
                        old_token = ('"manifest": "' + historical['manifest'] + '"').encode()
                        new_token = ('"manifest": "' + source.version + '"').encode()
                        if config['manifest'] == source.version and (
                                content.count(new_token) != 1 or
                                sha(content.replace(new_token, old_token).replace(b'\r\n', b'\n')) != row['sha256']):
                            raise ValueError('Changed current audio config: ' + row['path'])
                        tracked = subprocess.run(['git', 'show', 'HEAD:' + row['path']],
                            cwd=ROOT, check=True, capture_output=True).stdout
                        if tracked.replace(b'\r\n', b'\n') == content.replace(b'\r\n', b'\n'):
                            content = tracked
                        if config['manifest'] != source.version:
                            if not historical_match or content.count(old_token) != 1:
                                raise ValueError('Changed audio config: ' + row['path'])
                            pending[target] = content.replace(old_token, new_token)
                            content = pending[target]
                        elif tracked.replace(old_token, new_token).replace(b'\r\n', b'\n') == content.replace(b'\r\n', b'\n'):
                            content = tracked.replace(old_token, new_token)
                            if sha(content) != installed_before:
                                pending[target] = content
                    elif not historical_match:
                        raise ValueError('Changed installed conversion output: ' + row['path'])
                    output = dict(path=row['path'], sha256=sha(content),
                                  historical_sha256=row['sha256'], installed_before_sha256=installed_before)
                    if row['path'] in outputs and outputs[row['path']] != output:
                        raise ValueError('Conflicting audio output identity')
                    outputs[row['path']] = output
                    module_outputs.append(row['path'])
                modules.append(dict(map_class_id=map_id, kind=kind,
                    conversion=dict(path=path.relative_to(ROOT).as_posix(), sha256=sha(raw)),
                    packages=sorted(selected), outputs=module_outputs))
        proof = dict(manifest=source.version, apk_sha256=source.apk_sha256,
            generator=dict(path=Path(__file__).resolve().relative_to(ROOT).as_posix(),
                           sha256=sha(Path(__file__).read_bytes())),
            packages=packages, modules=modules, outputs=list(outputs.values()),
            format_comparison=dict(source_packages_byte_identical=True,
                installed_audio_and_importer_bytes_preserved=True,
                configuration_change='Only the manifest value; existing keys and clip bindings retained.'),
            operation='Reuse existing verified conversions of identical current Wwise packages. '
                'No unbound media converted; no audio re-encoding or format change. '
                'Historical gameplay, routing and code receipts retain their own source versions.')
    # Recheck every dependency before the first write to protect shared work.
    for module in modules:
        dependency = module['conversion']
        if sha((ROOT / dependency['path']).read_bytes()) != dependency['sha256']:
            raise ValueError('Historical receipt changed during binding')
    for row in outputs.values():
        target = ROOT / row['path']
        expected = row['installed_before_sha256']
        if sha(target.read_bytes()) != expected:
            raise ValueError('Installed output changed during binding: ' + row['path'])
    for target, raw in pending.items():
        target.write_bytes(raw)
    receipt_path.write_bytes((json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print('Bound', sum(Path(p).suffix in ('.wav', '.ogg') for p in outputs),
          'existing clips;', len(pending), 'configuration updates;', len(packages), 'identical current packages.')


if __name__ == '__main__':
    bind()
