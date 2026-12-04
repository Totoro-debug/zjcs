"""Stage original entity story operations with current native NPC configuration."""
import argparse
import json
from pathlib import Path
import shutil

from official_apk import ROOT
from prepare_current_partner_native import PartnerNativeRecovery
from prepare_current_world_camera_validation import stage_current_shared_resources
from validation_assemblies import stage_runtime_modules


def prepare(work):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    project = work / 'world-unity'
    if not (project / 'ProjectSettings').is_dir(): raise ValueError('Prepare the existing world validation project first')
    selected = stage_runtime_modules(project, ROOT / 'unity/Assets/Game/Runtime', [
        'Zjcs.Offline.World.EntityStoryOperations', 'Zjcs.Offline.World.MainlinePlayerState',
        'Zjcs.Offline.World.NativeMap14ClientEntities', 'Zjcs.Offline.State'])
    stage_current_shared_resources(project)
    source = ROOT / 'unity/Assets/Official/World/Shared/NativeEntityStoryConfigurationCurrent'
    shutil.copytree(source, project / 'Assets/Official/World/Shared/NativeEntityStoryConfigurationCurrent', dirs_exist_ok=True)
    recovery = PartnerNativeRecovery(bundle='defaultpackage_assets_prefabs_map_common_entitydisplaysworldnpc.bundle')
    root = recovery.apk.asset(recovery.bundle, '/8402_view.prefab')
    drivers = [c for c in (ref.component.deref() for ref in root.read().m_Component) if c.type.name == 'MonoBehaviour'
        and c.read(check_read=False).m_Script.read().m_ClassName == 'ECViewDriver']
    driver, = drivers
    fields = recovery.fields(driver)
    provider, = [r['data'] for r in fields['references']['RefIds'] if r['type']['class'] == 'ECWorldStageCfgConditionProvider']
    target = project / 'Assets/Resources/EntityStoryValidation/npc8402-provider.json'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(provider, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    recovery.apk.close()
    folder = project / 'Assets/Editor/EntityStoryOperationsValidation'; folder.mkdir(exist_ok=True)
    shutil.copy2(ROOT / 'scripts/fixtures/entity_story_operations_validation.cs', folder / 'EntityStoryOperationsValidation.cs')
    references = sorted(selected | {'Unity.Newtonsoft.Json', 'Config', 'UniTask'})
    (folder / 'Zjcs.Validation.EntityStoryOperations.asmdef').write_text(json.dumps(dict(
        name='Zjcs.Validation.EntityStoryOperations', includePlatforms=['Editor'], references=references), indent=2) + '\n', 'utf8', newline='\n')
    print('Staged current original entity story operation validation', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    prepare(parser.parse_args().workspace)
