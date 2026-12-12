"""Rebind retained dungeon YAML to verified current sprites using native sprite identities."""
from official_source import current_version
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from official_apk import ROOT
from prepare_current_battle_hud import identity, work_directory


SOURCE = ROOT / 'assets/reference/dungeon-ui/current-images-source-manifest.json'
LEGACY = ROOT / 'unity/Assets/Official/Dungeons/Native'
KEY = re.compile(r'm_RenderDataKey:\s*\{?([0-9a-f]{32}):')
NAME = re.compile(r'(?m)^  m_Name: (.+)$')
GUID = re.compile(r'(?m)^guid: ([0-9a-f]{32})$')
POINTER = re.compile(rb'(\{fileID:\s*21300000,\s*guid:\s*)([0-9a-f]{32})(,\s*type:\s*[23]\s*\})')


def matching_configuration(raw, catalog):
    document=json.loads(raw)
    bindings={row['key']:row for row in catalog['bindings']}
    changed=[]
    def visit(value):
        if isinstance(value,dict):
            if isinstance(value.get('file'),str) and value['file'].startswith('Sprites/'):
                row=bindings[value['file']]
                if value.get('sha256')!=row['sha256']:
                    changed.append(value['file']);value['sha256']=row['sha256']
            for child in value.values():visit(child)
        elif isinstance(value,list):
            for child in value:visit(child)
    for prefab in document['prefabs']:
        layout=json.loads(prefab['layoutJson']);visit(layout)
        prefab['layoutJson']=json.dumps(layout,ensure_ascii=False,separators=(',',':'))
    return (json.dumps(document,ensure_ascii=False,indent=2)+'\n').encode(),sorted(set(changed))


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT)


def stage(work):
    work = work_directory(work)
    folder = work / 'current-dungeon-native-images'
    folder.mkdir(exist_ok=True)
    effective=work/'current-dungeon-entry-images/effective-catalog.json'
    catalog_path=effective if effective.is_file() else SOURCE
    proof = json.loads(catalog_path.read_bytes())
    if proof['manifest'] != current_version() or not proof['validation']['passed']:
        raise ValueError('Use the validated current native sprite catalog')
    current = {}
    for row in proof['sprites']:
        staged_entries={r['path']:r for r in proof.get('entry_extension',{}).get('outputs',[])}
        path = ROOT / staged_entries.get(row['path'],{}).get('staged',{}).get('path',row['path'])
        if identity(path)['sha256'] != row['sha256']:
            raise ValueError('Changed installed current sprite: ' + row['path'])
        text = path.read_text('utf-8-sig')
        key = KEY.search(text)
        if not key or key[1] == '0' * 32:
            continue
        current.setdefault(key[1], []).append(row)
    dirty = set(git('diff', '--name-only', '-z').decode().split('\0'))
    dirty.update(git('diff', '--cached', '--name-only', '-z').decode().split('\0'))
    mapping = {}
    for path in sorted(LEGACY.rglob('*.asset')):
        text = path.read_text('utf-8-sig')
        if '\nSprite:' not in text:
            continue
        key = KEY.search(text)
        candidates = current.get(key[1], []) if key else []
        if len(candidates) != 1:
            continue
        row = candidates[0]
        metadata = Path(str(path) + '.meta')
        meta = metadata.read_text('utf-8-sig')
        bundle = re.search(r'(?m)^  assetBundleName: (\S+)$', meta)
        if not bundle or bundle[1] + '.bundle' != row['source']['bundle']:
            raise ValueError('Persistent sprite key crosses native bundle identity: ' + str(path))
        if NAME.search(text)[1] != row['expected']['name']:
            raise ValueError('Persistent sprite key crosses native sprite name: ' + str(path))
        old_guid = GUID.search(meta)[1]
        if any(p.relative_to(ROOT).as_posix() in dirty for p in (path, metadata)):
            raise ValueError('Preserve independently edited legacy image: ' + str(path))
        mapping[old_guid] = dict(render_key=key[1], previous=identity(path), metadata=identity(metadata),
            current=dict(path=row['path'], sha256=row['sha256']), current_guid=row['guid'],
            source=row['source'], object_sha256=row['object_sha256'])
    if not mapping:
        raise ValueError('No uniquely identified old native sprite remains to replace')
    patterns = folder / 'old-guids.txt'
    patterns.write_text('\n'.join(sorted(mapping)) + '\n', encoding='ascii')
    command = ['rg', '--files-with-matches', '--text', '--fixed-strings', '--file', str(patterns), 'unity/Assets']
    for suffix in ('prefab', 'asset', 'mat', 'controller', 'anim', 'meta', 'json', 'cs', 'playable', 'overrideController', 'unity'):
        command += ['-g', '*.' + suffix]
    found = subprocess.run(command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
    if found.returncode not in (0, 1):
        raise RuntimeError(found.stderr.decode('utf-8', 'replace'))
    outputs, unresolved = list(proof.get('entry_extension',{}).get('outputs',[])), []
    definitions = {row['metadata']['path'] for row in mapping.values()}
    for relative in sorted(set(line.replace('\\', '/') for line in found.stdout.decode().splitlines())):
        if relative in definitions:
            continue
        path = ROOT / relative
        raw = path.read_bytes()
        used = {key for key in mapping if key.encode() in raw}
        if relative in dirty:
            unresolved.append(dict(path=relative, reason='Preserve independently edited consumer', guids=sorted(used)))
            continue
        rewritten = POINTER.sub(lambda match: match[1] + mapping[match[2].decode()]['current_guid'].encode() + match[3]
            if match[2].decode() in mapping else match[0], raw)
        remaining = {key for key in used if key.encode() in rewritten}
        if remaining:
            unresolved.append(dict(path=relative, reason='Non-Sprite pointer or non-YAML reference needs explicit handling', guids=sorted(remaining)))
        if rewritten != raw:
            target = folder / 'staged' / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(rewritten)
            outputs.append(dict(path=relative, previous=identity(path), staged=identity(target),
                replaced_guids=sorted(used - remaining)))
    if unresolved:
        (folder / 'unresolved.json').write_text(json.dumps(unresolved, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        raise ValueError('Resolve remaining original GUID references before native sprite retirement; see ' + str(folder / 'unresolved.json'))
    config=ROOT/'unity/Assets/Game/Resources/Dungeons/matching-panel-bindings.json'
    relative=config.relative_to(ROOT).as_posix()
    if relative in dirty:raise ValueError('Preserve independently changed matching configuration')
    raw,keys=matching_configuration(config.read_bytes(),proof)
    if keys:
        target=folder/'staged'/relative;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
        outputs.append(dict(path=relative,previous=identity(config),staged=identity(target),current_image_hash_keys=keys))
    result = dict(manifest=proof['manifest'], apk_sha256=proof['apk_sha256'], generator=identity(Path(__file__).resolve()),
        image_catalog=identity(catalog_path), mappings=mapping, outputs=outputs,
        scope='Only exact native Sprite pointers are rebound. Persistent original render key, original bundle and sprite name '
              'all agree with the validated current source. Retained window layouts/controllers are not upgraded by this step. '
              'Install only after isolated import/render validation; retire each old sprite and metadata together.')
    (folder / 'source-manifest.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Staged current native image references:', len(mapping), 'old sprites;', len(outputs), 'consumers.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    stage(parser.parse_args().work.resolve())
