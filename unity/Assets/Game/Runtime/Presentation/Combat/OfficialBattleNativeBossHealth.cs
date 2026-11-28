using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using Zjcs.Combat.Official;
using Zjcs.Official.BattleBossUI;
using Zjcs.Official.SystemMessages;
using Zjcs.Official.WorldUI;
using Object = UnityEngine.Object;

namespace Zjcs.Presentation.Combat
{
    // Projects the executor's real monster and persistent shield instances onto
    // the original client health driver. The native component owns all bar math.
    [ExecuteAlways, DefaultExecutionOrder(-100)]
    public sealed class OfficialBattleNativeBossHealth : MonoBehaviour, IBossHealthSource
    {
        [Serializable] sealed class LanguageContext { public string Key, Format; }
        static LanguageContext language;
        readonly Dictionary<FightBattleStatusState, BossPersistentShield> shields = new Dictionary<FightBattleStatusState, BossPersistentShield>();
        readonly Dictionary<long, BossShieldStatus> statuses = new Dictionary<long, BossShieldStatus>();
        FightBattleUnitState unit;
        FightBossHpAndShieldBar bar;
        SystemMessageFontBinding fonts;
        long nextStatus, hp, maximum;
        int unitId, plies;
        public long Hp => hp;
        public long LastMaxHp => maximum;
        public int MaxHpPlies => plies;
        public IReadOnlyDictionary<long, BossShieldStatus> StatusCompDict => statuses;
        public event Action<IBossHealthSource, long> OnHpUpdate;
        public event Action<IBossHealthSource, long> OnMaxHpUpdate;
        public BossShieldValueEvent OnShieldValueUpdate { get; } = new BossShieldValueEvent();
        public FightBossHpAndShieldBar Bar => bar;

        public static OfficialBattleNativeBossHealth Mount(Transform parent)
        {
            var prefab = Resources.Load<GameObject>("Combat/Boss/HpAndShieldBar");
            if (prefab == null) throw new InvalidOperationException("The current native Boss health bar is missing.");
            var staging = new GameObject("Native Boss font initialization", typeof(RectTransform));
            staging.SetActive(false); staging.transform.SetParent(parent, false);
            try
            {
                var instance = Object.Instantiate(prefab, staging.transform, false);
                instance.name = "HpBg";
                var result = instance.AddComponent<OfficialBattleNativeBossHealth>();
                result.bar = instance.GetComponent<FightBossHpAndShieldBar>();
                result.fonts = new SystemMessageFontBinding(instance);
                BindLanguage(instance);
                instance.transform.SetParent(parent, false);
                return result;
            }
            finally
            {
                if (Application.isPlaying) Object.Destroy(staging);
                else Object.DestroyImmediate(staging);
            }
        }

        public static void BindLanguage(GameObject instance)
        {
            if (language == null)
            {
                var asset = Resources.Load<TextAsset>("Combat/Boss/health-context");
                if (asset == null) throw new InvalidOperationException("The current Boss layer-count language is missing.");
                language = JsonUtility.FromJson<LanguageContext>(asset.text);
            }
            foreach (var text in instance.GetComponentsInChildren<WorldMultiLanguageText>(true))
                text.Localizer = key => key == language.Key ? language.Format
                    : throw new InvalidOperationException("Unbound current Boss bar language key: " + key);
        }

        public void Bind(FightBattleUnitState value)
        {
            if (value == null) throw new ArgumentNullException(nameof(value));
            if (unit == null || unitId != value.Id || plies != value.MaxHpPlies)
            {
                unit = value; unitId = value.Id; plies = value.MaxHpPlies;
                hp = value.Hp; maximum = ReadMaximum(value);
                // InitWrapper first releases the previous native handler and its
                // subscriptions, then the new handler reads this complete state.
                SyncShields(false);
                bar.Init(this);
            }
            else { unit = value; Sync(); }
        }

        static long ReadMaximum(FightBattleUnitState value)
            => value.LastMaxHp > 0 ? value.LastMaxHp : value.MaxHp;

        public void RefreshSource() { if (unit != null) Sync(); }
        void Update() => RefreshSource();
        void OnEnable() { if (unit != null) Sync(); }

        void Sync()
        {
            long previousHp = hp, previousMaximum = maximum;
            hp = unit.Hp; maximum = ReadMaximum(unit);
            SyncShields(true);
            if (maximum != previousMaximum) OnMaxHpUpdate?.Invoke(this, previousMaximum);
            if (hp != previousHp) OnHpUpdate?.Invoke(this, previousHp);
        }

        void SyncShields(bool notify)
        {
            var current = new HashSet<FightBattleStatusState>(unit.Statuses.Where(s => s != null && s.ShieldKind == FightBattleShieldKind.Persistent));
            foreach (var removed in shields.Keys.Where(s => !current.Contains(s)).ToArray())
            {
                var shield = shields[removed];
                shields.Remove(removed);
                foreach (long key in statuses.Where(p => p.Value.Shield == shield).Select(p => p.Key).ToArray()) statuses.Remove(key);
                shield.Entity.End();
            }
            foreach (var state in current)
            {
                long remaining = state.ShieldInitialized ? state.ShieldRemainValue : state.ShieldValue;
                bool added = !shields.TryGetValue(state, out var shield);
                if (added)
                {
                    shield = new BossPersistentShield(); shields.Add(state, shield);
                    statuses.Add(++nextStatus, new BossShieldStatus { Shield = shield });
                }
                long previous = shield.LastRemainValue;
                bool changed = added || previous != remaining || shield.ShieldValue != state.ShieldValue;
                shield.LastRemainValue = remaining; shield.ShieldValue = state.ShieldValue;
                if (notify && changed) OnShieldValueUpdate.Invoke(shield, shield.ShieldValue, remaining, previous);
            }
        }

        void OnDestroy() { fonts?.Dispose(); fonts = null; }
    }
}
