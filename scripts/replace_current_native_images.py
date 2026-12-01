"""Replace recorded native Sprite/Texture2D closures, retaining loading identities.

Only matching Unity serialization formats are installed by this command. Other
formats must go through the module's conversion and runtime validation tools.
"""
from __future__ import annotations

import argparse
import copy
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

from official_apk import Apk, ROOT
from prepare_unity_profession_skill_icons import ProfessionSprites
from prepare_current_partner_native import documents
from validation_workspace import validation_root
from current_conversion_state import verify_transition
from convert_current_texture_mips import decode as decode_texture
from prepare_unity_profession_reward_sprites import fields, source_header


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def serialization_format(raw):
    """Ignore values and dynamic render keys, retain serialized field layout."""
    text = raw.decode('utf-8-sig').replace('\r\n', '\n')
    header = re.search(r'^--- !u!(\d+) &(-?\d+)$', text, re.M)
    if header is None:
        raise ValueError('Expected one native Unity object')
    small = re.sub(r'(?m)^(\s*_typelessdata:).*$', r"\1 ''", text)
    document = next(iter(documents(small).values()))
    def shape(value):
        if isinstance(value, dict):
            return {key: shape(child) for key, child in value.items() if key != 'm_RenderDataKey'}
        # Unity array lengths and scalar values are resource contents.
        return 'array' if isinstance(value, list) else 'scalar'
    texture_format = re.search(r'^  m_TextureFormat: (\d+)$', text, re.M)
    return (header.groups(), shape(document), texture_format[1] if texture_format else None)


