"""Bind only unresolved dependencies reached from already installed playables."""
from io import BytesIO
from pathlib import Path
import re
import subprocess
import uuid

from PIL import Image
import yaml

from official_apk import ROOT
from prepare_current_partner_native import documents
from refresh_current_battle_bgm_assets import sha


def bind(assets, texts, replacements, paths, required, read, converted, prefix, compare):
    guid_pattern = re.compile(r'guid: ([a-f0-9]{32})')
    script_pattern = re.compile(r'm_Script: \{[^\n]+')
    builtins = {'0000000000000000e000000000000000', '0000000000000000f000000000000000'}
    index, unresolved, nodes = {}, set(), {}
    for text in texts.values():
        unresolved.update(guid_pattern.findall(script_pattern.sub('', text)))
    unresolved -= replacements.keys() | builtins
    # Resolve the dependency graph before rewriting any reference. Every read
    # still goes through the current export receipt's individual file hash.
    while unresolved:
        wanted = unresolved - index.keys()
        if wanted:
            for categories in (('Effect',),('Sprite','Texture2D','AppearanceAssets')):
                remaining = wanted-index.keys()
                if not remaining:
                    break
                scan = subprocess.run(['rg', '--hidden', '--no-ignore', '--with-filename', '--no-heading',
                    '--color', 'never', '--glob', '*.meta', '^guid: ('+'|'.join(sorted(remaining))+')\r?$',
                    *[str(assets/name) for name in categories if (assets/name).is_dir()]],
                    capture_output=True, text=True, check=False)
                assert scan.returncode in (0,1), scan.stderr
                for line in scan.stdout.splitlines():
                    filename, guid = line.rsplit(':guid: ',1)
                    index[guid.strip()] = Path(filename[:-5])
        found = False
        for guid in list(unresolved):
            if guid not in index:
                continue
            source = index[guid]
            raw, meta = converted(source), converted(Path(str(source)+'.meta'))
            target = prefix+source.relative_to(assets).as_posix()
            assert not (ROOT/target).exists(), ('Unbound current destination already exists',target)
            if source.suffix == '.png':
                with Image.open(BytesIO(raw)) as image:
                    assert image.format == 'PNG' and image.mode in ('RGBA','RGB')
                    size = image.size
                    image.verify()
                dependencies, kind = set(), 28
            else:
                assert source.suffix in ('.asset','.mat'), source
                parsed = documents(raw.decode('utf-8-sig'))
                assert len(parsed) == 1, source
                kind_match = re.search(rb'(?m)^--- !u!(\d+) ', raw)
                kind = int(kind_match[1])
                assert kind in (21,43,213), (source,kind)
                dependencies = set(guid_pattern.findall(raw.decode('utf-8-sig'))) - builtins
            nodes[guid] = dict(source=source,raw=raw,meta=meta,path=target,kind=kind,dependencies=dependencies)
            unresolved.remove(guid)
            unresolved.update(dependencies-replacements.keys()-nodes.keys())
            found = True
        if not found:
            raise ValueError(('Unresolved current dependency GUIDs',sorted(unresolved)))

    # Allocate all identities first, so shared dependency ordering has no effect.
    for guid,node in nodes.items():
        replacements[guid] = uuid.uuid5(uuid.NAMESPACE_URL,'zjcs/profession/character-resource/'+node['path']).hex
        paths[guid] = node['path']
    templates = {
        21: prefix+'Effect/Materials/Fx_DaoGuang_122_C_4.mat',
        43: prefix+'Effect/models/Cylinder001_3.asset',
        213: 'unity/Assets/Official/Combat/HeavenlyRainGraphs/Resources/Combat/HeavenlyRainGraphs/Effect/textures/Fx_WuTi_279_F 1.asset',
    }
    for guid,node in nodes.items():
        source,raw,kind = node['source'],node['raw'],node['kind']
        local_guid = replacements[guid]
        if kind == 28:
            # Keep the exporter's lossless PNG and full native importer. This is
            # a required generated sheet, not a conversion of an unused image.
            template = 'unity/Assets/Official/Combat/NpcFighters/sWeapon_22_G_8455.png'
            original = yaml.safe_load(read(template+'.meta').decode('utf-8-sig'))
            current = yaml.safe_load(node['meta'].decode('utf-8-sig'))
            assert original['TextureImporter']['serializedVersion'] == current['TextureImporter']['serializedVersion'], 'PNG importer format changed'
            with Image.open(BytesIO(read(template))) as image:
                assert image.format == 'PNG' and image.mode in ('RGBA','RGB')
            meta = re.sub(rb'(?m)^guid: [a-f0-9]{32}',b'guid: '+local_guid.encode(),node['meta'])
            meta = re.sub(rb'(?m)^(  assetBundleName:)[^\r\n]*',rb'\1',meta)
            payload = raw
        else:
            template = templates[kind]
            text = guid_pattern.sub(lambda m:'guid: '+replacements.get(m[1],m[1]),raw.decode('utf-8-sig'))
            texture_guids = {v for k,v in replacements.items() if paths[k].endswith('.texture.asset')}
            shader_guids = {v for k,v in replacements.items() if paths[k].endswith('.shader')}
            text = re.sub(r'\{fileID: 2800000, guid: ([a-f0-9]{32}), type: 3\}',lambda m:m[0].replace('type: 3','type: 2') if m[1] in texture_guids else m[0],text)
            text = re.sub(r'\{fileID: 4800000, guid: ([a-f0-9]{32}), type: 2\}',lambda m:m[0].replace('type: 2','type: 3') if m[1] in shader_guids else m[0],text)
            compare(next(iter(documents(read(template).decode('utf-8-sig')).values())),next(iter(documents(text).values())))
            payload = text.replace('\r\n','\n').encode()
            file_id = {21:2100000,43:4300000,213:21300000}[kind]
            meta = ('fileFormatVersion: 2\nguid: '+local_guid+'\nNativeFormatImporter:\n  externalObjects: {}\n  mainObjectFileID: '+str(file_id)+'\n  userData:\n  assetBundleName:\n  assetBundleVariant:\n').encode()
        required[guid] = dict(path=node['path'],guid=local_guid,payload=payload,meta=meta,sha256=sha(payload),meta_sha256=sha(meta),
            converted=dict(path=source.relative_to(ROOT).as_posix(),sha256=sha(raw)),
            converted_meta=dict(path=Path(str(source)+'.meta').relative_to(ROOT).as_posix(),sha256=sha(node['meta'])),
            format_template=dict(path=template,sha256=sha(read(template))),
            dependencies=[dict(export_guid=g,path=paths[g]) for g in sorted(node['dependencies'])])
    print('Bound required dependency closure:',len(nodes),'assets',flush=True)
