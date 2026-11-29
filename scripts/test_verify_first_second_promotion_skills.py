import sys
import unittest
from unittest.mock import patch
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import verify_first_second_promotion_skills as migration


class FirstSecondPromotionSkillMigrationTests(unittest.TestCase):
    def test_documentation_uses_headers_and_preserves_incomplete_status(self):
        rows = migration.documentation_rows(
            "| 技能 ID | 实现要点 | 是否完成 |\n"
            "| --- | --- | --- |\n"
            "| 10000 | 水伤与恢复 | 已完成 |\n"
            "| 10001 | 尚缺演出 | 未完成 |\n")
        self.assertEqual(("已完成", "水伤与恢复"), rows[10000])
        self.assertEqual(("未完成", "尚缺演出"), rows[10001])

    def test_appearance_documentation_reads_anchored_ids(self):
        rows = migration.documentation_rows(
            '| 战斗技能 ID | 是否完成 | 实现要点 |\n'
            '| <a id="skill-10125"></a>10125 | 已完成 | 四段命中 |\n')
        self.assertEqual({10125: ("已完成", "四段命中")}, rows)

    def test_all_scoped_documentation_is_complete(self):
        self.assertEqual(104, migration.verify(require_complete=True)["scope_count"])

    def test_completion_check_rejects_missing_skill_documentation(self):
        parse = migration.documentation_rows

        def missing_water_bolt(text):
            rows = parse(text)
            rows.pop(10000, None)
            return rows

        with patch.object(migration, "documentation_rows", side_effect=missing_water_bolt):
            with self.assertRaisesRegex(AssertionError, "skill 10000 in profession 10"):
                migration.verify(require_complete=True)

    def test_scope_has_all_official_items_and_shared_bindings(self):
        receipt = migration.verify()
        self.assertEqual(104, receipt["scope_count"])
        builtins = {10125, 10126, 10127, 10128, 10129, 10130, 10131, 10132}
        regular = [row for row in receipt["skills"] if row["item_id"] not in builtins]
        self.assertEqual(50, sum(row["item_type"] == 100 for row in regular))
        self.assertEqual(46, sum(row["item_type"] == 101 for row in regular))
        self.assertEqual(8, len([row for row in receipt["skills"] if row["item_id"] in builtins]))
        self.assertEqual(104, len({row["item_id"] for row in receipt["skills"]}))
        self.assertEqual(len(migration.COMMON_MODULES), len(receipt["common_modules"]))

    def test_active_graphs_have_children_and_animation(self):
        receipt = migration.verify()
        active = [row for row in receipt["skills"] if row["item_type"] == 100]
        self.assertTrue(all(row["graph_entities"] for row in active))
        self.assertTrue(all(row["graph_playable_count"] > 0 for row in active))
        self.assertTrue(all(row["animation_count"] > 0 for row in active))
        self.assertTrue(all(row["view_bound"] for row in active))


if __name__ == "__main__":
    unittest.main()
