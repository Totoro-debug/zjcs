import unittest
from prepare_home_delegate_task_sources import merchant_items, unique


class MerchantSourceTests(unittest.TestCase):
    def test_future_shop_levels_are_source_membership_without_purchase_gates(self):
        levels = [{'Id': 7, 'ShopId': 10}, {'Id': 7, 'ShopId': 11}, {'Id': 8, 'ShopId': 12}]
        shops = {10: {'FixedGoodsList': [1]}, 11: {'FixedGoodsList': [2, 3]}, 12: {'FixedGoodsList': [4]}}
        goods = {1: {'ItemId': 8000, 'Inventory': 0}, 2: {'ItemId': 8000},
                 3: {'ItemId': 9000, 'BuyCondition': {'unmet': True}}, 4: {'ItemId': 9999}}
        self.assertEqual(merchant_items(7, levels, shops, goods), {8000, 9000})

    def test_missing_original_shops_and_goods_are_skipped(self):
        levels = [{'Id': 7, 'ShopId': 10}, {'Id': 7, 'ShopId': 99}]
        self.assertEqual(merchant_items(7, levels, {10: {'FixedGoodsList': [1, 99]}}, {1: {'ItemId': 8000}}), {8000})
        self.assertEqual(merchant_items(-1, levels, {}, {}), set())

    def test_duplicate_original_keys_are_not_silently_overwritten(self):
        with self.assertRaises(ValueError): unique([{'Id': 1}, {'Id': 1}], 'Id')


if __name__ == '__main__':
    unittest.main()
