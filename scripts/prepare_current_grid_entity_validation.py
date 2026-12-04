"""Overlay the selected current grid outputs into an isolated Unity fixture."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

from official_source import ROOT
from prepare_battle_grid_entity_validation import prepare as prepare_base


def prepare(work):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').is_file()
    project = work / 'movement-effects-unity'
    if not project.is_dir():
        prepare_base(work)
    editor = 'unity/Assets/Game/Editor/BattleStatusPlayables'
    head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT).decode().strip()
    paths = subprocess.check_output(['git', 'ls-tree', '-r', '--name-only', head, '--', editor], cwd=ROOT).decode().splitlines()
    for name in paths:
        target = project / Path(name).relative_to('unity')
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(subprocess.check_output(['git', 'show', head + ':' + name], cwd=ROOT))
    plan = json.loads((work / 'grid-installation-plan.json').read_bytes())
    for row in plan['outputs']:
        source = work / 'staged' / row['path']
        assert hashlib.sha256(source.read_bytes()).hexdigest() == row['sha256']
        target = project / Path(row['path']).relative_to('unity')
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    main = project / 'Assets/Game/Editor/BattleStatusPlayables/OfficialBattleStatusPlayableAcceptance.cs'
    raw = main.read_text(encoding='utf-8-sig')
    before = 'IEnumerator steps = scope.Steps();'
    assert raw.count(before) == 1
    raw = raw.replace(before, 'IEnumerator steps = scope.CurrentGridSteps();').replace('+ 180);', '+ 360);')
    main.write_text(raw, encoding='utf-8')
    shutil.copy2(ROOT / 'scripts/fixtures/current_grid_entity_validation.cs', main.with_name('CurrentGridEntityValidation.cs'))
    definition = main.with_name('Zjcs.Editor.BattleStatusPlayables.asmdef')
    assembly = json.loads(definition.read_bytes())
    assembly['references'].append('Zjcs.Offline.World.NativeMap14EntityLifecycle')
    assembly['references'].append('Zjcs.Official.EntityActions')
    definition.write_text(json.dumps(assembly, indent=2) + '\n', encoding='utf-8')
    # A concurrent equipment migration may not yet have committed its new
    # ScriptableObject type. The unrelated runtime assembly still needs it to
    # compile; copy the real dependency into this isolated project only.
    dependency = 'unity/Assets/Game/Runtime/Official/EquipmentUI/EquipmentIconAssets.cs'
    target = project / Path(dependency).relative_to('unity')
    if not target.exists():
        raw = (ROOT / dependency).read_bytes()
        target.write_bytes(raw)
        (work / 'fixture-compile-dependency.json').write_text(json.dumps(
            dict(path=dependency, sha256=hashlib.sha256(raw).hexdigest()), indent=2) + '\n', encoding='utf-8')
    print(project.as_posix())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    prepare(parser.parse_args().work)
