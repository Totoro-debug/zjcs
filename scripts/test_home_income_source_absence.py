"""Protect the source-absence proof against hidden or restored original sources."""
import copy
import unittest

from prepare_home_income_item_details import source_free_items, verified_source_rows


class SourceAbsenceTests(unittest.TestCase):
    item_id = 50500

    def setUp(self):
        self.tables = {name: [] for name in ('item', 'treasure', 'profession_base', 'random_reward',
            'treasure_gacha', 'quick_buy', 'item_source', 'item_merge', 'cooking',
            'item_map_location', 'trading_post_item', 'arena_season_limited_treasure')}
        self.tables['item'] = [dict(ClassId=self.item_id, ItemType=110)]
        self.settings = dict(SkillTypes={}, SkillPieceTypes=[], NationShopItemSourceAttentionItemType=[],
            IgnoreSourceItemIdList=[])

    def result(self):
        return source_free_items(self.tables, {self.item_id}, self.settings, {110: 'RandomReward'})

    def test_early_agents_are_removed_only_at_the_ignore_boundary(self):
        for table, field in (('quick_buy', 'ItemId'), ('item_source', 'Id'), ('item_merge', 'ProductId'), ('cooking', 'Id')):
            with self.subTest(agent=table):
                self.setUp()
                self.tables[table] = [{field: self.item_id}]
                self.assertEqual([], self.result())
                self.settings['IgnoreSourceItemIdList'] = [self.item_id]
                self.assertEqual([self.item_id], self.result())

    def test_late_agents_restore_sources_for_ignored_items(self):
        for table, row in (
                ('item_map_location', dict(ItemId=self.item_id)),
                ('treasure', dict(ClassId=self.item_id, TreasurePieceId=60500)),
                ('trading_post_item', dict(ClassId=self.item_id, ShowItemSource=True)),
                ('arena_season_limited_treasure', dict(SlotItemIds={0: self.item_id}))):
            with self.subTest(agent=table):
                self.setUp()
                self.settings['IgnoreSourceItemIdList'] = [self.item_id]
                self.tables[table] = [row]
                self.assertEqual([], self.result())

    def test_unrelated_late_rows_do_not_create_a_source(self):
        self.settings['IgnoreSourceItemIdList'] = [self.item_id]
        self.tables['trading_post_item'] = [dict(ClassId=self.item_id, ShowItemSource=False)]
        self.tables['arena_season_limited_treasure'] = [dict(SlotItemIds={1: self.item_id})]
        self.assertEqual([self.item_id], self.result())

    def test_every_random_range_can_prevent_an_empty_source_claim(self):
        row = dict(RandomItemRangeSelector=None, IdList=[], ItemTypes=[])
        variants = (
            (dict(IdList=[self.item_id]), None, None),
            (dict(ItemTypes=[110]), None, None),
            (dict(RandomItemRangeSelector=dict(_type='RandomItemRangeTreasureGachaSelector', DefaultGachaIds=[])),
                'treasure_gacha', dict(ChestGachaId=1, ChestGachaItems=[self.item_id])),
            (dict(RandomItemRangeSelector=dict(_type='RandomItemRangeTreasureGachaSelector', DefaultGachaIds=[])),
                'treasure', dict(ClassId=60500, TreasurePieceId=self.item_id)),
            (dict(RandomItemRangeSelector=dict(_type='RandomItemRangeProfessionSkillSelector')),
                'profession_base', dict(Skills=[self.item_id])),
            (dict(RandomItemRangeSelector=dict(_type='RandomItemRangeProfessionSkillSelector')),
                'profession_base', dict(Skills=[self.item_id - 2000])))
        for fields, table, record in variants:
            with self.subTest(fields=fields, table=table):
                self.setUp()
                self.tables['random_reward'] = [dict(copy.deepcopy(row), **fields)]
                if table:
                    self.tables[table] = [record]
                self.assertEqual([], self.result())

    def test_dynamic_filters_are_not_used_to_claim_absence(self):
        self.tables['random_reward'] = [dict(RandomItemRangeSelector=None, IdList=[self.item_id],
            ItemTypes=[], Quality=7, Rank=99, BlackList=[self.item_id])]
        self.assertEqual([], self.result())

    def test_skill_and_nation_type_sources_are_included(self):
        self.settings['SkillTypes'] = {110: 1}
        self.assertEqual([], self.result())
        self.settings['SkillTypes'] = {}
        self.settings['NationShopItemSourceAttentionItemType'] = [110]
        self.assertEqual([], self.result())

    def test_stage_piece_conversion_can_reintroduce_the_target_id(self):
        self.tables['item'].append(dict(ClassId=self.item_id + 2000, ItemType=231))
        self.settings['SkillPieceTypes'] = [231]
        self.assertEqual([], self.result())

    def test_unknown_range_selector_requires_inspection(self):
        self.tables['random_reward'] = [dict(RandomItemRangeSelector=dict(_type='UninspectedSelector'))]
        with self.assertRaisesRegex(ValueError, 'original random range selector'):
            self.result()


