"""Recover the complete current equipment icon and its referenced mini-gem prefab."""
import argparse
import json
from pathlib import Path
import uuid
import hashlib

from official_apk import ROOT
from official_manifest import read_asset_manifest
from prepare_current_partner_native import PartnerNativeRecovery, pointer, identity
from prepare_current_battle_hud import identity as file_identity, work_directory
from prepare_current_npc_skill_icons import SkillIconResources
from home_native_prefab import register_script
from prepare_partner_card_native import guid
from prepare_current_dungeon_window import native_bytes
import prepare_current_dungeon_controls as controls

ATTACHMENT_TYPES = (0, 3, 4, 10, 13, 14)


class EquipmentIconResources(SkillIconResources):
    def register_scripts(self):
        super().register_scripts()
        for name in ('ItemIconEquip', 'ItemIconMiniGem', 'EquipLockUI'):
            register_script(self, name, ROOT / 'unity/Assets/Game/Runtime/Official/EquipmentUI' / (name + '.cs'))
        register_script(self, 'ItemIconAttachmentCell',
            ROOT / 'unity/Assets/Game/Runtime/Official/ProfessionUI/ItemIconAttachmentCell.cs')

    def new_prefab_metadata(self, name, data):
        value = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:current-equipment-icons:' + name).hex
        return ('fileFormatVersion: 2\nguid: ' + value + '\nPrefabImporter:\n  externalObjects: {}\n').encode()

    def asset_guid(self, source_guid):
        return uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:current-equipment-icons:' + source_guid).hex


