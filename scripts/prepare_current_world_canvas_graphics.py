"""Recover current WorldCanvas image hit-testing and masking flags for legacy consumers."""
from official_source import current_version
import argparse
import hashlib
import json
from pathlib import Path
import uuid

from official_apk import ROOT
from official_manifest import read_asset_manifest
from official_source import OfficialSource
from prepare_current_partner_native import PartnerNativeRecovery, identity

DEST = ROOT / 'unity/Assets/Official/World/Shared/WorldCanvasGraphicsCurrent'
RECEIPT = ROOT / 'assets/reference/official-map/current-world-canvas-graphics-source-manifest.json'
CATALOG = ROOT / 'unity/Assets/Game/Runtime/Presentation/World/OfficialMap10UiCatalog.cs'


def sha(raw): return hashlib.sha256(raw).hexdigest()
def encoded(value): return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode()


def build():
    source = OfficialSource()
    if source.version != current_version(): raise ValueError('Pinned current source required')
    rows = read_asset_manifest(source.manifest_bytes('DefaultPackage'))
    selected, = [row for row in rows if row['path'].endswith('/WorldCanvas.prefab')]
    recovery = PartnerNativeRecovery(bundle=selected['bundle'])
    try:
        root, = [obj for obj in recovery.objects if obj.type.name == 'GameObject'
            and obj.read().m_Name == 'WorldCanvas'
            and obj.read().m_Component[0].component.read().m_Father.path_id == 0]
        entries, objects, counts = [], [], {}
        def record(obj):
            objects.append(dict(identity=identity(obj), type=obj.type.name, raw_sha256=sha(obj.get_raw_data())))
        def visit(obj, parent=''):
            record(obj); game_object = obj.read(); stem = parent + '/' + game_object.m_Name
            duplicate = counts.get(stem, 0); counts[stem] = duplicate + 1
            path = stem + (f' ({duplicate})' if duplicate else '')
            for item in game_object.m_Component:
                component = item.component.deref()
                if component.type.name in ('Transform', 'RectTransform'):
                    record(component)
                    for child in component.read().m_Children: visit(child.read().m_GameObject.deref(), path)
                elif component.type.name == 'MonoBehaviour':
                    script = component.read(check_read=False).m_Script.read()
                    if script.m_ClassName not in ('Image', 'MirrorImage'): continue
                    record(component); fields = recovery.fields(component)
                    entries.append(dict(Path=path, RaycastTarget=bool(fields['m_RaycastTarget']), Maskable=bool(fields['m_Maskable'])))
        visit(root)
        if len({entry['Path'] for entry in entries}) != len(entries): raise ValueError('Ambiguous original graphic hierarchy')
        output = DEST / 'Resources/World/current-world-canvas-graphics.json'
        outputs = {output: encoded(dict(Manifest=source.version, Panel='WorldCanvas', Entries=entries))}
        for path in (DEST, DEST / 'Resources', DEST / 'Resources/World', output):
            token = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:current-world-canvas-graphics:' + path.relative_to(ROOT).as_posix()).hex
            body = 'fileFormatVersion: 2\nguid: ' + token + '\n'
            body += ('TextScriptImporter:\n' if path == output else 'folderAsset: yes\nDefaultImporter:\n')
            body += '  externalObjects: {}\n  userData:\n  assetBundleName:\n  assetBundleVariant:\n'
            outputs[Path(str(path) + '.meta')] = body.encode()
        inputs = {path.relative_to(ROOT).as_posix(): sha(path.read_bytes()) for path in
            (Path(__file__), CATALOG, ROOT / 'official-source.json', ROOT / 'scripts/prepare_current_partner_native.py')}
        cache = recovery.proof['component_cache']; inputs[cache['path']] = cache['sha256']
        proof = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
            asset=selected, source=recovery.apk.provenance(root), root=identity(root), original_objects=objects,
            outputs={path.relative_to(ROOT).as_posix(): sha(raw) for path, raw in outputs.items()},
            scope='Exact current Image/MirrorImage raycast and mask flags keyed by original hierarchy. '
                'Legacy WorldCanvas consumers overlay only matching image nodes; other layout, scripts and gameplay remain separate.')
        outputs[RECEIPT] = encoded(proof)
        return outputs
    finally: recovery.apk.close()


def main(write=False):
    for path, raw in build().items():
        if write: path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(raw)
        elif path.read_bytes() != raw: raise ValueError('Current world-canvas graphic binding differs: ' + str(path))
    print('Current original WorldCanvas graphic flags verified')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    main(parser.parse_args().write)
