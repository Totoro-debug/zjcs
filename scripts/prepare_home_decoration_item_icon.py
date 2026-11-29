"""Port the selected decoration icon without changing its original methods."""
import json
from pathlib import Path

from official_apk import ROOT
from official_source import OfficialSource
from prepare_home_auto_increase_runtime import metadata, sha


def build():
    source = OfficialSource()
    original = source.prepared_path / 'official-code/client-source/ItemIconHomeSkin.cs'
    inputs = source.verify_code_files([original])
    for path in (Path(__file__), ROOT / 'scripts/prepare_home_auto_increase_runtime.py'):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path)
    destination = ROOT / 'unity/Assets/Game/Runtime/Official/ProfessionUI/ItemIconHomeSkin.cs'
    receipt = ROOT / 'assets/reference/home-decoration-item-icon-source-manifest.json'
    previous = json.loads(receipt.read_bytes()) if receipt.is_file() else {}
    body = original.read_text('utf-8-sig').replace('\r\n', '\n')
    output = ('// Selected original decoration icon; namespace wrapper only.\n'
              'namespace Zjcs.Official.ProfessionUI\n{\n' + body + '\n}\n').encode('utf8')
    if destination.exists() and destination.read_bytes() != output:
        if previous.get('outputs', {}).get(destination.relative_to(ROOT).as_posix()) != sha(destination):
            raise ValueError('Preserve a changed decoration icon controller')
    destination.write_bytes(output)
    meta = metadata(destination)
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        outputs={path.relative_to(ROOT).as_posix(): sha(path) for path in (destination, meta)},
        adaptation='Namespace wrapper only; original serialized fields and methods unchanged.',
        scope='Original selection, wearing attachment and Clear behavior; native prefab binding and rendered integration pending.')
    receipt.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')
    print('HOME_DECORATION_ITEM_ICON_PORTED: original methods retained', flush=True)


if __name__ == '__main__':
    build()
