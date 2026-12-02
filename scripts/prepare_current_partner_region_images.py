"""Extract the fixed-source regional NPC image table for the shared detail view."""
import argparse
import hashlib
import json
from pathlib import Path
import re

from official_apk import Apk, ROOT
from official_manifest import read_asset_manifest
from official_tables import Constructors

DATA = ROOT / 'unity/Assets/Official/Partners/UI/DetailPresentation/partner-detail-region-images.json'
RECEIPT = ROOT / 'assets/reference/current-partner-region-images-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def build():
    with Apk.current() as apk:
        code = apk.source.prepared_path / 'official-code'
        constructors = Constructors(code)
        kind, = re.findall(r'new (Tb\w+)\(loader\("npc_region_image"\)\)', constructors.source('Tables'))
        manifest = read_asset_manifest(apk.source.manifest_bytes('DefaultPackage', apk.archive))
        row, = [row for row in manifest if row['path'].casefold().endswith('/npc_region_image.g.bytes')]
        pointer, = [pointer for path, pointer in apk.container(row['bundle']) if path.casefold() == row['path'].casefold()]
        obj = pointer.deref()
        raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
        rows = constructors.table(raw, kind)
        paths = []
        for name, text in constructors.sources.items():
            if not text:
                continue
            path = code / 'common-source/Common' / (name + '.cs')
            if not path.is_file():
                path = code / 'common-source/Common.LubanGen' / (name + '.cs')
            paths.append(path)
        paths += [code / 'common-source/Common/NpcInfo.cs', code / 'launch-source/Common/RegionCodeEnum.cs']
        inputs = apk.source.verify_code_files(paths)
        for path in (Path(__file__), ROOT / 'scripts/official_tables.py', ROOT / 'scripts/official_apk.py', ROOT / 'official-source.json'):
            inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
        payload = (json.dumps(dict(manifest=apk.version, rows=rows), ensure_ascii=False, separators=(',', ':')) + '\n').encode('utf8')
        receipt = dict(manifest=apk.version, apk_sha256=apk.source.apk_sha256, inputs=inputs,
            source=apk.provenance(obj), original_payload_sha256=sha(raw), constructor=kind,
            outputs={DATA.relative_to(ROOT).as_posix(): sha(payload)},
            scope='Complete original NPC regional image configuration; preserve its resource path/GUID and the shared original region-selection implementation.')
        return payload, (json.dumps(receipt, ensure_ascii=False, indent=2) + '\n').encode('utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    data, receipt = build()
    if args.check:
        if DATA.read_bytes() != data or RECEIPT.read_bytes() != receipt:
            raise ValueError('Current NPC regional image source or payload changed')
    else:
        DATA.write_bytes(data)
        RECEIPT.write_bytes(receipt)
    print('CURRENT_PARTNER_REGION_IMAGES_VERIFIED', flush=True)
