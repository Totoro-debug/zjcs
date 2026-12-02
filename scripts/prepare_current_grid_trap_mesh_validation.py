"""Prepare scoped Unity import and native trap playback for the changed Mesh layout."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import struct
from pathlib import Path

from official_apk import ROOT
from prepare_battle_grid_entity_validation import prepare as prepare_grid
from refresh_current_weapon_meshes import documents


def prepare(work, reuse=False):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve() and (work / '.zjcs-validation.json').is_file()
    project = work / 'movement-effects-unity' if reuse else prepare_grid(work)
    assert project.is_dir()
    # The shared helper snapshots committed runtime code. Supply the real asset
    # type referenced by its equipment window runtime from the current checkout.
    supplemental = []
    for suffix in ('', '.meta'):
        name = 'Assets/Game/Runtime/Official/EquipmentUI/EquipmentIconAssets.cs' + suffix
        path = ROOT / 'unity' / name
        assert path.is_file(), path
        shutil.copy2(path, project / name)
        supplemental.append(dict(path='unity/' + name, sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    mesh = 'Assets/Official/Combat/GridEntities/Resources/Combat/GridEntities/Effect/models/SM_Common_Zhh_002.asset'
    source = ROOT / 'unity' / mesh
    shutil.copy2(source, project / mesh)
    fields = next(iter(documents(source.read_bytes()).values()))['Mesh']
    vertex = fields['m_VertexData']
    raw = bytes.fromhex(vertex['_typelessdata'])
    count = int(vertex['m_VertexCount'])
    assert len(raw) == count * 32 and int(fields['m_IndexFormat']) == 0

    def vectors(offset, keys):
        return [dict(zip(keys, struct.unpack_from('<' + 'f' * len(keys), raw, i * 32 + offset))) for i in range(count)]

    index_bytes = bytes.fromhex(fields['m_IndexBuffer'])
    expected = dict(positions=vectors(0, 'xyz'), normals=vectors(12, 'xyz'), uv=vectors(24, 'xy'),
        triangles=list(struct.unpack('<' + 'H' * (len(index_bytes) // 2), index_bytes)))
    target = project / 'Assets/Resources/CurrentTrapMeshExpected.json'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(expected), encoding='utf-8')
    editor = project / 'Assets/Game/Editor/BattleStatusPlayables'
    fixture = ROOT / 'scripts/fixtures/current_grid_trap_mesh_validation.cs'
    shutil.copy2(fixture, editor / 'CurrentTrapMeshValidation.cs')
    main = editor / 'OfficialBattleStatusPlayableAcceptance.cs'
    text = main.read_text(encoding='utf-8-sig')
    assert text.count('scope.Steps()') + text.count('scope.CurrentTrapMeshSteps()') == 1
    text = text.replace('scope.Steps()', 'scope.CurrentTrapMeshSteps()')
    text = text.replace('Original status playable integration passed: real manager/pools/center, stack begin/stay/end order, deferred stops, retained stack history, source/target and group partitioning, equal priorities, strongest eligible resume, non-resuming interruption and native particle raster.',
        'Current trap Mesh scoped integration completed.')
    main.write_text(text, encoding='utf-8')
    # This project exercises no save API. Give any engine-local persistent data
    # an independent application identity as well.
    settings = project / 'ProjectSettings/ProjectSettings.asset'
    text = settings.read_text(encoding='utf-8-sig')
    text = re.sub(r'(?m)^  companyName:.*$', '  companyName: ZjcsValidation', text)
    text = re.sub(r'(?m)^  productName:.*$', '  productName: CurrentGridTrapMesh_' + work.name.rsplit('-', 1)[-1], text)
    settings.write_text(text, encoding='utf-8')
    proof = dict(mesh=dict(path='unity/' + mesh, sha256=hashlib.sha256(source.read_bytes()).hexdigest()),
        fixture=dict(path=fixture.relative_to(ROOT).as_posix(), sha256=hashlib.sha256(fixture.read_bytes()).hexdigest()),
        supplemental_runtime_inputs=supplemental,
        scope='Unity Mesh import and full current vertex/index data; actual trap prefab/manager, isolated renderer raster and original pool cleanup. No save loading/writing or real input.')
    (work / 'current-grid-trap-validation-input.json').write_text(json.dumps(proof, indent=2) + '\n', encoding='utf-8')
    print(project, flush=True)
    return project


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--reuse-prepared', action='store_true')
    args = parser.parse_args()
    prepare(args.work, args.reuse_prepared)
