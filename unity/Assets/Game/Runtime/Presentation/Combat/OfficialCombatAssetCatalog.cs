using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Combat.Official;

namespace Zjcs.Presentation.Combat
{
    [CreateAssetMenu(menuName = "Zjcs/Combat/Official Combat Asset Catalog")]
    public sealed class OfficialCombatAssetCatalog : ScriptableObject
    {
        public const string DefaultResourcePath = "Combat/OfficialCombatAssetCatalog";

        [SerializeField] private TextAsset skillRules;
        [SerializeField] private TextAsset skillSourceManifest;
        [SerializeField] private TextAsset battleRules;
        [SerializeField] private TextAsset battleSourceManifest;
        [SerializeField] private TextAsset rules;
        [SerializeField] private TextAsset rulesSourceManifest;
        [SerializeField] private TextAsset monsterHpPlies;
        [SerializeField] private TextAsset monsterHpPliesSourceManifest;
        [SerializeField] private TextAsset reportScoreSettings;
        [SerializeField] private TextAsset reportScoreSettingsSourceManifest;

        [Serializable] private sealed class MonsterDocument { public MonsterTables tables; }
        [Serializable] private sealed class MonsterTables { public MonsterRow[] monster; }
        [Serializable] private sealed class MonsterRow { public int Id, MonsterType; public string CustomTypeName, Memo; }

        // Recorded fights need display metadata, not executable skill/property graphs.
        // Read the same verified battle payload, keeping the original lookup rules.
        public sealed class MonsterPresentation
        {
            private readonly Dictionary<int, int> types = new Dictionary<int, int>();
            private readonly Dictionary<int, string> names = new Dictionary<int, string>();
            private MonsterPresentation(MonsterRow[] rows)
            {
                foreach (var row in rows)
                {
                    if (row == null) continue;
                    if (!types.ContainsKey(row.Id)) types.Add(row.Id, row.MonsterType);
                    string name = string.IsNullOrWhiteSpace(row.CustomTypeName) ? row.Memo : row.CustomTypeName;
                    if (row.Id > 0 && !string.IsNullOrWhiteSpace(name) && !names.ContainsKey(row.Id)) names.Add(row.Id, name.Trim());
                }
            }
            public IEnumerable<int> MonsterIds => types.Keys;
            public int MonsterType(int id) => types.TryGetValue(id, out int value) ? value : 0;
            public string MonsterName(int id) => id > 0 && names.TryGetValue(id, out string value) ? value : null;
            internal static MonsterPresentation Parse(string json)
            {
                var document = JsonUtility.FromJson<MonsterDocument>(json);
                if (document?.tables?.monster == null) throw new InvalidOperationException("Official monster display table is unavailable.");
                return new MonsterPresentation(document.tables.monster);
            }
        }

        private MonsterPresentation monsterPresentation;
        public MonsterPresentation LoadMonsterPresentation()
        {
            if (monsterPresentation != null) return monsterPresentation;
            var source = ReadManifest(battleSourceManifest, "battle-rules.json");
            if (battleRules == null) throw new InvalidOperationException("Official battle rule TextAsset is not bound.");
            string json = battleRules.text;
            using (var sha = System.Security.Cryptography.SHA256.Create())
            {
                string actual = BitConverter.ToString(sha.ComputeHash(System.Text.Encoding.UTF8.GetBytes(json))).Replace("-", "").ToLowerInvariant();
                if (!string.Equals(actual, source.OutputSha256, StringComparison.OrdinalIgnoreCase))
                    throw new InvalidOperationException("battle-rules.json SHA-256 differs from its source manifest.");
            }
            return monsterPresentation = MonsterPresentation.Parse(json);
        }

        public static OfficialCombatAssetCatalog LoadDefault()
        {
            OfficialCombatAssetCatalog catalog = Resources.Load<OfficialCombatAssetCatalog>(DefaultResourcePath);
            if (catalog == null)
                throw new InvalidOperationException("Official combat asset catalog is not installed at Resources/" + DefaultResourcePath + ".asset");
            return catalog;
        }

        public TextAsset Rules => rules;
        public TextAsset RulesSourceManifest => rulesSourceManifest;

        public FightOfficialCombatCatalog Load()
        {
            if (loadedCatalog != null) return loadedCatalog;
            FightOfficialCombatSourceManifest skillSource = ReadManifest(skillSourceManifest, "skill-rules.json");
            FightOfficialCombatSourceManifest battleSource = ReadManifest(battleSourceManifest, "battle-rules.json");
            FightOfficialCombatSourceManifest hpPliesSource = ReadManifest(
                monsterHpPliesSourceManifest, "monster-hp-plies.json");
            if (skillRules == null || battleRules == null)
                throw new InvalidOperationException("Official combat rule TextAssets are not bound.");
            if (monsterHpPlies == null)
                throw new InvalidOperationException("Official monster HP plies TextAsset is not bound.");

            var combat = FightOfficialCombatCatalog.Load(skillRules.text, skillSource.OutputSha256,
                skillSource.Manifest, battleRules.text, battleSource.OutputSha256, battleSource.Manifest,
                monsterHpPlies.text, hpPliesSource.OutputSha256, hpPliesSource.Manifest);
            TextAsset packIndex = Resources.Load<TextAsset>("Combat/skill-rule-packs");
            if (packIndex == null) throw new InvalidOperationException("Official skill rule pack index is missing.");
            var index = JsonUtility.FromJson<SkillRulePackIndex>(packIndex.text);
            if (index == null || index.resources == null)
                throw new InvalidOperationException("Official skill rule pack index is invalid.");
            var packs = new List<TextAsset>();
            foreach (string path in index.resources)
            {
                TextAsset pack = Resources.Load<TextAsset>(path);
                var source = ReadManifest(Resources.Load<TextAsset>(path + "-source-manifest"), path);
                if (pack == null) throw new InvalidOperationException("Official skill rule pack is missing: " + path);
                combat.ApplySkillRulePack(pack.text, source.OutputSha256, source.Manifest);
                packs.Add(pack);
            }
            skillRulePacks = packs.AsReadOnly();
            Zjcs.Offline.Progression.OfficialPassiveSkillPropertyPacks.Apply(combat, LoadSkillItems());
            loadedCatalog = combat;
            return loadedCatalog;
        }

