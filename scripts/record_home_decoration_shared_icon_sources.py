"""Verify the historical shared icon configurations against the fixed current source."""
import hashlib
import json
from pathlib import Path
import re

from official_apk import Apk, ROOT
from official_source import OfficialSource


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    source = OfficialSource()
    previous_path = ROOT / 'assets/reference/home-currency-windows-native-source-manifest.json'
    previous = json.loads(previous_path.read_bytes())
    objects = {row['guid']: row for row in previous['objects'].values() if 'guid' in row}
    outputs = {**previous['installed_output_sha256'], **previous['reused_output_sha256']}
    assets = {}
    for relative, expected in outputs.items():
        meta_relative = relative if relative.endswith('.meta') else relative + '.meta'
        meta = ROOT / meta_relative
        if meta.is_file():
            match = re.search(r'^guid: ([a-f0-9]{32})$', meta.read_text('utf-8-sig'), re.M)
            if match:
                assets[match[1]] = meta_relative[:-5]
    records = []
    with Apk.current() as apk:
        candidates = apk.objects('defaultpackage_assets_scriptableconfig_modules_itemicon.bundle')
        for name, key in (('ItemIconConfig', 'icon_config'), ('ItemIconAttachmentConfig', 'attachment_config')):
            obj, = [row for row in candidates if row.type.name == 'MonoBehaviour' and row.read(check_read=False).m_Name == name]
            current = apk.provenance(obj)
            raw_hash = hashlib.sha256(obj.get_raw_data()).hexdigest()
            old = objects[previous[key]['guid']]
            if raw_hash != old['original_sha256'] or current['bundle_hash'] != old['source']['bundle_hash']:
                raise ValueError('Migrate changed current decoration icon configuration: ' + name)
            path = assets[previous[key]['guid']]
            for relative in (path, path + '.meta'):
                if relative in outputs and sha(ROOT / relative) != outputs[relative]:
                    raise ValueError('Preserve changed shared icon asset: ' + relative)
            records.append(dict(name=name, current=current, object_sha256=raw_hash, historical_source=old['source'],
                pointer=previous[key], installed_outputs={relative: sha(ROOT / relative) for relative in (path, path + '.meta')}))
    code = source.prepared_path / 'official-code/client-source'
    inputs = source.verify_code_files([code / (name + '.cs') for name in ('ItemIconConfig', 'ItemIconAttachmentConfig')])
    for path in (Path(__file__), previous_path):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path)
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, configurations=records,
        scope='Historical quality-frame and attachment configuration objects/bundle are byte-identical to the fixed current source; historical referenced assets retain their existing source records. Complete decoration window/scene acceptance remains separate.')
    (ROOT / 'assets/reference/home-decoration-shared-icon-source-manifest.json').write_text(
        json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('HOME_DECORATION_SHARED_ICON_CONFIGURATIONS_VERIFIED', len(records))


if __name__ == '__main__':
    main()
