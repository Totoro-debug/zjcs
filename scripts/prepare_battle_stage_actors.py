"""Install complete original stage monsters through the shared native actor pipeline."""
from official_source import current_version
from pathlib import Path
import json
import shutil
import subprocess
import sys

from official_apk import Apk, ROOT
from official_map_codec import unpack
from official_source import OfficialSource
from prepare_battle_skill_actor import build
from prepare_battle_scene_appearance_runtime import meta
from prepare_current_resource_inputs import prepare


def main():
    source = OfficialSource()
    assert source.version == current_version()
    entities = (3281, 3282, 3283)
    locations = {}
    with Apk.current() as apk:
        for path, obj in apk.container('config_ec'):
            name = Path(path).name
            if not name.startswith('FightMonster_'):
                continue
            raw = obj.read().m_Script.encode('utf-8', 'surrogateescape')
            try:
                rows = unpack(raw)[0]
            except Exception:
                rows = unpack(raw[2:])[0]
            for _, entity, _ in rows:
                if entity in entities:
                    assert str(entity) not in locations
                    locations[str(entity)] = 'Assets/Config/EC/' + name
    assert set(locations) == {str(entity) for entity in entities}
    cache = source.prepared_path / 'shared-battle-stage-actors'
    if not (cache / 'source-manifest.json').exists():
        prepare(cache, [f'defaultpackage_assets_prefabs_ecentity_fight_fightmonster_{entity}.bundle' for entity in entities])
    exported = cache / 'native-export-source-manifest.json'
    if not exported.exists():
        subprocess.run([sys.executable, str(ROOT / 'scripts/convert_current_resource_project.py'), '--cache', str(cache)],
            check=True, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    assert json.loads(exported.read_bytes())['completed']
    # Shader programs are immutable verified inputs shared by actors in this source.
    # The common installer checks each required original object and converted payload hash.
    shader_cache = cache / 'all-assets/windows-shaders'
    if not shader_cache.exists():
        shutil.copytree(source.prepared_path / 'native-conversion/all-assets/windows-shaders', shader_cache)
    destination = ROOT / 'unity/Assets/Official/Combat/StageActors'
    destination.mkdir(parents=True, exist_ok=True); meta(destination, folder=True)
    for entity in entities:
        build(entity, cache=cache,
            destination=destination / str(entity),
            resource_root=f'Combat/NativeMonsters/SkillActors/Stage{entity}',
            receipt_prefix=f'stage-{entity}', generator=Path(__file__),
            verify_inherited_properties=False, reuse_verified_shader=False,
            reuse_verified_playable_shader=False, isolate_animator_guids=True,
            texture_cache=source.prepared_path / 'native-conversion/all-assets/windows-textures',
            entity_paths={str(entity): locations[str(entity)]})


if __name__ == '__main__':
    main()
