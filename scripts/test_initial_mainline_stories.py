"""Check the recovered onboarding closure and its official input receipts."""
import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'unity/Assets/Official/Home/Source/initial-mainline-stories.json'


class InitialMainlineSourceTests(unittest.TestCase):
    def assert_input_identity(self, name, expected):
        path = ROOT / name
        prefix = '.tools/source-packages/current/'
        version = json.loads((ROOT / 'official-source.json').read_bytes())['active']
        if not path.exists() and name.startswith(prefix + version + '/'):
            path = ROOT / (prefix + name[len(prefix + version + '/'):])
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        if digest != expected and path.suffix == '.json' and (
                name.startswith(prefix) or name.startswith('assets/reference/')):
            # Cache relocation rewrote only paths in JSON receipts. The entire
            # original byte hash must still be reconstructed, including nested
            # receipt identities; changed assets or implementation never qualify.
            restored = raw.replace(prefix.encode(), (prefix + version + '/').encode())
            digest = hashlib.sha256(restored).hexdigest()
        self.assertEqual(digest, expected, name)

    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(SOURCE.read_bytes())

    def test_input_and_output_identity(self):
        proof = json.loads((ROOT / 'assets/reference/character-creation/initial-mainline-source-manifest.json').read_bytes())
        config = json.loads((ROOT / 'official-source.json').read_bytes())
        self.assertEqual(proof['manifest'], config['active'])
        self.assertEqual(hashlib.sha256(SOURCE.read_bytes()).hexdigest(), proof['output']['sha256'])
        for path, digest in proof['sources'].items():
            with self.subTest(path=path):
                self.assert_input_identity(path, digest)

    def test_graph_and_dialogue_closure(self):
        self.assertEqual(set(self.data['graphs']), set(self.data['serverRecords']))
        for name, graph in self.data['graphs'].items():
            nodes = graph['nodes']
            self.assertEqual(sum(n['_type'] == 'StartStoryNode' for n in nodes.values()), 1)
            for node in nodes.values():
                for port in node['ports'].values():
                    for link in port['connections']:
                        self.assertIn(link['node'], nodes)
                        self.assertIn(link['port'], nodes[link['node']]['ports'])
                if node['_type'] in ('DialogNode', 'OptionDialogNode'):
                    self.assertIn(str(node['DialogId']), self.data['dialogues'][name])
            for rows in self.data['dialogues'].get(name, {}).values():
                for row in rows:
                    self.assertIn(f"dialog_{name}_{row['Id']}_{row['Order']}", self.data['localization'])

    def test_weapon_choices_and_island_prerequisite(self):
        graph = self.data['graphs']['InitialWeapon']['nodes']
        choice, = [n for n in graph.values() if n['_type'] == 'OptionDialogNode']
        reward_ids = {r['Id'] for r in self.data['fixedRewards']}
        for index, weapon in enumerate((201, 200)):
            node = graph[choice['ports'][f'Options {index}']['connections'][0]['node']]
            self.assertEqual(node['_type'], 'ChooseInitialWeaponNode')
            self.assertEqual(node['WeaponType'], weapon)
            reward = graph[node['ports']['Exit']['connections'][0]['node']]
            self.assertIn(reward['AwardId'], reward_ids)
        condition, = [n for n in self.data['graphs']['FirstEnterMap']['nodes'].values()
                      if n['_type'] == 'PlayerConditionNode']
        self.assertEqual(json.loads(condition['Param'])['StoryKey'], 'FirstEquipSkill')
        order = [r['StoryName'] for r in sorted(self.data['storyRows'], key=lambda r: r['Order'])]
        self.assertEqual(order, ['FirstStory', 'RepaireFurniture2', 'InitialWeapon',
                                 'FirstWearEquip', 'FirstEquipSkill', 'FirstEnterMap', 'FirstBattle'])

    def test_home_actor_binding_closure(self):
        proof = json.loads((ROOT / 'assets/reference/character-creation/home-forced-story-actions-source-manifest.json').read_bytes())
        actor_path = ROOT / proof['output']['path']
        actors = json.loads(actor_path.read_bytes())
        self.assertEqual(proof['manifest'], json.loads((ROOT / 'official-source.json').read_bytes())['active'])
        self.assertEqual(hashlib.sha256(actor_path.read_bytes()).hexdigest(), proof['output']['sha256'])
        for path, digest in proof['sources'].items():
            with self.subTest(path=path):
                self.assert_input_identity(path, digest)
        for story in ('FirstStory', 'RepaireFurniture2'):
            for node in self.data['graphs'][story]['nodes'].values():
                if node['_type'] in ('HomePlayerPlayActionNode', 'HomeNPCPlayActionNode'):
                    kind = 'Player' if node['_type'] == 'HomePlayerPlayActionNode' else 'Npc'
                    self.assertIn(node['BehaviourType'], actors['behaviours'][kind])
        anchor = actors['anchors']['player_wake_point']
        for name, clip in (('StoryStun', 'home/wakeUp_02'), ('StoryWakeUp', 'home/wakeUp_01')):
            guid = actors['behaviours']['Player'][name]['graphGuid']
            self.assertIn(guid, [row['ActionGraphProxy']['mAssetGuid'] for row in anchor['BehaviourActionBindings']
                                if row['BehaviourId'] == name])
            motions = [node['_clipName'] for node in actors['graphs'][guid]['nodes'].values()
                       if node['_type'] == 'ActionPlayOverrideClipNode']
            self.assertEqual(motions, [clip])
        for graph in actors['graphs'].values():
            for node in graph['nodes'].values():
                for port in node['ports'].values():
                    for link in port['connections']:
                        self.assertIn(link['node'], graph['nodes'])
                        self.assertIn(link['port'], graph['nodes'][link['node']]['ports'])

    def test_home_and_world_model_source_identity(self):
        receipt = json.loads((ROOT / 'assets/reference/character-creation/home-actor-models-source-manifest.json').read_bytes())
        self.assertEqual(receipt['manifest'], json.loads((ROOT / 'official-source.json').read_bytes())['active'])
        for path, digest in {**receipt['sources'], **receipt['outputs']}.items():
            with self.subTest(path=path):
                self.assert_input_identity(path, digest)
        models = {name: json.loads((ROOT / 'unity/Assets/Official/Home/Source' / (name + '-source.json')).read_bytes())
                  for name in receipt['models']}
        player = models['PlayerModel_Home']['nodes'][0]
        appearance, = [row for row in player['components'] if row['type'] == 'AppearanceSystem.PlayerAnimatorAppearance']
        self.assertEqual(appearance['fields']['PlayerPhase'], 3)
        self.assertEqual(appearance['fields']['AppendSkinType'], 2)
        skeletons = []
        for name in ('HomeNpcModel_8402', 'WorldNpc_8402'):
            model, = [node for node in models[name]['nodes'] if node['name'] == 'NpcModel_8402']
            skeleton, = [row for row in model['components'] if row['type'] == 'Spine.Unity.SkeletonMecanim']
            self.assertEqual(skeleton['fields']['initialSkinName'], 'body_8402')
            dependency, = [row for row in receipt['models'][name]['external_references'].values()
                if any(binding['owner'] == skeleton['source']['path_id'] and binding['field'] == 'skeletonDataAsset'
                       for binding in row['bindings'])]
            skeletons.append((dependency['source']['bundle'], dependency['source']['path_id'], dependency['payload_sha256']))
        self.assertEqual(*skeletons, 'Home and formal world NPC share the same verified original skeleton asset')

    def test_home_animator_and_forced_motion_identity(self):
        receipt = json.loads((ROOT / 'assets/reference/character-creation/home-animators-source-manifest.json').read_bytes())
        self.assertEqual(receipt['manifest'], json.loads((ROOT / 'official-source.json').read_bytes())['active'])
        for path, digest in {**receipt['sources'], **receipt['outputs']}.items():
            with self.subTest(path=path):
                self.assert_input_identity(path, digest)
        self.assertEqual(receipt['selected_files_verified'], len(receipt['outputs']))
        # The shared Home animation catalog also serves furniture and idle
        # actions; onboarding requires these two motions, not an exclusive set.
        self.assertTrue({'home/wakeUp_01', 'home/wakeUp_02'} <= set(receipt['forced_motions']))
        self.assertFalse(receipt['forced_motions']['home/wakeUp_01']['loop'])
        self.assertTrue(receipt['forced_motions']['home/wakeUp_02']['loop'])
        actions = json.loads((ROOT / 'unity/Assets/Game/Resources/Home/forced-story-actions.json').read_bytes())
        for binding in actions['behaviours']['Player'].values():
            for node in actions['graphs'][binding['graphGuid']]['nodes'].values():
                if node['_type'] == 'ActionPlayOverrideClipNode':
                    clip, = [row for row in receipt['objects'] if row['type'] == 'AnimationClip' and row['name'] == node['_clipName']]
                    self.assertEqual(clip['source']['path_id'], str(node['AnimationClip']['m_PathID']))

    def test_native_home_model_binding_identity(self):
        receipt = json.loads((ROOT / 'assets/reference/character-creation/home-native-player-source-manifest.json').read_bytes())
        self.assertEqual(receipt['manifest'], json.loads((ROOT / 'official-source.json').read_bytes())['active'])
        for path, digest in {**receipt['inputs'], **receipt['outputs']}.items():
            with self.subTest(path=path):
                self.assert_input_identity(path, digest)
        source = json.loads((ROOT / 'unity/Assets/Official/Home/Source/PlayerModel_Home-source.json').read_bytes())
        root, part_slot = source['nodes']
        self.assertEqual((root['name'], part_slot['name']), ('PlayerModel_Home', 'PartSlot'))
        animator, = [row for row in root['components'] if row['type'] == 'Animator']
        self.assertEqual(str(animator['fields']['m_Controller']['m_PathID']), receipt['root_source']['source']['path_id'])
        self.assertEqual(receipt['root_source']['type'], 'AnimatorOverrideController')
        self.assertEqual(receipt['tag_manager']['tags'][18], 'Character')

    def test_initial_transition_source_identity(self):
        receipt = json.loads((ROOT / 'assets/reference/character-creation/initial-mainline-transition-source-manifest.json').read_bytes())
        self.assertEqual(receipt['manifest'], json.loads((ROOT / 'official-source.json').read_bytes())['active'])
        self.assertEqual(receipt['source']['manifest'], receipt['manifest'])
        for path, digest in {**receipt['inputs'], **receipt['outputs']}.items():
            with self.subTest(path=path):
                self.assert_input_identity(path, digest)
        self.assertEqual(len(receipt['objects']), 12)
        self.assertEqual({row['type'] for row in receipt['bindings']}, {'Sprite', 'AnimationClip'})

    def test_initial_portrait_source_closure(self):
        receipt = json.loads((ROOT / 'assets/reference/character-creation/initial-story-portrait-source-manifest.json').read_bytes())
        self.assertEqual(receipt['manifest'], json.loads((ROOT / 'official-source.json').read_bytes())['active'])
        for path, digest in {**receipt['inputs'], **receipt['installed_output_sha256']}.items():
            with self.subTest(path=path):
                self.assert_input_identity(path, digest)
        self.assertEqual(set(receipt['roots']), {'Npc_Portrait_8401'})
        self.assertEqual(len(receipt['sprite_proxy_bindings']), 4)
        self.assertEqual({row['source']['manifest'] for row in receipt['objects'].values()}, {receipt['manifest']})

    def test_initial_weapon_option_resource_closure(self):
        receipt = json.loads((ROOT / 'assets/reference/character-creation/initial-story-option-icons-source-manifest.json').read_bytes())
        self.assertEqual(receipt['manifest'], json.loads((ROOT / 'official-source.json').read_bytes())['active'])
        for path, digest in {**receipt['inputs'], **receipt['outputs'], **receipt['dependencies'], **receipt['runtime']}.items():
            with self.subTest(path=path):
                self.assert_input_identity(path, digest)
        source = receipt['profession']['fields']
        self.assertEqual(source['m_Name'], 'Profession')
        self.assertEqual(len(source['m_SpriteGlyphTable']), len(source['m_SpriteCharacterTable']))
        for index in (1, 10):
            character = source['m_SpriteCharacterTable'][index]
            glyph, = [row for row in source['m_SpriteGlyphTable'] if row['m_Index'] == character['m_GlyphIndex']]
            self.assertGreater(glyph['m_GlyphRect']['m_Width'], 0)
            self.assertNotEqual(glyph['sprite']['m_PathID'], 0)
        self.assertEqual(receipt['binding']['path'], 'UI/Dialogue/Iconarrow')

    def test_initial_weapon_reward_image_closure(self):
        receipt = json.loads((ROOT / 'assets/reference/character-creation/initial-mainline-reward-images-source-manifest.json').read_bytes())
        self.assertEqual(receipt['manifest'], json.loads((ROOT / 'official-source.json').read_bytes())['active'])
        for path, digest in {**receipt['inputs'], **receipt['outputs'], **receipt['dependencies']}.items():
            with self.subTest(path=path):
                self.assert_input_identity(path, digest)
        self.assertEqual({row['item']['ClassId'] for row in receipt['bindings']}, {20000, 20500, 10000, 10008})
        for row in receipt['bindings']:
            self.assertEqual(row['manifest_asset']['address'], 'Assets/Image/' + row['item']['RawIcon'])
            self.assertEqual(row['sprite']['source']['manifest'], receipt['manifest'])

    def test_initial_character_story_registration_closure(self):
        receipt = json.loads((ROOT / 'assets/reference/character-creation/initial-character-story-nodes-source-manifest.json').read_bytes())
        self.assertEqual(receipt['manifest'], json.loads((ROOT / 'official-source.json').read_bytes())['active'])
        for path, digest in {**receipt['inputs'], **receipt['outputs']}.items():
            with self.subTest(path=path):
                self.assert_input_identity(path, digest)
        source = json.loads((ROOT / 'unity/Assets/Game/Resources/StoryUI/initial-character-registrations.json').read_bytes())
        prefabs = {row['Name']: row for row in source['Prefabs']}
        self.assertEqual(set(prefabs), {'PublicBottomBar', 'CharacterPanel', 'CharacterPanelSkillPanel',
                                       'SkillPanelSkillDetailDialog'})
        for prefab, key in [('PublicBottomBar', 'PublicBottomBar.CharacterTabItem'),
                            ('PublicBottomBar', 'PublicBottomBar.MapTabItem'),
                            ('CharacterPanel', 'CharacterPanel.WeaponBtn'),
                            ('CharacterPanelSkillPanel', 'CharacterPanelSkillPanel.CloseBtn_dark'),
                            ('SkillPanelSkillDetailDialog', 'SkillDetailDialogPanel.EquipBtn')]:
            row, = [row for row in prefabs[prefab]['Registrations'] if key in row['Keys']]
            self.assertTrue(row['Nodes'][row['Keys'].index(key)].startswith('/' + prefab))

    def test_original_mask_hint_localization(self):
        receipt = json.loads((ROOT / 'assets/reference/character-creation/initial-mask-hints-source-manifest.json').read_bytes())
        self.assertEqual(receipt['manifest'], json.loads((ROOT / 'official-source.json').read_bytes())['active'])
        for path, digest in {**receipt['inputs'], **receipt['official_sources'], **receipt['outputs']}.items():
            with self.subTest(path=path):
                self.assert_input_identity(path, digest)
        keys = set()
        def visit(value):
            if isinstance(value, dict):
                if value.get('TipUIKeyId', 0):
                    keys.add('story_tip_' + str(value['TipUIKeyId']))
                for child in value.values():
                    visit(child)
            elif isinstance(value, list):
                for child in value:
                    visit(child)
        visit(self.data['graphs'])
        hints = json.loads((ROOT / 'unity/Assets/Game/Resources/StoryUI/initial-mask-hints.json').read_bytes())
        self.assertEqual({row['Key'] for row in hints['Entries']}, keys)
        self.assertTrue(all(row['Text'] and row['Text'] != row['Key'] for row in hints['Entries']))

    def test_native_empty_equipment_icon(self):
        proof = json.loads((ROOT / 'assets/reference/character-creation/initial-equipment-icons-source-manifest.json').read_bytes())
        self.assertEqual(proof['manifest'], json.loads((ROOT / 'official-source.json').read_bytes())['active'])
        for path, digest in {**proof['inputs'], **proof['outputs']}.items():
            with self.subTest(path=path):
                self.assert_input_identity(path, digest)
        self.assertEqual(proof['manager']['item_type'], 0)
        self.assertEqual(proof['empty_icon']['identity'], proof['empty_icon']['shared_selection']['originalRoot'])
        binding = json.loads((ROOT / 'unity/Assets/Game/Resources/Character/initial-equipment-icons.json').read_bytes())
        self.assertEqual(binding['Empty'], proof['empty_icon']['resource'])

    def test_initial_camera_source_closure(self):
        receipt = json.loads((ROOT / 'assets/reference/character-creation/initial-mainline-runtime-source-manifest.json').read_bytes())
        for path, digest in {**receipt['inputs'], **receipt['outputs']}.items():
            with self.subTest(path=path):
                self.assert_input_identity(path, digest)
        original = receipt['initial_camera']
        camera = json.loads((ROOT / 'unity/Assets/Game/Resources/Home/initial-story-camera.json').read_bytes())
        self.assertEqual(original['source']['manifest'], receipt['manifest'])
        self.assertEqual(camera['StoryKey'], original['fields']['StoryKey'])
        self.assertEqual(camera['FocusPosition'], original['fields']['InitPos'])
        self.assertEqual(original['focus']['name'], 'FocusObj')


if __name__ == '__main__':
    unittest.main()