        public FightDamageFormula LoadDamageFormula()
        {
            if (loadedFormula != null) return loadedFormula;
            if (rules == null) throw new InvalidOperationException("Official rules TextAsset is not bound.");
            FightOfficialCombatSourceManifest source = ReadManifest(rulesSourceManifest, "rules.json");
            loadedFormula = Load().CreateDamageFormula(rules.text, source.OutputSha256, source.Manifest);
            return loadedFormula;
        }

        public FightOfficialSkillItemCatalog LoadSkillItems()
        {
            if (loadedSkillItems != null) return loadedSkillItems;
            if (rules == null) throw new InvalidOperationException("Official rules TextAsset is not bound.");
            FightOfficialCombatSourceManifest source = ReadManifest(rulesSourceManifest, "rules.json");
            loadedSkillItems = FightOfficialSkillItemCatalog.Load(rules.text, source.OutputSha256,
                source.Manifest);
            return loadedSkillItems;
        }

        public FightBattleReportScoreSettings LoadReportScoreSettings()
        {
            if (loadedReportScoreSettings != null) return loadedReportScoreSettings;
            if (reportScoreSettings == null)
                throw new InvalidOperationException("Official report score settings TextAsset is not bound.");
            FightOfficialCombatSourceManifest source = ReadManifest(reportScoreSettingsSourceManifest,
                "report-score-settings.json");
            loadedReportScoreSettings = FightBattleReportScoreSettings.Load(reportScoreSettings.text,
                source.OutputSha256, source.Manifest);
            return loadedReportScoreSettings;
        }

        private FightOfficialCombatCatalog loadedCatalog;
        private IReadOnlyList<TextAsset> skillRulePacks;
        public IReadOnlyList<TextAsset> LoadSkillRulePacks() { Load(); return skillRulePacks; }
        [Serializable] private sealed class SkillRulePackIndex { public string[] resources; }
        private FightDamageFormula loadedFormula;
        private FightOfficialSkillItemCatalog loadedSkillItems;
        private FightBattleReportScoreSettings loadedReportScoreSettings;
        private FightOfficialNpcAssistanceCatalog loadedNpcAssistance;

        public FightOfficialNpcAssistanceCatalog LoadNpcAssistance()
        {
            if (loadedNpcAssistance != null) return loadedNpcAssistance;
            TextAsset npcRules = Resources.Load<TextAsset>("DailyChallenges/npc-assistance-rules");
            TextAsset npcSourceManifest = Resources.Load<TextAsset>(
                "DailyChallenges/npc-assistance-rules-source-manifest");
            FightOfficialCombatSourceManifest source = ReadManifest(npcSourceManifest,
                "npc-assistance-rules.json");
            if (npcRules == null)
                throw new InvalidOperationException("Official NPC assistance rules are missing from Resources.");
            loadedNpcAssistance = FightOfficialNpcAssistanceCatalog.Load(npcRules.text,
                source.OutputSha256, source.Manifest, Load(), LoadSkillItems(), LoadDamageFormula());
            return loadedNpcAssistance;
        }

        public FightBattleExecutor BeginBattle(FightBattleCheckpoint checkpoint)
        {
            return FightBattleExecutor.Begin(checkpoint, LoadDamageFormula(), new FightDamageSettlement(),
                Load(), LoadSkillItems());
        }

        public FightBattleExecutor RestoreBattle(FightBattleCheckpoint checkpoint)
        {
            if (checkpoint == null) throw new ArgumentNullException(nameof(checkpoint));
            var combat = Load();
            foreach (var unit in checkpoint.Units)
            {
                if (unit != null) OfficialBattleUnitAssembler.RestoreLegacyMonsterIdentity(combat, unit);
                if (unit != null && unit.NpcClassId > 0) LoadNpcAssistance().BindRoleEntity(unit);
            }
            return FightBattleExecutor.Restore(checkpoint, LoadDamageFormula(), new FightDamageSettlement(),
                combat, LoadSkillItems());
        }

        private FightStageStatusCatalog loadedStageStatus;

        public FightStageStatusCatalog LoadStageStatusCatalog()
        {
            if (loadedStageStatus == null)
            {
                if (rules == null) throw new InvalidOperationException("Official rules TextAsset is not bound.");
                loadedStageStatus = FightStageStatusCatalog.Parse(rules.text);
            }
            return loadedStageStatus;
        }

        private static FightOfficialCombatSourceManifest ReadManifest(TextAsset asset, string name)
        {
            if (asset == null) throw new InvalidOperationException("Official source manifest is not bound for " + name);
            FightOfficialCombatSourceManifest manifest = FightOfficialCombatCatalog.ReadSourceManifest(asset.text);
            if (string.IsNullOrEmpty(manifest.OutputSha256))
                throw new InvalidOperationException("Official source manifest is invalid for " + name);
            return manifest;
        }
    }
}