def stage(receipt_path, work, *, only_paths=None):
    work = work.resolve()
    if work == validation_root() or not work.is_relative_to(validation_root()):
        raise ValueError('Use an isolated session below output/validation')
    work.mkdir(parents=True, exist_ok=True)
    receipt_path = receipt_path.resolve()
    document = json.loads(receipt_path.read_bytes())
    installed = document.get('installed_output_sha256', document.get('installed', {}))
    objects = document.get('objects', document.get('resources', {}))
    targets = {}
    for row in objects.values():
        if row.get('type') not in ('Sprite', 'Texture2D') or not row.get('output'):
            continue
        suffix = '/' + row['output'].replace('\\', '/')
        matches = [name for name in installed if name.endswith(suffix)]
        if not matches:
            continue  # Shared resources are owned by their separate receipt.
        if len(matches) != 1:
            raise ValueError('Resolve the installed image path: ' + row['output'])
        if only_paths is not None and matches[0] not in only_paths:
            continue
        path = ROOT / matches[0]
        if not path.is_file():
            continue  # Already retired by a module conversion.
        raw = path.read_bytes()
        if row['type'] == 'Sprite' and sha(raw) != installed[matches[0]]:
            # Another completed module may own the same native Sprite. Accept
            # only an explicit recorded conversion, never an unexplained edit.
            verify_transition(matches[0], installed[matches[0]], sha(raw))
        source = row['source']
        key = source['bundle'], source['path_id']
        if key in targets:
            raise ValueError('Ambiguous source image identity: ' + str(key))
        targets[key] = (path, raw, row)
    if not any(row['type'] == 'Sprite' for _, _, row in targets.values()):
        raise ValueError('No retained native image closure in this receipt')

    with Apk.current() as apk:
        prefixes = Counter('/'.join(value[0].relative_to(ROOT).parts[:5]) for value in targets.values())
        module_root = ROOT/prefixes.most_common(1)[0][0]
        class Images(ProfessionSprites):
            def texture(self, obj):
                identity = obj.assets_file.name+':'+str(obj.path_id)
                if identity in self.textures:
                    return self.textures[identity]
                texture = obj.read()
                if texture.m_ImageCount != 1 or texture.m_TextureDimension != 2:
                    raise ValueError('Resolve native UI texture topology')
                pixels, mips, target_format, profile = decode_texture(texture, obj)
                original = obj.read_typetree()
                original.pop('image data')
                native = source_header()
                native.update(fields(copy.deepcopy(original)))
                native.update(serializedVersion=2, m_TextureFormat=target_format,
                              m_CompleteImageSize=len(pixels), m_PlatformBlob='',
                              m_StreamData=dict(serializedVersion=2,offset=0,size=0,path=''))
                native['m_TextureSettings']['serializedVersion'] = 2
                native.update({'image data':len(pixels),'_typelessdata':pixels.hex()})
                output = self.write('Texture2D',obj,native)
                output.update(original_fields=original,encoded_sha256=sha(texture.get_image_data()),
                              pixels_sha256=sha(pixels),mips=mips,profile=profile,format=target_format)
                self.textures[identity] = output
                return output

            def write(self, kind, obj, native):
                source = apk.provenance(obj)
                key = source['bundle'], str(obj.path_id)
                changed_atlas = False
                if kind == 'Texture2D' and key in targets:
                    old_name = re.search(rb'^  m_Name: (.+)$', targets[key][1], re.M)[1].decode().strip().strip("'\"")
                    changed_atlas = old_name != obj.read().m_Name
                if key not in targets or changed_atlas:
                    if kind != 'Texture2D':
                        raise ValueError('Resolve a changed image dependency: ' + str(key))
                    result = super().write(kind, obj, native)
                    generated = ROOT/result['path']
                    path = module_root/'CurrentImages'/generated.name
                    meta = self.outputs.pop(Path(str(generated)+'.meta'))
                    new_guid = hashlib.md5(('zjcs:current-native-image:'+path.relative_to(ROOT).as_posix()).encode()).hexdigest()
                    self.outputs[path] = self.outputs.pop(generated)
                    self.outputs[Path(str(path)+'.meta')] = meta.replace(result['guid'].encode(),new_guid.encode())
                    result.update(path=path.relative_to(ROOT).as_posix(),guid=new_guid)
                    return result
                path, previous, original = targets[key]
                original_digest = installed[path.relative_to(ROOT).as_posix()]
                if sha(previous) != original_digest:
                    verify_transition(path.relative_to(ROOT).as_posix(), original_digest, sha(previous))
                name = re.search(r'^  m_Name: (.+)$', previous.decode('utf-8-sig'), re.M)
                # Repacking changes generated atlas names. Sprite identity is
                # still checked, and its current PPtr chooses the atlas object.
                if name is None or (kind == 'Sprite' and name[1].strip().strip("'\"") != obj.read().m_Name):
                    raise ValueError('Source image name changed: ' + str(path))
                if kind == 'Sprite':
                    old = next(iter(documents(previous.decode('utf-8-sig').replace('\r\n', '\n')).values()))['Sprite']
                    # AssetRipper adds editor-only empty fields absent from the
                    # player's type tree. Retain those fields in the same format.
                    for field in ('m_AtlasName', 'm_PackingTag', 'm_SpriteID'):
                        if field in old and field not in native:
                            if old[field] is not None:
                                raise ValueError('Nonempty legacy editor Sprite field: ' + field)
                            native[field] = None
                    if 'm_AtlasRD' in old and 'm_AtlasRD' not in native:
                        atlas = old['m_AtlasRD']
                        if (atlas['texture']['fileID'] or atlas['alphaTexture']['fileID']
                                or atlas['m_SubMeshes'] or atlas['m_VertexData']['m_VertexCount']):
                            raise ValueError('Resolve legacy editor atlas data')
                        native['m_AtlasRD'] = atlas
                result = super().write(kind, obj, native)
                generated = ROOT / result['path']
                raw = self.outputs.pop(generated)
                self.outputs.pop(Path(str(generated) + '.meta'))
                meta = Path(str(path) + '.meta').read_bytes()
                guid = re.search(rb'^guid: ([a-f0-9]{32})', meta, re.M)[1].decode()
                if serialization_format(previous) != serialization_format(raw):
                    (work/'changed-format.asset').write_bytes(raw)
                    raise ValueError('Serialization format changed; module validation required: ' + str(path))
                self.outputs[path] = raw
                result.update(path=path.relative_to(ROOT).as_posix(), guid=guid,
                              previous_sha256=sha(previous), meta_sha256=sha(meta))
                return result

        native = Images(apk)
        bundles = {}
        for (bundle, number), (path, previous, row) in targets.items():
            if row['type'] != 'Sprite':
                continue  # Only textures reached by the current Sprite closure.
            if bundle not in bundles:
                bundles[bundle] = {str(obj.path_id): obj for obj in apk.objects(bundle)}
            obj = bundles[bundle].get(number)
            if obj is None or obj.type.name != row['type']:
                raise ValueError('Source image identity changed: ' + str(path))
            (native.sprite if row['type'] == 'Sprite' else native.texture)(obj)
        for folder in {path.parent for path in native.outputs if not path.parent.exists()}:
            meta = Path(str(folder)+'.meta')
            if not meta.exists():
                key = hashlib.md5(('zjcs:current-native-image-folder:'+folder.relative_to(ROOT).as_posix()).encode()).hexdigest()
                native.outputs[meta] = ('fileFormatVersion: 2\nguid: '+key+'\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n').encode()
        outputs = []
        for path, raw in native.outputs.items():
            # Preserve the existing newline convention as well as GUID/fileID.
            old = path.read_bytes() if path.exists() else b''
            if b'\r\n' in old:
                raw = raw.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
            target = work / 'staged' / path.relative_to(ROOT)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
            outputs.append(dict(path=path.relative_to(ROOT).as_posix(),
                                previous_sha256=sha(old) if path.exists() else None, sha256=sha(raw),
                                staged=target.relative_to(ROOT).as_posix(),
                                meta_sha256=sha(Path(str(path)+'.meta').read_bytes()) if Path(str(path)+'.meta').exists() else None))
        proof = dict(manifest=apk.version, apk_sha256=apk.source.apk_sha256,
                     previous_receipt=dict(path=receipt_path.relative_to(ROOT).as_posix(), sha256=sha(receipt_path.read_bytes())),
                     generator_sha256=sha(Path(__file__).read_bytes()),
                     converters=[dict(path='scripts/'+name,sha256=sha((ROOT/'scripts'/name).read_bytes()))for name in
                                 ('prepare_unity_map12_team_panel_sprites.py','convert_current_texture_mips.py','prepare_unity_profession_skill_icons.py')],
                     replacement_policy='Matching native Unity field layout, class, local fileID and texture format; direct replacement without runtime validation.',
                     sprites=list(native.sprites.values()), textures=list(native.textures.values()), outputs=outputs)
    destination = work / 'native-images-source-manifest.json'
    destination.write_text(json.dumps(proof, ensure_ascii=False, indent=2)+'\n', 'utf-8')
    print('Staged native images:', len(outputs), 'changed:', sum(r['sha256'] != r['previous_sha256'] for r in outputs), flush=True)
    return destination


