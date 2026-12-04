"""Verify the shared world-player view binding against the fixed current prefab."""
import hashlib
import json
from pathlib import Path

from official_apk import Apk, ROOT
from official_source import OfficialSource


def verify():
    source = OfficialSource()
    apk = Apk.current()
    if apk.version != source.version:
        raise ValueError('Use the fixed current world-player source')

    def component(root, kind):
        return next(c.component.deref() for c in root.read().m_Component if c.component.type.name == kind)

    def child(root, name):
        return next(ref.read().m_GameObject.deref() for ref in component(root, 'Transform').read().m_Children
                    if ref.read().m_GameObject.read().m_Name == name)

    player = apk.asset('prefabs_ecentity_mapworld_worldmapcharacter', '/3001.prefab')
    model = player
    for name in ('3001_view', 'Model', 'Offset', 'Player_Model_Map'):
        model = child(model, name)
    transform = component(model, 'Transform')
    offset = transform.read().m_Father.deref()
    renderer = component(model, 'MeshRenderer')
    vector = lambda v: {axis: getattr(v, axis) for axis in 'xyz'}
    values = dict(modelScale=vector(transform.read().m_LocalScale), modelOffset=vector(offset.read().m_LocalPosition),
                  sortingLayerId=renderer.read().m_SortingLayerID, nativeSortingOrder=renderer.read().m_SortingOrder)
    resource = ROOT / 'unity/Assets/Game/Resources/Map13/BaseGround/player-view.json'
    installed = json.loads(resource.read_bytes())
    if any(installed[key] != value for key, value in values.items()):
        raise ValueError('Migrate changed current world-player model binding before reuse')
    sha = lambda raw: hashlib.sha256(raw).hexdigest()
    paths = [resource, Path(__file__), ROOT / 'official-source.json', ROOT / 'scripts/official_source.py',
             ROOT / 'unity/Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapRuntime.PlayerView.cs',
             ROOT / 'unity/Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapProfile.cs']
    proof = dict(manifest=source.version, inputs={p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in paths},
        objects={name: dict(apk.provenance(obj), object_sha256=sha(obj.get_raw_data()))
                 for name, obj in dict(player=player, model=model, transform=transform, offset=offset, renderer=renderer).items()},
        fields=values, scope='Reuse the shared formal world-player model scale, offset and native sorting '
        'after exact comparison with the current 3001 prefab. Other player appearance and view components '
        'retain their existing separate source provenance.')
    target = ROOT / 'assets/reference/official-map/current-opening-island-player-view-source-manifest.json'
    target.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('Verified current initial-island shared player view binding')


if __name__ == '__main__':
    verify()
