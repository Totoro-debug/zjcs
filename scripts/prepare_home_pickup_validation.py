"""Reuse the common native building harness to exercise formal Home pickups."""
import argparse
import json
from pathlib import Path
from official_apk import ROOT
from prepare_partner_roster_ui import method
from validation_workspace import require_temporary_unity_project


def prepare(project):
    project = require_temporary_unity_project(project)
    base = ROOT / 'unity/Assets/Game/Validation/HomeDiningTable/HomeDiningTableRuntimeValidation.cs'
    text = method(base.read_text('utf8'), 'private static IEnumerator RunChecks()',
                  'private static IEnumerator RunChecks() { return RunPickupChecks(); }')
    text = text.replace('public static class HomeDiningTableRuntimeValidation', 'public static partial class HomePickupRuntimeValidation')
    text = text.replace('HomeDiningTableRuntimeValidation', 'HomePickupRuntimeValidation')
    text = text.replace('ZJCS_DINING_PROJECT', 'ZJCS_PICKUP_PROJECT').replace('HOME_DININGTABLE_', 'HOME_PICKUP_')
    text = text.replace('--zjcs-validate-home-diningtable', '--zjcs-validate-home-pickups').replace('diningtable-result.json', 'pickup-result.json')
    # Partial declarations share these imports with neither file nor assembly.
    imports = '\n'.join(line for line in text.splitlines() if line.startswith('using ')) + '\n'
    text = text.replace('states, notice, UnlockCommunication story, mask, repair effect, persistence, NPC bubble tip, dialogue acknowledge, TipDots, FunctionLimit 57, and all 6 skins verified.',
                        'formal Home pickup hierarchy, native raycast claims, exact rewards and cold restoration verified.')
    checks = (ROOT / 'scripts/fixtures/home_pickups_runtime_validation.cs').read_text('utf8')
    folder = project / 'Assets/Editor/HomePickupValidation'; folder.mkdir(parents=True, exist_ok=True)
    (folder / 'HomePickupRuntimeValidation.cs').write_text(text, 'utf8', newline='\n')
    (folder / 'HomePickupChecks.cs').write_text(imports + checks, 'utf8', newline='\n')
    definition = json.loads((base.parent / 'Zjcs.Validation.HomeDiningTable.asmdef').read_bytes())
    definition['name'] = 'HomePickupValidation'; definition['includePlatforms'] = ['Editor']
    definition['references'] += ['Zjcs.Official.HomeRandomRewardItems', 'spine-csharp']
    (folder / 'HomePickupValidation.asmdef').write_text(json.dumps(definition, indent=2) + '\n', 'utf8', newline='\n')
    print('Prepared formal Home pickup runtime verification:', folder)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project', required=True, type=Path)
    prepare(parser.parse_args().project)
