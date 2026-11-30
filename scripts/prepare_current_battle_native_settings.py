"""Install the current official native entity-pool setting without changing its format."""
import json
from pathlib import Path

from official_apk import Apk, ROOT
from official_tables import Constructors
from prepare_battle_scene_appearance_runtime import identity, write_changed


def build():
    with Apk.current() as apk:
        code = apk.source.prepared_path / 'official-code'
        source, = (pointer.deref() for path, pointer in apk.container('config_luban')
                   if path.endswith('/game_settings.g.bytes'))
        raw = source.read().m_Script.encode('utf-8', 'surrogateescape')
        table = code.parent / 'official-data/game_settings.g.bytes'
        assert raw == table.read_bytes(), 'Current game settings differ from the original bundle'
        decoder = Constructors(code)
        settings = decoder.table(raw, 'TbGameSettings')
        flag = settings['ECIsUseGameObjectPool']
        assert type(flag) is bool
        output = ROOT / 'unity/Assets/Game/Resources/Combat/hit-native-settings.json'
        previous = json.loads(output.read_bytes())
        assert set(previous) == {'manifest', 'ECIsUseGameObjectPool'}
        write_changed(output, json.dumps(dict(manifest=apk.source.version,
            ECIsUseGameObjectPool=flag), indent=2) + '\n')
        metadata = Path(str(output) + '.meta')
        # Preserve the installed Unity identity and importer.
        metadata.write_bytes(metadata.read_bytes().replace(b'\r\n', b'\n'))
        schemas = []
        for name, body in decoder.sources.items():
            if not body:
                continue
            path = code / 'common-source/Common' / (name + '.cs')
            if not path.exists():
                path = code / 'common-source/Common.LubanGen' / (name + '.cs')
            if path.exists():
                schemas.append(identity(path))
        proof = dict(manifest=apk.source.version, apk_sha256=apk.source.apk_sha256,
            input=dict(**identity(table), original=apk.provenance(source)),
            code_manifest=identity(code.parent / 'code-manifest.json'),
            schemas=schemas, decoder=identity(ROOT / 'scripts/official_tables.py'),
            generator=identity(Path(__file__)), outputs=[identity(output), identity(metadata)],
            format=dict(previous=sorted(previous), current=['ECIsUseGameObjectPool', 'manifest'], changed=False),
            operation='Copy the current official pool flag in the existing JSON format and retain the Unity GUID.')
        receipt = ROOT / 'assets/reference/battle-animation/current-native-settings-source-manifest.json'
        write_changed(receipt, json.dumps(proof, ensure_ascii=False, indent=2) + '\n')
        print('Current official native settings installed:', flag)


if __name__ == '__main__':
    build()