def stage(work):
    work = work_directory(work)
    recovery = PartnerNativeRecovery()
    apk = recovery.apk
    assets = read_asset_manifest(apk.source.manifest_bytes('DefaultPackage', apk.archive))
    config_asset, = [row for row in assets if row['path'].endswith('/ItemIconAttachmentConfig.asset')]
    config = apk.asset(config_asset['bundle'], config_asset['path'])
    templates = recovery.fields(config)['Templates']
    attachments = []
    for kind in ATTACHMENT_TYPES:
        template, = [row for row in templates if row['Type'] == kind]
        entry, = [row for row in assets if row['guid'] == template['GuidProxy']['mAssetGuid']]
        attachments.append(dict(type=kind, asset=entry, name=Path(entry['path']).stem))
    asset, = [row for row in assets if row['path'].endswith('/ItemIconEquip.prefab')]
    folder = work / 'current-equipment-icons-native'
    recovery.recover('ItemIconEquip', folder, bundle=asset['bundle'], native_relative=asset['path'].removeprefix('Assets/'))
    root = apk.asset(asset['bundle'], asset['path'])
    component, = [part.component.deref() for part in root.read().m_Component
        if part.component.deref().type.name == 'MonoBehaviour'
        and part.component.deref().read(check_read=False).m_Script.read().m_ClassName == 'ItemIconEquip']
    gem = pointer(recovery.fields(component)['IteIconMiniGemPrefab'], component)
    gem_root = pointer(recovery.fields(gem)['m_GameObject'], gem)
    recovery.recover('MiniGemIcon', folder, bundle=asset['bundle'], native_relative='Prefabs/UI/Item/MiniGemIcon.prefab')
    if recovery.proof['prefabs'][-1]['originalRoot'] != identity(gem_root):
        raise ValueError('The equipment icon must use its actually referenced mini-gem prefab')
    for row in attachments:
        entry = row['asset']
        recovery.recover(row['name'], folder, bundle=entry['bundle'], native_relative=entry['path'].removeprefix('Assets/'))
    recovery.finalize()
    _, _, equipment, record = recovery.outputs[0]
    _, _, mini, mini_record = recovery.outputs[1]
    gem_key = identity(gem)
    gem_file_id = mini['objectMap'][gem_key]
    mini_source = recovery.native / 'Prefabs/UI/Item/MiniGemIcon.prefab'
    original_guid = guid(Path(str(mini_source) + '.meta'))
    target_guid = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:current-equipment-icons:MiniGemIcon').hex
    fields = equipment['documents'][equipment['objectMap'][identity(component)]]['MonoBehaviour']
    if fields['IteIconMiniGemPrefab'] != dict(originalCAB=gem.assets_file.name, originalPathID=gem.path_id):
        raise ValueError('Review the original component reference to the mini-gem prefab')
    fields['IteIconMiniGemPrefab'] = dict(fileID=gem_file_id, guid=original_guid, type=3)
    equipment['external'][gem_key] = dict(fileID=gem_file_id, guid=original_guid, type=3)
    equipment['unresolved'].pop(gem_key)
    record['unresolved'] = 0
    path = folder / 'ItemIconEquip.json'
    path.write_text(json.dumps(equipment, ensure_ascii=False, indent=2) + '\n', 'utf8')
    record['output_sha256'] = file_identity(path)['sha256']
    recovery.proof['apk_sha256'] = apk.source.apk_sha256
    (folder / 'source-manifest.json').write_text(json.dumps(recovery.proof, ensure_ascii=False, indent=2) + '\n', 'utf8')

    class BoundResources(EquipmentIconResources):
        def prepare_documents(self, docs, data):
            super().prepare_documents(docs, data)
            self.redirects[original_guid] = dict(fileID=gem_file_id, guid=target_guid, type=3)
            self.script_guids.add(target_guid)

    font_receipt = json.loads((ROOT / 'assets/reference/dungeon-ui/current-leave-source-manifest.json').read_bytes())
    font_row, = [row for row in font_receipt['installed_outputs'] if row['path'].endswith('/Confirmation/LanguageFont.asset')]
    digest = font_row['sha256']
    font = ROOT / font_row['path']
    import hashlib
    font_bytes = font.read_bytes()
    if hashlib.sha256(font_bytes).hexdigest() != digest:
        # Reuse the verified source without altering the shared live material.
        import subprocess
        git_dir = Path(subprocess.check_output(['git', 'rev-parse', '--absolute-git-dir'], cwd=ROOT, text=True).strip())
        font_bytes = (git_dir / 'lfs/objects' / digest[:2] / digest[2:4] / digest).read_bytes()
    if hashlib.sha256(font_bytes).hexdigest() != digest:
        raise ValueError('The verified shared font source bytes are unavailable')
    previous = controls.open_current_recovery
    controls.open_current_recovery = lambda _: (recovery, recovery.proof)
    try:
        controls.stage(work, names=('MiniGemIcon', 'ItemIconEquip', *(row['name'] for row in attachments)), folder_name='current-equipment-icons',
            resources=BoundResources, recovered_folder='current-equipment-icons-native',
            resource_folder='Equipment/Icons', dependency_root='unity/Assets/Official/Equipment/NativeIcons', font_source_bytes=font_bytes)
    finally:
        controls.open_current_recovery = previous
    proof_path = work / 'current-equipment-icons/source-manifest.json'
    proof = json.loads(proof_path.read_bytes())
    proof['equipment_attachments'] = attachments
    proof_path.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8')


