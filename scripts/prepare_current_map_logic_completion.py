"""Restore the full current logic-tag table for original completion conditions."""
import argparse
import hashlib
import json
from pathlib import Path
import re

from official_apk import Apk, ROOT
from official_tables import Constructors
from prepare_unity_map13_sources import meta

DEST = ROOT / 'unity/Assets/Official/World/Shared/NativeMapLogicCompletionCurrent'
RECEIPT = ROOT / 'assets/reference/official-map/current-map-logic-completion-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def build(work):
    if not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    with Apk.current() as apk:
        constructors = Constructors(apk.source.prepared_path / 'official-code')
        name, = re.findall(r'new TbMapLogicEntityTagInfo\(loader\("([^"]+)"\)\)', constructors.source('Tables'))
        bundle = 'config_luban_' + name.rsplit('/', 1)[0].replace('/', '_').lower() if '/' in name else 'config_luban'
        obj = apk.asset(bundle, '/' + name + '.g.bytes')
        raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
        rows = constructors.table(raw, 'TbMapLogicEntityTagInfo')
        island = ROOT / 'unity/Assets/Official/World/Map/10/Resources/Map10/stories.json'
        actual = [row for row in rows if row['MapClass'] == 10]
        expected = json.loads(island.read_bytes())['mapLogicTags']
        if sorted(actual, key=lambda row: row['LogicId']) != sorted(expected, key=lambda row: row['LogicId']):
            raise ValueError('The island logic tags differ from the full current table')
        folder = DEST / 'Resources/MainlineSharedWorld/MapLogicCompletion'
        folder.mkdir(parents=True, exist_ok=True)
        table = folder / 'map-logic-tags.bytes'
        catalog = folder / 'catalog.json'
        resources = {
            table: raw,
            catalog: (json.dumps(dict(Manifest=apk.version, Resource='MainlineSharedWorld/MapLogicCompletion/map-logic-tags',
                OriginalPath='Config/Luban/' + name + '.g.bytes', Sha256=sha(raw)), indent=2) + '\n').encode()
        }
        for path, payload in resources.items():
            if path.exists() and path.read_bytes() != payload:
                previous = json.loads(RECEIPT.read_bytes())['outputs'] if RECEIPT.exists() else {}
                if sha(path.read_bytes()) != previous.get(path.relative_to(ROOT).as_posix()):
                    raise ValueError('Preserve modified original logic-tag resource: ' + str(path))
            path.write_bytes(payload)
            meta(path)
        parent = folder
        while parent.is_relative_to(DEST):
            meta(parent, folder=True)
            parent = parent.parent
        paths = [apk.source.prepared_path / 'official-code/common-source/Common' / (name + '.cs') for name in (
            'MapLogicEntityTagInfo', 'MapLogicEntityTagInfoParser', 'MapLogicEntityEndByTagCondition',
            'MapLogicEntityEndCondition', 'BlackboardDataKeyMapLogicEntityEnd', 'Player')]
        code = apk.source.verify_code_files(paths)
        code[Path(__file__).relative_to(ROOT).as_posix()] = sha(Path(__file__).read_bytes())
        outputs = {path.relative_to(ROOT).as_posix(): sha(path.read_bytes()) for path in DEST.rglob('*') if path.is_file()}
        outputs[Path(str(DEST) + '.meta').relative_to(ROOT).as_posix()] = sha(Path(str(DEST) + '.meta').read_bytes())
        adapters = {relative: sha((ROOT / relative).read_bytes()) for relative in (
            'unity/Assets/Game/Runtime/Offline/World/MainlinePlayerState/MainlineMapLogicCompletion.cs',
            'unity/Assets/Game/Runtime/Offline/World/MainlinePlayerState/MainlineSharedPlayerProjection.cs',
            'unity/Assets/Game/Runtime/Offline/World/MainlinePlayerState/MainlineSharedWorldStateModule.cs')}
        proof = dict(adapters=adapters, manifest=apk.version, source=apk.provenance(obj), original_path='Config/Luban/' + name + '.g.bytes',
            payload_sha256=sha(raw), source_rows=len(rows), verified_code=code, outputs=outputs,
            operation='Keep the entire original tag table and original parser. Translate saved placement receipts to their recorded original tags; preserve explicit tag records. '
                'Publish through the original player blackboard methods and evaluate the original MapLogicEntityEndByTagCondition against that same player.')
        RECEIPT.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
        print('Restored complete current logic-tag table:', len(rows), 'rows', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', required=True, type=Path)
    build(parser.parse_args().workspace.resolve())
