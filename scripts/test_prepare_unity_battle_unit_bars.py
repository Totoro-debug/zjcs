from official_source import current_version
import hashlib
import json
import unittest
from pathlib import Path
from battle_hud_data import build_unit_bars_runtime

ROOT=Path(__file__).resolve().parents[1]

class BattleUnitBarRuntimeTests(unittest.TestCase):
    def test_installed_current_layouts_match_native_source_and_bindings(self):
        source_path=ROOT/'unity/Assets/Official/Combat/HUD/unit-bars.json'
        source=json.loads(source_path.read_bytes())
        proof=json.loads((ROOT/'assets/reference/battle-hud/current-unit-bars-source-manifest.json').read_bytes())
        runtime=build_unit_bars_runtime(source,manifest=proof['manifest'])
        runtime['sourceSha256']=hashlib.sha256(source_path.read_bytes()).hexdigest()
        self.assertEqual(proof['manifest'],current_version())
        self.assertEqual(len(runtime['entities']),593)
        self.assertEqual(len(source['templates']),8)
        for row in proof['outputs']:
            self.assertEqual(hashlib.sha256((ROOT/row['path']).read_bytes()).hexdigest(),row['sha256'])
        actual=json.loads((ROOT/'unity/Assets/Game/Resources/Combat/unit-bars-runtime.json').read_bytes())
        self.assertEqual(actual,runtime)
        manifest=json.loads((ROOT/'unity/Assets/Game/Resources/Combat/unit-bars-runtime-source-manifest.json').read_bytes())
        self.assertEqual(manifest['source_sha256'],runtime['sourceSha256'])
        self.assertEqual(manifest['manifest'],proof['manifest'])
        sprite_files={p['spriteFile']for e in runtime['entities']for p in e['parts']}
        catalog=(ROOT/'unity/Assets/Game/Resources/Combat/OfficialBattleHudCatalog.asset').read_text('utf-8')
        for filename in sprite_files:self.assertIn(filename,catalog)
        sample=next(e for e in runtime['entities']if e['entityId']==3100)
        orders={p['role']:p['order']for p in sample['parts']}
        self.assertLess(orders['background'],orders['HpSubSlider'])
        self.assertLess(orders['HpSubSlider'],orders['HpSlider'])
        self.assertEqual(sum(e['statusLayout']is not None for e in runtime['entities']),507)

if __name__=='__main__':unittest.main()
