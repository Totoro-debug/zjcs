"""Verify current initial-island monster model coverage and stage its rendered fixture."""
from official_source import current_version
import argparse
import json
from pathlib import Path
import re
import shutil

from official_apk import Apk, ROOT
from official_ec_codec import Formats
from official_map_codec import entities, unpack
from official_tables import Constructors
from prepare_current_world_monster_model import check, encoded, receipt, sha, workspace

RECEIPT = ROOT / 'assets/reference/official-map/current-island-monster-models-source-manifest.json'


def build():
    with Apk.current() as apk:
        if apk.version != current_version(): raise ValueError('Pinned current source required')
        code = apk.source.prepared_path / 'official-code'
        enum = code / 'common-source/Common/MapEntityWorldStageType.cs'
        kinds = {name: int(value) for name, value in re.findall(r'\b(\w+) = (\d+)', enum.read_text('utf-8-sig'))}
        selected = {kinds[name] for name in ('NormalMonster', 'EliteMonster', 'BossMonster', 'GodMonster', 'Camp')}
        inputs = {}; constructors, formats = Constructors(code), Formats(code)
        def raw(bundle, suffix):
            obj = apk.asset(bundle, suffix); value = obj.read().m_Script
            value = value if isinstance(value, bytes) else value.encode('utf8', 'surrogateescape')
            inputs[suffix] = dict(source=apk.provenance(obj), payload_sha256=sha(value))
            return value
        stages = {row['Id']: row for row in constructors.table(raw('config_luban', '/stage.g.bytes'), 'TbStageInfo')}
        placed = {row['id']: row for row in entities(raw('config_mapinfowrap', '/mapinfowrap_10.g.bytes'))['entities'] if row['type'] in selected}
        bindings, required = [], set()
        for parent, identity, components in unpack(raw('config_ec', '/map_10.g.bytes'))[0]:
            if identity not in placed: continue
            for name, payload in components:
                if not name.endswith('LoStageBehStageComponent'): continue
                ids = formats.component('LoStageBehStageComponent', payload)['StageIds']; monsters = set()
                for stage in ids:
                    if stage <= 0: continue
                    info = stages[stage]
                    if not info['WaveMonsterIds']: raise ValueError('Resolve original fixed roster: ' + str(stage))
                    monsters.update(monster for wave in info['WaveMonsterIds'] for monster in wave)
                required.update(monsters)
                bindings.append(dict(PlacementId=identity, EntityClassId=placed[identity]['entity'],
                    Region=placed[identity]['region'], StageIds=ids, MonsterIds=sorted(monsters)))
        if {row['PlacementId'] for row in bindings} != set(placed): raise ValueError('Original island monster placement coverage differs')
        models = []
        for monster in sorted(required):
            check(monster); proof = json.loads(receipt(monster).read_bytes())
            models.append(dict(MonsterId=monster, TempEntityId=proof['table']['row']['TempEntityId'], Resource=proof['resource'],
                Receipt=receipt(monster).relative_to(ROOT).as_posix(), ReceiptSha256=sha(receipt(monster).read_bytes())))
        return dict(Manifest=apk.version, MapClassId=10, Inputs=inputs,
            Code=apk.source.verify_code_files([enum, code / 'common-source/Common/StageInfoParser.cs',
                code / 'common-source/Common/StageMonsterArrayInfoParser.cs']),
            DecoderSources={name: sha(text.encode('utf8')) for name, text in constructors.sources.items()},
            Formatters={path.relative_to(ROOT).as_posix(): sha(path.read_bytes()) for path in set(formats.sources.values())},
            Tools={path.relative_to(ROOT).as_posix(): sha(path.read_bytes()) for path in
                (Path(__file__), ROOT / 'scripts/official_ec_codec.py', ROOT / 'scripts/official_map_codec.py', ROOT / 'scripts/official_tables.py')},
            Placements=bindings, Models=models,
            Scope='Current original native model coverage for normal, elite, boss, god and camp stages. '
                'Full world-entity hierarchies, map lifecycle, interaction rules and plots are separate consumers.')


def stage(work, proof):
    work = workspace(work); project = work / 'world-unity'
    lock = project / 'Temp/UnityLockfile'
    if lock.exists():
        with lock.open('r+b'): pass
    for model in proof['Models']:
        record = json.loads((ROOT / model['Receipt']).read_bytes())
        for relative, digest in record['outputs'].items():
            source = ROOT / relative
            if sha(source.read_bytes()) != digest: raise ValueError('Changed installed model: ' + relative)
            target = project / relative.removeprefix('unity/'); target.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(source, target)
    (work / 'island-native-model-cases.json').write_text(encoded(proof), 'utf8', newline='\n')
    folder = project / 'Assets/Editor/NativeWorldMonsterModelValidation'; folder.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / 'scripts/fixtures/native_world_monster_model_validation.cs', folder / 'NativeWorldMonsterModelValidation.cs')
    (folder / 'NativeWorldMonsterModelValidation.asmdef').write_text(encoded(dict(name='Zjcs.Validation.NativeWorldMonsterModel',
        includePlatforms=['Editor'], references=['Zjcs.Presentation.World', 'Zjcs.Offline.NativeSpine', 'spine-unity', 'spine-csharp',
            'Unity.RenderPipelines.Universal.Runtime'])), 'utf8', newline='\n')
    print('Staged NativeWorldMonsterModelValidation.Run for the current island model set')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--validation-workspace', type=Path)
    args = parser.parse_args(); proof = build()
    if args.write: RECEIPT.write_text(encoded(proof), 'utf8', newline='\n')
    elif json.loads(RECEIPT.read_bytes()) != proof: raise ValueError('Current island monster model coverage differs')
    if args.validation_workspace: stage(args.validation_workspace, proof)
    print('Verified current initial-island native monster model coverage:', len(proof['Models']))
