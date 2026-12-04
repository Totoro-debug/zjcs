"""Recover selected current UI roots with the shared original-field restorer."""
import json
from pathlib import Path

from current_component_records import ComponentRecords
from home_native_cache_verification import code_receipt_matches
from official_apk import Apk
from official_source import OfficialSource
from prepare_current_battle_hud import identity, work_directory
from prepare_current_partner_native import PartnerNativeRecovery, documents


def recover_roots(work, roots, *, folder_name, code_paths=(), generator=None):
    work = work_directory(work)
    folder = work / folder_name
    if folder.parent != work or folder_name in ('', '.', '..') or folder.is_symlink() or folder.is_junction():
        raise ValueError('Use one recovery folder inside the validation workspace')
    roots = tuple(roots)
    if not roots or len({name for name, _, _ in roots}) != len(roots):
        raise ValueError('Select unique original UI roots')
    source = OfficialSource()
    code_inputs = source.verify_code_files(code_paths) if code_paths else {}
    cache = source.prepared_path / 'native-conversion'
    checkpoint_path = cache / 'native-export-source-manifest.json'
    checkpoint = json.loads(checkpoint_path.read_bytes())
    if (checkpoint['manifest'] != source.version
            or checkpoint['input_manifest_sha256'] != identity(cache / 'source-manifest.json')['sha256']
            or not code_receipt_matches(source.prepared_path / 'code-manifest.json',
                                        checkpoint['code_manifest_sha256'], source.version)):
        raise ValueError('Current UI export differs from its original inputs')
    needed = {'ExportedProject/Assets/' + path + suffix
              for _, _, path in roots for suffix in ('', '.meta')}
    verified = {row['path']: row['sha256'] for row in checkpoint['outputs'] if row['path'] in needed}
    if needed != verified.keys():
        raise ValueError('Export missing original UI inputs: ' + str(sorted(needed - verified.keys())))
    folder.mkdir(exist_ok=True)
    index = cache / 'component-fields-all/source-manifest.json'
    index_identity = identity(index)
    bundles = {bundle for _, bundle, _ in roots}
    selected_path = folder / 'component-index.json'
    selected = json.loads(selected_path.read_bytes()) if selected_path.is_file() else None
    if selected is None or selected['source'] != index_identity or selected['bundles'] != sorted(bundles):
        reader = ComponentRecords(index)
        records = [row for row in reader.selected(lambda _: True) if row['bundle'] in bundles]
        if reader.metadata['manifest'] != source.version or identity(index) != index_identity:
            raise ValueError('Current UI component recovery source changed')
        selected = dict(source=index_identity, bundles=sorted(bundles), records=records)
        selected_path.write_text(json.dumps(selected, ensure_ascii=False) + '\n', encoding='utf8')
    # The full export may still be incomplete. Only the individually verified
    # roots are consumed, and recover() checks their complete hierarchy/fields.
    recovery = object.__new__(PartnerNativeRecovery)
    recovery.cache = cache
    recovery.native = cache / 'native-export/ExportedProject/Assets'
    recovery.export_name = 'native-export'
    recovery.native_verified = verified
    recovery.field_cache = cache / 'component-fields-all'
    recovery.schema_managed = cache / 'inputs/Managed'
    recovery.cached = {row['cab'].lower() + ':' + row['path_id']: row for row in selected['records']}
    recovery.typed, recovery.schemas = {}, None
    recovery.bundle, recovery.objects, recovery.outputs = '', [], []
    recovery.proof = dict(manifest=source.version, apk_sha256=source.apk_sha256,
        generator=identity(Path(generator) if generator else Path(__file__)),
        shared_recovery_generator=identity(Path(__file__)), component_cache=identity(selected_path),
        native_checkpoint=identity(checkpoint_path), original_code_inputs=code_inputs,
        global_export_complete=False, prefabs=[],
        scope='Selected original hierarchy and fields only; runtime binding and installation remain pending.')
    recovery.apk = Apk.current()
    try:
        for name, bundle, relative in roots:
            original, = [pointer.deref() for address, pointer in recovery.apk.container(bundle)
                         if address == 'Assets/' + relative and pointer.deref().type.name == 'GameObject']
            native = recovery.native / relative
            docs = documents(native.read_text('utf-8-sig'))
            root, = [key for key, row in docs.items() if 'GameObject' in row
                     and row['GameObject']['m_Name'] == original.read().m_Name
                     and not next(iter(docs[row['GameObject']['m_Component'][0]['component']['fileID']].values()))['m_Father']['fileID']]
            recovery.recover(name, folder, bundle=bundle, native_relative=relative,
                             source_root=original, native_root_id=root)
        recovery.finalize()
        proof = recovery.proof
        proof['native_inputs'] = [identity(cache / 'native-export' / path) for path in sorted(verified)]
        proof['unresolved'] = {key: value for _, _, data, _ in recovery.outputs
                               for key, value in data['unresolved'].items()}
        (folder / 'source-manifest.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
        print('CURRENT_UI_ROOTS_RECOVERED:', len(roots), '; unresolved source references:', len(proof['unresolved']), flush=True)
        return folder
    finally:
        recovery.apk.close()