def activate(staged, destination):
    proof = json.loads(staged.read_bytes())
    with Apk.current() as apk:
        if proof['manifest'] != apk.version or proof['apk_sha256'] != apk.source.apk_sha256:
            raise ValueError('Selected official source changed after staging')
    if destination.exists():
        raise FileExistsError('Retain existing current image conversion receipt')
    if proof['generator_sha256'] != sha(Path(__file__).read_bytes()):
        raise ValueError('Generator changed after staging')
    old_receipt = proof['previous_receipt']
    if sha((ROOT / old_receipt['path']).read_bytes()) != old_receipt['sha256']:
        raise ValueError('Image receipt changed after staging')
    payloads = []
    for row in proof['outputs']:
        path = ROOT / row['path']
        raw = (ROOT / row['staged']).read_bytes()
        meta = Path(str(path)+'.meta')
        if ((sha(path.read_bytes()) if path.exists() else None) != row['previous_sha256'] or sha(raw) != row['sha256']
                or (sha(meta.read_bytes()) if meta.exists() else None) != row['meta_sha256']):
            raise ValueError('Image or metadata changed after staging: ' + row['path'])
        payloads.append((path, raw))
    for path, raw in payloads:
        if not path.exists() or path.read_bytes() != raw:
            path.parent.mkdir(parents=True,exist_ok=True)
            temporary = path.with_name(path.name+'.current.tmp')
            temporary.write_bytes(raw)
            temporary.replace(path)
    for row in proof['outputs']:
        row.pop('staged')
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(proof, ensure_ascii=False, indent=2)+'\n', 'utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--receipt', type=Path, required=True)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--activate', type=Path)
    parser.add_argument('--only-paths', type=Path,
                        help='JSON array of existing repository-relative image paths to replace')
    args = parser.parse_args()
    selected = None
    if args.only_paths:
        selected = json.loads(args.only_paths.read_bytes())
        if not isinstance(selected, list) or not all(isinstance(path, str) for path in selected):
            parser.error('--only-paths must contain a JSON array of paths')
        selected = set(selected)
    staged = stage(args.receipt, args.work.resolve(), only_paths=selected)
    if args.activate:
        activate(staged, args.activate.resolve())
