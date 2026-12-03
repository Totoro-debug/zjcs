"""Prepare stable building identities, then install only after complete rollback copies."""
import hashlib
import json
from pathlib import Path
import re
import shutil

from home_native_assets import install_staged_assets
from official_apk import ROOT
from official_source import OfficialSource


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def guid(raw):
    match = re.search(rb'(?m)^guid: ([0-9a-f]{32})\r?$', raw)
    if not match:
        raise ValueError('Native building importer GUID is missing')
    return match[1].decode()


def remap(value, mapping):
    if isinstance(value, dict):
        return {key: mapping.get(item, item) if key == 'guid' and isinstance(item, str)
                else remap(item, mapping) for key, item in value.items()}
    if isinstance(value, list):
        return [remap(item, mapping) for item in value]
    return value


def previous_outputs(previous, source, receipts):
    expected = dict(previous['outputs'])
    inputs = {}
    for receipt in receipts:
        raw = receipt.read_bytes()
        proof = json.loads(raw)
        if proof.get('manifest') != source.version or proof.get('apk_sha256') != source.apk_sha256:
            raise ValueError('Building dependency receipt belongs to another official source: ' + str(receipt))
        used = False
        for row in proof['outputs']:
            name = row['path']
            if name not in expected or row['sha256'] == expected[name]:
                continue
            if row.get('previous_sha256') != expected[name]:
                raise ValueError('Building dependency receipt does not continue the installed output: ' + name)
            if sha((ROOT / name).read_bytes()) != row['sha256']:
                raise ValueError('Current building dependency changed: ' + name)
            if row.get('meta_sha256') and sha((ROOT / (name + '.meta')).read_bytes()) != row['meta_sha256']:
                raise ValueError('Current building dependency importer changed: ' + name)
            expected[name] = row['sha256']
            used = True
        if used:
            inputs[receipt.relative_to(ROOT).as_posix()] = sha(raw)
    return expected, inputs


def prepare_replacement(work, *, destination, receipt, stage_name, label, dependency_receipts=()):
    work = work.absolute()
    if work.parent != (ROOT / 'output/validation').resolve() or work.is_symlink() or work.is_junction():
        raise ValueError('Use an owned repository validation workspace')
    marker = json.loads((work / '.zjcs-validation.json').read_text('utf-8-sig'))
    if marker.get('format') != 1 or Path(marker.get('repository', '')).resolve() != ROOT:
        raise ValueError('Validation workspace belongs to another repository')
    staged = json.loads((work / stage_name).read_bytes())
    source = OfficialSource()
    if staged['manifest'] != source.version or staged['apk_sha256'] != source.apk_sha256:
        raise ValueError('Use the selected building source')
    previous_raw = receipt.read_bytes()
    if sha(previous_raw) != staged['previous_receipt']['sha256']:
        raise ValueError('Installed building receipt changed after staging')
    previous = json.loads(previous_raw)
    installed_outputs, dependency_inputs = previous_outputs(previous, source, dependency_receipts)
    for relative, expected in installed_outputs.items():
        if sha((ROOT / relative).read_bytes()) != expected:
            raise ValueError('Preserve a changed building output: ' + relative)
    for relative, expected in staged['inputs'].items():
        if sha((ROOT / relative).read_bytes()) != expected:
            raise ValueError('A selected native building input changed: ' + relative)
    folder = ROOT / staged['staged_folder']
    mapped = work / ('stable-' + label.lower() + '-assets')
    mapping, old_metas = {}, {}
    for relative, expected in staged['outputs'].items():
        raw = (folder / relative).read_bytes()
        if sha(raw) != expected:
            raise ValueError('Staged building output changed: ' + relative)
        target = destination / relative
        if relative.endswith('.meta') and target.is_file():
            old = target.read_bytes()
            token, stable = guid(raw), guid(old)
            if token in mapping and mapping[token] != stable:
                raise ValueError('Conflicting installed building identities: ' + relative)
            mapping[token] = stable
            old_metas[relative] = old
    outputs = {}
    for relative in staged['outputs']:
        raw = (folder / relative).read_bytes()
        if relative in old_metas:
            raw = old_metas[relative]
        elif raw.startswith(b'%YAML') or relative.endswith('.meta'):
            raw = re.sub(rb'guid: ([a-f0-9]{32})',
                lambda match: ('guid: ' + mapping.get(match[1].decode(), match[1].decode())).encode(), raw)
        path = mapped / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        target = destination / relative
        if target.exists() and target.read_bytes() != raw and sha(target.read_bytes()) != installed_outputs.get(target.relative_to(ROOT).as_posix()):
            raise ValueError('Preserve an unowned building replacement: ' + relative)
        outputs[relative] = sha(raw)
    return dict(work=work, destination=destination, receipt=receipt, previous_raw=previous_raw,
        previous=previous, installed_outputs=installed_outputs, dependency_inputs=dependency_inputs,
        staged=staged, mapped=mapped, mapping=mapping, outputs=outputs, label=label)


def install_replacement(plan, *, generator):
    work, previous, staged = plan['work'], plan['previous'], plan['staged']
    receipt = plan['receipt']
    if receipt.read_bytes() != plan['previous_raw']:
        raise ValueError('Installed building receipt changed before replacement')
    dependency_inputs = plan.get('dependency_inputs', {})
    for relative, expected in dependency_inputs.items():
        if sha((ROOT / relative).read_bytes()) != expected:
            raise ValueError('Building dependency receipt changed before replacement: ' + relative)
    installed_outputs = plan.get('installed_outputs', previous['outputs'])
    snapshots = []
    # A hash receipt alone is not a backup. Complete and verify every byte copy
    # before install_staged_assets can write a runtime asset.
    for relative, expected in {**installed_outputs,
            receipt.relative_to(ROOT).as_posix(): sha(plan['previous_raw'])}.items():
        path = ROOT / relative
        backup = work / 'previous-assets' / relative
        if sha(path.read_bytes()) != expected:
            raise ValueError('Previous building changed before backup: ' + relative)
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, backup)
        if sha(backup.read_bytes()) != expected or sha(path.read_bytes()) != expected:
            raise ValueError('Building rollback copy failed: ' + relative)
        snapshots.append(dict(path=relative, sha256=expected))
    installed = install_staged_assets(work, plan['mapped'], plan['outputs'], plan['destination'],
        'native-' + plan['label'].lower() + '-building', previous_outputs=installed_outputs)
    prefabs = remap(staged['prefabs'], plan['mapping'])
    result = dict(manifest=staged['manifest'], inputs={**staged['inputs'], **dependency_inputs},
        selection=staged['selections'][prefabs[0]['name']], selections=staged['selections'],
        recovery=staged['recovery'], native_scripts=staged['native_scripts'],
        resources=remap(staged['resources'], plan['mapping']), audio=staged['audio'],
        prefab=prefabs[0]['pointer'], prefabs=prefabs, outputs=installed,
        scope='All original ' + plan['label'] + ' building skins and exact dependencies from the selected source.',
        replacement=dict(previous_receipt=snapshots[-1], previous_outputs=snapshots[:-1],
            guid_rewrites=plan['mapping'], generator_sha256=sha(generator.read_bytes()),
            shared_generator_sha256=sha(Path(__file__).read_bytes()),
            staged_generator_sha256=staged['generator_sha256']),
        retained_previous_outputs={path: digest for path, digest in installed_outputs.items() if path not in installed})
    receipt.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('Installed selected building:', len(prefabs), 'skins;', len(installed), 'files', flush=True)
    return result
