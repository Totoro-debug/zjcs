"""Dependency integrity for repeatable delegate tasks, before runtime binding."""
import unittest
import msgpack
from prepare_home_delegate_task_data import dependencies


def task(identity=1, condition=None, rewards=None):
    return dict(ClassId=identity, AcquestCondition=condition, DisplayCondition=None,
                FinishCondition=dict(_type='HandInItemCondition', Items={43058: 1}),
                RewardRuleId=rewards, RewardRuleIdWithProbability=None)


def composite(*ids, kind='CompositeAndCondition'):
    return dict(_type=kind, Ids=list(ids))


def condition(identity, value):
    return dict(ClassId=identity, Condition=value)


def rule(identity=7, condition=None, scales=None, order=-1):
    return dict(Id=identity, Order=order, Condition=condition, LevelCountId=None, SubRankCountId=scales)


class DelegateDataTests(unittest.TestCase):
    def test_every_nested_branch_is_retained_in_original_order(self):
        rows = [condition(5, dict(_type='HasItemCondition', ClassId=10)),
                condition(2, composite(5, 9, kind='CompositeOrCondition')),
                condition(9, dict(_type='CanFightMonsterCondition', MonsterIds=[3201])),
                condition(99, dict(_type='NoneCondition'))]
        result = dependencies([task(condition=composite(2))], rows, [], [])
        self.assertEqual([row['ClassId'] for row in result['conditions']], [5, 2, 9])
        self.assertEqual(result['conditions'][2]['Condition']['MonsterIds'], [3201])

    def test_shared_conditions_do_not_create_false_cycles(self):
        result = dependencies([task(1, composite(3)), task(2, composite(3))],
                              [condition(3, dict(_type='LevelCondition', Level=38))], [], [])
        self.assertEqual(len(result['conditions']), 1)
        self.assertEqual([row['ClassId'] for row in result['tasks']], [1, 2])

    def test_missing_condition_is_not_treated_as_satisfied(self):
        with self.assertRaisesRegex(ValueError, 'Missing original condition: 5'):
            dependencies([task(condition=composite(5))], [], [], [])

    def test_condition_cycles_are_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Cyclic original condition'):
            dependencies([task(condition=composite(1))],
                         [condition(1, composite(2)), condition(2, composite(1))], [], [])

    def test_reward_conditions_and_scaling_are_part_of_the_closure(self):
        result = dependencies([task(rewards=[7])], [condition(3, dict(_type='LevelCondition', Level=1))],
                              [rule(condition=composite(3), scales=[6])],
                              [dict(Id=6, Nums=[1.0, 1.5]), dict(Id=99, Nums=[9])])
        self.assertEqual([row['ClassId'] for row in result['conditions']], [3])
        self.assertEqual(result['levelNumbers'], [dict(Id=6, Nums=[1.0, 1.5])])

    def test_missing_rewards_and_scaling_fail_explicitly(self):
        with self.assertRaisesRegex(ValueError, 'Missing original reward rule'):
            dependencies([task(rewards=[7])], [], [], [])
        with self.assertRaisesRegex(ValueError, 'Missing original reward scaling'):
            dependencies([task(rewards=[7])], [], [rule(scales=[6])], [])

    def test_probability_reward_rules_are_included(self):
        row = task()
        row['RewardRuleIdWithProbability'] = [7]
        self.assertEqual(dependencies([row], [], [rule()], [])['rewardRules'], [rule()])

    def test_conditional_reward_branches_keep_fallback_last(self):
        rows = [rule(order=-1), rule(order=3), rule(order=1)]
        result = dependencies([task(rewards=[7])], [], rows, [])
        self.assertEqual([row['Order'] for row in result['rewardRules']], [1, 3, -1])

    def test_duplicate_original_definitions_are_rejected(self):
        for args in (([task(), task()], [], [], []),
                     ([task()], [condition(1, None), condition(1, None)], [], []),
                     ([task()], [], [rule(), rule()], [])):
            with self.assertRaisesRegex(ValueError, 'Duplicate original'):
                dependencies(*args)




class MonsterLocationTests(unittest.TestCase):
    def decode(self, value):
        from prepare_home_delegate_task_data import monster_locations
        return monster_locations(msgpack.packb(value))

    def test_original_distribution_order_and_empty_area_set(self):
        self.assertEqual(self.decode([{3204: {12: [], 11: [3, 0]}}]),
                         [{'MonsterId': 3204, 'Maps': [{'MapClassId': 12, 'Areas': []}, {'MapClassId': 11, 'Areas': [3, 0]}]}])

    def test_invalid_formatter_shape(self):
        for value in [[], {}, [[], {}], [None]]:
            with self.subTest(value=value), self.assertRaises(ValueError): self.decode(value)

    def test_invalid_identity_or_area(self):
        for value in [{True: {}}, {0: {}}, {1: {'11': []}}, {1: {11: [-1]}}, {1: {11: [True]}}, {1: {11: [0, 0]}}]:
            with self.subTest(value=value), self.assertRaises(ValueError): self.decode([value])

    def test_duplicate_dictionary_keys_rejected(self):
        from prepare_home_delegate_task_data import monster_locations
        raw = b'\x91\x82' + msgpack.packb(3204) + msgpack.packb({11: [0]}) + msgpack.packb(3204) + msgpack.packb({12: [1]})
        with self.assertRaises(ValueError): monster_locations(raw)


if __name__ == '__main__':
    unittest.main()