def install(work):
    work = work_directory(work)
    path = work / 'current-equipment-icons/source-manifest.json'
    proof = json.loads(path.read_bytes())
    from official_source import OfficialSource
    if proof['manifest'] != OfficialSource().version:
        raise ValueError('Use the selected official equipment source')
    for relative, digest in proof['native_inputs'].items():
        if file_identity(ROOT / relative)['sha256'] != digest:
            raise ValueError('Native icon input changed: ' + relative)
    for row in proof['runtime_scripts'].values():
        if file_identity(ROOT / row['path'])['sha256'] != row['sha256']:
            raise ValueError('Native equipment component changed: ' + row['path'])
    plan = []
    for row in proof['outputs']:
        source, target = ROOT / row['staged']['path'], ROOT / row['path']
        if file_identity(source) != row['staged']:
            raise ValueError('Native equipment icon staging changed')
        if target.is_file() and target.read_bytes() != source.read_bytes():
            if row['previous'] is None or file_identity(target) != row['previous']:
                raise ValueError('Preserve changed native equipment icon: ' + row['path'])
        plan.append((source, target))
    for source, target in plan:
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.is_file() or target.read_bytes() != source.read_bytes():
            target.write_bytes(source.read_bytes())
    roots = {}
    for name in ('ItemIconEquip', 'MiniGemIcon', *(row['name'] for row in proof['equipment_attachments'])):
        prefab = ROOT / 'unity/Assets/Game/Resources/Equipment/Icons' / (name + '.prefab')
        from prepare_current_partner_native import documents
        docs = documents(prefab.read_text('utf-8-sig'))
        candidates = []
        for key, value in docs.items():
            owner = value.get('GameObject', {})
            if owner.get('m_Name') != name:
                continue
            transforms = [docs[component['component']['fileID']] for component in owner['m_Component']
                          if component['component']['fileID'] in docs]
            if any(fields.get('m_Father', {}).get('fileID') == 0 for component in transforms
                   for kind, fields in component.items() if kind in ('Transform', 'RectTransform')):
                candidates.append(key)
        if len(candidates) != 1:
            raise ValueError('Original equipment prefab root is ambiguous: ' + name)
        root, = candidates
        roots[name] = dict(fileID=root, guid=guid(Path(str(prefab) + '.meta')), type=3)
    config, = [row for row in proof['native_adaptations'] if row['operation'] == 'Bind the current native ItemIcon quality-background configuration.']
    attachments, = [row for row in proof['native_adaptations'] if row['operation'] == 'Bind the current native item attachment configuration and center-hint address.']
    script = ROOT / 'unity/Assets/Game/Runtime/Official/EquipmentUI/EquipmentIconAssets.cs'
    catalog = dict(m_ObjectHideFlags=0, m_CorrespondingSourceObject=dict(fileID=0), m_PrefabInstance=dict(fileID=0),
        m_PrefabAsset=dict(fileID=0), m_GameObject=dict(fileID=0), m_Enabled=1, m_EditorHideFlags=0,
        m_Script=dict(fileID=11500000, guid=guid(Path(str(script) + '.meta')), type=3),
        m_Name='EquipmentIconAssets', m_EditorClassIdentifier='', Manifest=proof['manifest'],
        Equipment=roots['ItemIconEquip'], MiniGem=roots['MiniGemIcon'], ItemConfig=config['pointer'], Attachments=attachments['pointer'],
        AttachmentAssets=[dict(Type=row['type'], AssetGuid=row['asset']['guid'], Prefab=roots[row['name']])
            for row in proof['equipment_attachments']])
    target = ROOT / 'unity/Assets/Game/Resources/Equipment/EquipmentIconAssets.asset'
    raw = native_bytes({11400000: dict(MonoBehaviour=catalog)})
    old_proof = ROOT / 'assets/reference/character-ui/equipment-icons-native-source-manifest.json'
    previous = json.loads(old_proof.read_bytes()) if old_proof.exists() else {}
    known = {row['path']: row['sha256'] for row in previous.get('installed_outputs', [])}
    if target.exists() and target.read_bytes() != raw and file_identity(target)['sha256'] != known.get(target.relative_to(ROOT).as_posix()):
        raise ValueError('Preserve changed native equipment catalog')
    target.write_bytes(raw)
    meta = Path(str(target) + '.meta')
    if not meta.exists():
        meta.write_text('fileFormatVersion: 2\nguid: ' + uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:equipment-icon-assets').hex + '\nNativeFormatImporter:\n  externalObjects: {}\n', 'utf8')
    parents = {parent for _, target in plan for parent in target.parents
        if parent.is_relative_to(ROOT / 'unity/Assets') and parent != ROOT / 'unity/Assets'}
    for parent in sorted(parents):
        folder_meta = Path(str(parent) + '.meta')
        if not folder_meta.exists():
            folder_meta.write_text('fileFormatVersion: 2\nguid: ' + uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:equipment-icons-folder:' + parent.relative_to(ROOT).as_posix()).hex
                + '\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n', 'utf8')
    proof['installed_outputs'] = [file_identity(target) for _, target in plan] + [file_identity(target), file_identity(meta)]
    proof['generator'] = file_identity(Path(__file__).resolve())
    old_proof.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8')
    print('Installed the current original equipment and mini-gem icon resource closure', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    install(args.workspace) if args.install else stage(args.workspace)
