"""Write and install explicitly bound home-native resource closures."""
import hashlib
from pathlib import Path
import re
import subprocess

import yaml
from UnityPy.enums import ClassIDType

from official_apk import ROOT
from prepare_partner_card_native import Dumper, guid, sha


def write_staged_assets(queue, folder):
    outputs = {}
    for target, target_guid, data in queue:
        path = folder/target
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(data, dict):
            text = '%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n'
            for file_id, content in data.items():
                kind, = content
                text += '--- !u!'+str(int(ClassIDType[kind]))+' &'+str(file_id)+'\n'
                text += yaml.dump(content,Dumper=Dumper,sort_keys=False,allow_unicode=True,width=1000000)
            raw = text.encode('utf8')
        else:
            raw = data
        path.write_bytes(raw)
        importer = ('PrefabImporter' if path.suffix == '.prefab' else 'ShaderImporter' if path.suffix == '.shader'
                    else 'TextScriptImporter' if path.suffix in ('.bytes', '.txt', '.json') else 'NativeFormatImporter')
        meta = Path(str(path)+'.meta')
        meta.write_text('fileFormatVersion: 2\nguid: '+target_guid+'\n'+importer+':\n  externalObjects: {}\n','utf8',newline='\n')
        outputs[target.as_posix()] = sha(raw)
        outputs[target.as_posix()+'.meta'] = sha(meta.read_bytes())
    return outputs


def verify_staged_asset_references(folder, outputs, script_bindings):
    """Check native local/subasset references before installing a resource closure."""
    from prepare_current_partner_native import documents
    scripts = {row['pointer']['guid'] for row in script_bindings.values()}
    assets, names = {}, {}
    for relative, expected in outputs.items():
        path = folder / relative
        raw = path.read_bytes()
        if sha(raw) != expected:
            raise ValueError('Native reference validation input changed: ' + relative)
        if relative.endswith('.meta'):
            continue
        key = guid(Path(str(path) + '.meta'))
        if key in assets:
            raise ValueError('Duplicate staged native asset GUID: ' + repr((names[key], relative, key)))
        assets[key] = documents(raw.decode('utf8')) if raw.startswith(b'%YAML') else None
        names[key] = relative
    count = dict(assets=len(assets), yaml_assets=0, references=0)

    def visit(value, local, address):
        if isinstance(value, dict):
            if set(value).issubset({'fileID', 'guid', 'type'}) and value.get('fileID'):
                key, file_id = value.get('guid'), value['fileID']
                count['references'] += 1
                if not key:
                    valid = file_id in local
                elif key.startswith('0000000000000000'):
                    valid = True  # Unity engine-owned resources.
                elif key in scripts:
                    valid = file_id == 11500000
                else:
                    valid = key in assets and (assets[key] is None or file_id in assets[key])
                if not valid:
                    raise ValueError('Unresolved native object reference at ' + address + ': ' + repr(value))
            else:
                for key, child in value.items():
                    visit(child, local, address + '/' + str(key))
        elif isinstance(value, list):
            for index, child in enumerate(value):
                visit(child, local, address + '/' + str(index))

    for key, payload in assets.items():
        if payload is not None:
            count['yaml_assets'] += 1
            visit(payload, payload, names[key])
    return count


def namespace_staged_asset_guids(folder, outputs, selected_assets, scope):
    """Give copied assets distinct Unity identities and rewrite the closure's references.

    Original source payloads are verified before this operation. Object IDs,
    sprite geometry and texture content remain unchanged; only Unity GUID tokens
    are remapped so importing the closure cannot alias another installed copy.
    """
    redirects = {}
    for relative in selected_assets:
        metadata = relative + '.meta'
        if relative not in outputs or metadata not in outputs:
            raise ValueError('Namespace a complete staged asset/meta pair: ' + relative)
        token = guid(folder / metadata)
        replacement = hashlib.md5((scope + ':asset-guid:' + token).encode()).hexdigest()
        if replacement in redirects.values():
            raise ValueError('Duplicate namespaced asset identity: ' + relative)
        redirects[token] = replacement
    pattern = re.compile(rb'(\bguid:\s*)([0-9a-f]{32})\b')
    result = {}
    for relative, expected in outputs.items():
        path = folder / relative
        raw = path.read_bytes()
        if sha(raw) != expected:
            raise ValueError('Staged identity input changed: ' + relative)
        if relative.endswith('.meta') or raw.startswith(b'%YAML'):
            changed = pattern.sub(lambda match: match[1] + redirects.get(match[2].decode(), match[2].decode()).encode(), raw)
            if changed != raw:
                path.write_bytes(changed)
                raw = changed
        result[relative] = sha(raw)
    return result, redirects