class VerifiedSourceRowsTests(unittest.TestCase):
    item_id = 42001

    def setUp(self):
        fixture = SourceAbsenceTests()
        fixture.setUp()
        self.tables, self.settings = fixture.tables, fixture.settings
        self.tables.update(stage=[], gacha=[], chest=[], reward_rule=[])
        self.tables['item'] = [dict(ClassId=self.item_id, ItemType=99)]
        self.tables['item_source'] = [dict(Id=self.item_id, ItemSourceType=12, Param='4011', BlockCondition=0),
            dict(Id=self.item_id, ItemSourceType=19, Param='', BlockCondition=510)]

    def result(self):
        return verified_source_rows(self.tables, {self.item_id}, self.settings, {110: 'RandomReward', 99: 'Material'},
            {20: 'QuickBuy', 4: 'MapResource', 6: 'ItemMerge'}, {95: 'OpenElementChestCount'})[0]['Rows']

    def stage(self, awards, **changes):
        self.tables['stage'] = [dict(dict(Repeat=-1, Reset=0, UserStart=True, Awards=awards), **changes)]

    def test_registration_order_and_block_condition_are_preserved(self):
        self.tables['quick_buy'] = [dict(ItemId=self.item_id)]
        self.tables['item_map_location'] = [dict(ItemId=self.item_id)]
        rows = self.result()
        self.assertEqual([20, 12, 19, 4], [row['Type'] for row in rows])
        self.assertEqual(dict(Type=12, Parameter='4011', BlockCondition=0), rows[1])
        self.assertEqual(510, rows[2]['BlockCondition'])
        self.settings['IgnoreSourceItemIdList'] = [self.item_id]
        self.assertEqual([dict(Type=4, Parameter='', BlockCondition=0)], self.result())

    def test_repeat_and_user_start_determine_which_stage_awards_need_an_owner(self):
        self.tables['reward_rule'] = [dict(Id=10, IdList=[self.item_id], Condition={'unknown': True}, Percent=0)]
        self.stage([10], Repeat=1)
        self.assertEqual(2, len(self.result()))
        self.stage([10], UserStart=False)
        self.assertEqual(2, len(self.result()))
        self.stage([10], Repeat=1, Reset=1)
        with self.assertRaisesRegex(ValueError, 'additional original item source agents'):
            self.result()

    def test_stage_random_range_and_skill_piece_conversion_are_not_omitted(self):
        self.tables['item'] += [dict(ClassId=50000, ItemType=110), dict(ClassId=self.item_id + 2000, ItemType=231)]
        self.tables['random_reward'] = [dict(Id=50000, IdList=[self.item_id + 2000], ItemTypes=[], RandomItemRangeSelector=None)]
        self.tables['reward_rule'] = [dict(Id=10, IdList=[50000])]
        self.settings['SkillPieceTypes'] = [231]
        self.stage([10])
        with self.assertRaisesRegex(ValueError, 'additional original item source agents'):
            self.result()

    def test_element_chests_use_the_first_rule_and_expand_its_package(self):
        self.tables['gacha'] = [dict(CountAchievementType=95, ChestId=6300)]
        self.tables['chest'] = [dict(ClassId=6300, RewardRules=[10, 11])]
        self.tables['item'].append(dict(ClassId=50000, ItemType=110))
        self.tables['random_reward'] = [dict(Id=50000, IdList=[self.item_id], ItemTypes=[], RandomItemRangeSelector=None)]
        self.tables['reward_rule'] = [dict(Id=10, IdList=[]), dict(Id=11, IdList=[50000])]
        self.assertEqual(2, len(self.result()))
        self.tables['reward_rule'][0]['IdList'] = [50000]
        with self.assertRaisesRegex(ValueError, 'additional original item source agents'):
            self.result()

    def test_ignored_early_agents_do_not_require_a_source_owner(self):
        self.tables['item_merge'] = [dict(ProductId=self.item_id)]
        self.assertEqual([12, 19, 6], [row['Type'] for row in self.result()])
        self.settings['IgnoreSourceItemIdList'] = [self.item_id]
        self.assertEqual([], self.result())

    def test_late_trading_source_survives_the_ignore_boundary(self):
        self.settings['IgnoreSourceItemIdList'] = [self.item_id]
        self.tables['trading_post_item'] = [dict(ClassId=self.item_id, ShowItemSource=True)]
        with self.assertRaisesRegex(ValueError, 'additional original item source agents'):
            self.result()

    def test_missing_reward_inputs_cannot_silently_prove_absence(self):
        self.stage([10])
        with self.assertRaisesRegex(ValueError, 'absent reward rule'):
            self.result()
        self.tables['reward_rule'] = [dict(Id=10, IdList=[50000])]
        with self.assertRaisesRegex(ValueError, 'absent item'):
            self.result()
        self.tables['item'].append(dict(ClassId=50000, ItemType=110))
        with self.assertRaisesRegex(ValueError, 'no random range'):
            self.result()

    def test_missing_element_chest_inputs_cannot_silently_prove_absence(self):
        self.tables['gacha'] = [dict(CountAchievementType=95, ChestId=6300)]
        with self.assertRaisesRegex(ValueError, 'no bound first reward rule'):
            self.result()


if __name__ == '__main__':
    unittest.main()
