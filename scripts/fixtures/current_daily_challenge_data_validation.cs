using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEngine;
using Zjcs.Offline.Progression;
using Zjcs.Presentation.Home;

namespace Zjcs.Editor
{
    public static class CurrentDailyChallengeDataValidation
    {
        public static void Run()
        {
            var catalog = OfficialDailyChallengeCatalog.LoadDefault();
            Require(!string.IsNullOrEmpty(OfficialDailyChallengeCatalog.ExpectedManifest), "Wrong activity data version.");
            string validationRoot = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
            Require(!string.IsNullOrWhiteSpace(validationRoot) && Directory.Exists(validationRoot),
                "Use an isolated validation workspace.");
            string save = Path.Combine(validationRoot, "current-daily-data-" + Guid.NewGuid().ToString("N") + ".json");
            try
            {
                const BindingFlags fixtureFlags = BindingFlags.Static | BindingFlags.NonPublic;
                var rewards = typeof(ActivityDomainBossPageDataAcceptance).GetMethod("CheckRewards", fixtureFlags)
                    ?? throw new InvalidOperationException("The existing reward checks are unavailable.");
                var progress = typeof(ActivityDomainBossPageDataAcceptance).GetMethod("CheckProgress", fixtureFlags)
                    ?? throw new InvalidOperationException("The existing isolated progress checks are unavailable.");
                rewards.Invoke(null, new object[] { catalog });
                progress.Invoke(null, new object[] { catalog, save });
            }
            finally
            {
                if (File.Exists(save)) File.Delete(save);
                if (File.Exists(save + ".bak")) File.Delete(save + ".bak");
            }
            CheckCorrection(catalog, 1, 1, 3500000);
            CheckCorrection(catalog, 8, 190, 1414348);
            CheckCorrection(catalog, 9, 450, 1280858);

            // Exercise the actual battle adapter, including its original float
            // conversion and addition to a pre-existing property value.
            var owner = new GameObject("CurrentDailyChallengeDataValidation");
            try
            {
                var runner = owner.AddComponent<DailyDungeonBattleRunner>();
                const BindingFlags flags = BindingFlags.Instance | BindingFlags.NonPublic;
                Set(runner, "challengeMode", true, flags);
                Set(runner, "challengeActivityId", 209, flags);
                Set(runner, "challengeDifficulty", 0, flags);
                var properties = new Dictionary<int, long> { [3] = 100 };
                var apply = typeof(DailyDungeonBattleRunner).GetMethod("ApplyDailyBossDifficulty", flags)
                    ?? throw new InvalidOperationException("The original challenge property adapter is missing.");
                apply.Invoke(runner, new object[] { properties, 8, 190 });
                Require(properties[3] == 1414447 && properties[1] == 10000
                    && properties[2] == 10000 && properties[4] == 10000,
                    "Current official challenge correction did not reach the actual battle property adapter: "
                    + string.Join(", ", properties.OrderBy(pair => pair.Key)
                        .Select(pair => pair.Key + "=" + pair.Value)));
            }
            finally { UnityEngine.Object.DestroyImmediate(owner); }
            Debug.Log("[Current daily challenge data] catalog, changed tier correction, battle adapter, rewards, period and save reload passed.");
        }

        private static void Set(DailyDungeonBattleRunner runner, string name, object value, BindingFlags flags)
        {
            var field = typeof(DailyDungeonBattleRunner).GetField(name, flags)
                ?? throw new InvalidOperationException("The original challenge field is missing: " + name);
            field.SetValue(runner, value);
        }

        private static void CheckCorrection(OfficialDailyChallengeCatalog catalog, int rank, int level, long value)
        {
            var rows = catalog.BossCorrection(rank, level);
            Require(rows.Count == 1 && rows.Single().Id == 3 && rows.Single().Value == value,
                "Current official boss correction differs at " + rank + "/" + level + ".");
        }

        private static void Require(bool condition, string message)
        {
            if (!condition) throw new InvalidOperationException(message);
        }
    }
}