def install_staged_assets(work, folder, outputs, destination, prefix, *, previous_outputs=None):
    for relative, expected in outputs.items():
        if sha((folder/relative).read_bytes()) != expected:
            raise ValueError('Staged native asset changed: '+relative)
    wanted_lines = ['guid: ' + guid(folder / path) for path in outputs if path.endswith('.meta')]
    wanted = work / (prefix + '-guids.txt')
    wanted.write_text(''.join(line + '\n' for line in wanted_lines), 'utf8')
    existing = {}
    wanted_set = {line.removeprefix('guid: ') for line in wanted_lines}
    # Sprite importer metadata can contain very large packed geometry tables.
    # The asset GUID is in its header; do not search every importer payload for
    # every requested GUID. Git enumerates the same visible asset files without
    # recursively opening ignored Unity caches.
    listed = subprocess.run(['git', 'ls-files', '--cached', '--others', '--exclude-standard', '-z', '--',
        'unity/Assets/*.meta'], cwd=ROOT, capture_output=True)
    if listed.returncode == 0:
        candidates = [ROOT / name.decode('utf8') for name in set(listed.stdout.split(b'\0')) if name]
    else:
        candidates = list((ROOT / 'unity/Assets').rglob('*.meta'))
    matched_metas = []
    for meta in candidates:
        # The index retains tracked deletions until their commit. Another
        # session may also remove an enumerated file before we open it.
        try:
            with meta.open('rb') as stream:
                header = stream.read(256)
                match = re.search(rb'(?:^|\n)guid: ([a-f0-9]{32})(?:\r?\n|$)', header)
                if match is None:
                    match = re.search(rb'(?:^|\n)guid: ([a-f0-9]{32})(?:\r?\n|$)', header + stream.read())
        except FileNotFoundError:
            continue
        if match is not None and match[1].decode('ascii') in wanted_set:
            matched_metas.append(meta)
    for meta in matched_metas:
        key = guid(meta)
        if key in existing: raise ValueError('Existing native GUID collision: ' + key)
        existing[key] = meta.with_suffix('')
    installed = {}
    for relative in outputs:
        if relative.endswith('.meta'): continue
        source = folder/relative
        key = guid(Path(str(source)+'.meta'))
        target = existing.get(key,destination/relative)
        if target.exists():
            meta = Path(str(target)+'.meta')
            if not meta.is_file() or guid(meta) != key:
                raise ValueError('Preserve existing native asset with a different GUID: '+str(target))
            if target.read_bytes() != source.read_bytes():
                previous = previous_outputs or {}
                if (not target.is_relative_to(destination) or
                    sha(target.read_bytes()) != previous.get(target.relative_to(ROOT).as_posix()) or
                    sha(meta.read_bytes()) != previous.get(meta.relative_to(ROOT).as_posix())):
                    raise ValueError('Preserve different existing native payload: '+str(target))
                # A serialization repair may update only this module's verified
                # previous output. Original/cache input checks are unchanged.
                target.write_bytes(source.read_bytes())
                meta.write_bytes(Path(str(source)+'.meta').read_bytes())
        else:
            target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes(source.read_bytes())
            Path(str(target)+'.meta').write_bytes(Path(str(source)+'.meta').read_bytes())
        for path in (target,Path(str(target)+'.meta')):
            installed[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
        parent = target.parent
        while parent.is_relative_to(destination):
            meta = Path(str(parent)+'.meta')
            if not meta.exists():
                folder_guid = hashlib.md5((prefix+':folder:'+parent.relative_to(ROOT).as_posix()).encode()).hexdigest()
                meta.write_text('fileFormatVersion: 2\nguid: '+folder_guid+'\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n','utf8',newline='\n')
            installed[meta.relative_to(ROOT).as_posix()] = sha(meta.read_bytes())
            parent = parent.parent
    return installed
