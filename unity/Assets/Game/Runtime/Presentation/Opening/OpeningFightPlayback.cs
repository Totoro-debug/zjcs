using System;
using System.Collections;
using System.Collections.Generic;
using Zjcs.Combat.Official;
using Zjcs.Official.BattleRoundUI;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Presentation.Combat;

namespace Zjcs.Presentation.Opening
{
    /// <summary>
    /// Replays the pinned CreatePlayerFightRecord through the client message order:
    /// start messages, then each round's steps at the record's own relative times.
    /// </summary>
    public sealed class OpeningFightPlayback
    {
        private const float SkipButtonDelaySeconds = 0.5f;

        private readonly OpeningAssets assets;
        private readonly OpeningUiView ui;
        private readonly Action<string> log;
        private readonly Func<bool> showSkipButton;
        private readonly OfficialBattleModelCatalog models;
        private readonly Transform world;
        private readonly OpeningBattlefield battlefield;
        private readonly Dictionary<int, Transform> units = new Dictionary<int, Transform>();
        private GameObject hud;
        private GameObject skipButton;
        private TMPro.TMP_Text roundText;
        private string roundTemplate = string.Empty;
        private OfficialBattleSceneTimelineView timeline;
        private readonly Dictionary<int, BattleRoundData> rounds = new Dictionary<int, BattleRoundData>();
        private int actingEntityId;
        private OpeningBattlePresentation presentation;
        private OfficialBattleRecordedEntityPlayback nativePlayback;
        private OpeningRecordBattleClock clock;
        private bool skipRequested;
        private bool skipButtonPending;
        private float skipButtonAvailableAt;

        public OpeningFightPlayback(OpeningAssets assets, OpeningUiView ui, OfficialBattleModelCatalog models,
            Transform world, OpeningBattlefield battlefield, Func<bool> showSkipButton, Action<string> log)
        {
            this.assets = assets ?? throw new ArgumentNullException(nameof(assets));
            this.ui = ui ?? throw new ArgumentNullException(nameof(ui));
            this.models = models;
            this.world = world ?? throw new ArgumentNullException(nameof(world));
            this.battlefield = battlefield;
            this.showSkipButton = showSkipButton ?? (() => false);
            this.log = log ?? (_ => { });
        }

        public bool SkipRequested => skipRequested;
        public bool FastForwardRequestedByInput { get; private set; }
        public bool Finished { get; private set; }
        public int Round { get; private set; }
        public int SpawnedUnits => units.Count;
        public int PreparedUnits { get; private set; }
        public int TimelineItems => timeline == null ? 0 : timeline.Driver.DataList.Count;
        public int DamageNumbers { get; private set; }
        public OfficialBattleRecordedEntityPlayback NativePlayback => nativePlayback;

        public void RequestFastForward()
        {
            FastForwardRequestedByInput = true;
            skipRequested = true;
        }

        /// <summary>
        /// Official order: the stage scene loads, then GAME_ENTITY_LIST places every
        /// unit, and only then does the story controller play BeforeFight.
        /// </summary>
        public IEnumerator Prepare()
        {
            var loading = System.Diagnostics.Stopwatch.StartNew();
            bool report = !string.IsNullOrEmpty(Environment.GetEnvironmentVariable("ZJCS_RESOURCE_LOADING_OUTPUT"));
            void Step(string name)
            {
                if (report) log("[ResourceLoading] opening." + name + " " + loading.Elapsed.TotalMilliseconds.ToString("F1") + " ms");
                loading.Restart();
            }
            OpeningRecord record = assets.Record;
            MountPresentation();
            Step("presentation");
            yield return null;
            MountHud();
            Step("record-hud");
            yield return null;

            Step("effects");
            yield return null;
            loading.Restart();
            foreach (OpeningRecordEntity entity in record.Entities)
            {
                TryCreateUnit(entity);
                if (loading.Elapsed.TotalMilliseconds >= 8)
                {
                    Step("unit-" + entity.EntityId);
                    yield return null;
                    loading.Restart();
                }
            }
            UpdateRoundText();
            RebuildTimeline();
            yield return null;
        }

        public IEnumerator Play()
        {
            OpeningRecord record = assets.Record;
            if (units.Count == 0 && PreparedUnits == 0)
            {
                MountPresentation();
                MountHud();
                foreach (OpeningRecordEntity entity in record.Entities)
                {
                    TryCreateUnit(entity);
                }
                yield return null;
            }

            if (timeline) timeline.SetPlaying(true);
            skipButtonPending = showSkipButton();
            skipButtonAvailableAt = Time.time + SkipButtonDelaySeconds;

            for (int roundIndex = 0; roundIndex < record.Rounds.Count; roundIndex++)
            {
                if (skipRequested) break;
                OpeningRecordRound round = record.Rounds[roundIndex];
                float roundStart = Time.time;
                foreach (OpeningRecordStep step in round.Steps)
                {
                    if (skipRequested) break;
                    float dispatchAt = roundStart + step.Time / record.FightSpeed;
                    while (!skipRequested && Time.time < dispatchAt)
                    {
                        if (clock.Error != null) throw new InvalidOperationException("Recorded battle presentation failed.", clock.Error);
                        ShowSkipButtonWhenReady();
                        yield return null;
                    }
                    ShowSkipButtonWhenReady();
                    if (skipRequested) break;
                    Dispatch(step);
                }
                yield return null;
            }

            if (clock.Error != null) throw new InvalidOperationException("Recorded battle presentation failed.", clock.Error);
            if (skipRequested) ApplyFastForwardSnapshot(record);

            Finished = true;
            if (timeline) timeline.SetPlaying(false);
            // The graph's LeaveFight notification owns scene teardown, as in a live battle.
        }

        public void Dispose()
        {
            if (nativePlayback != null)
            {
                nativePlayback.Dispose(); nativePlayback = null;
            }
            if (clock) clock.Playback = null;
            units.Clear(); rounds.Clear();
            if (presentation) UnityEngine.Object.Destroy(presentation.gameObject);
            if (hud) UnityEngine.Object.Destroy(hud);
            hud = null; skipButton = null; timeline = null;
        }

        private void UpdateRoundText()
        {
            if (roundText == null) return;
            int total = assets.Record.Rounds.Count;
            int current = Mathf.Clamp(Round + 1, 1, Mathf.Max(1, total));
            if (string.IsNullOrEmpty(roundTemplate)) roundText.text = current + "/" + total;
            else roundText.text = roundTemplate.Replace("{0}", current.ToString())
                .Replace("{1}", total.ToString());
        }

        private void ShowSkipButtonWhenReady()
        {
            if (!skipButtonPending || Time.time < skipButtonAvailableAt || skipButton == null) return;
            skipButtonPending = false;
            skipButton.SetActive(true);
        }

        private void MountPresentation()
        {
            if (presentation != null) return;
            var go = new GameObject("OpeningBattlePresentation");
            go.transform.SetParent(world, false);
            presentation = go.AddComponent<OpeningBattlePresentation>();
            presentation.Initialize(battlefield.StageCamera);
            clock = go.AddComponent<OpeningRecordBattleClock>();
            var grid = new FightBattleGrid { Width = battlefield.Size.x, Height = battlefield.Size.y };
            foreach (var cell in assets.Stage.Cells)
                grid.Cells.Add(new FightBattleGridCell { X = cell.X, Y = cell.Y, GroundType = cell.Ground, Height = cell.Height });
            nativePlayback = new OfficialBattleRecordedEntityPlayback(world, ui.Root,
                grid,
                models, assets.Record.StageId, assets.Stage.Type, battlefield.StageCamera, assets.Stage.GameId);
            clock.Playback = nativePlayback;
            clock.Speed = assets.Record.FightSpeed;
            var initial = new List<Dictionary<string, object>>();
            foreach (var entity in assets.Record.Entities) initial.Add(entity.Raw);
            RestoreRoundQueue(initial);
        }

        private void RestoreRoundQueue(IEnumerable<Dictionary<string, object>> entities)
        {
            var previous = new Dictionary<int, BattleRoundData>(rounds);
            rounds.Clear(); actingEntityId = 0;
            foreach (var entity in entities)
            {
                var driver = OfficialBattleRecordedEntityPlayback.Component(entity, "FightRoundDriverComponent");
                if (driver == null) continue;
                if (driver.TryGetValue("CurActingEntityId", out var acting) && acting is Dictionary<string, object> actor)
                    actingEntityId = OpeningJson.Int(actor, "EntityId");
                foreach (object value in OpeningJson.Array(driver["DataList"], "recorded round queue"))
                {
                    var data = OpeningJson.Object(value, "recorded round data");
                    int id = OpeningJson.Int(OpeningJson.Object(data["EntityId"], "round entity"), "EntityId");
                    double pre = OpeningJson.Number(data, "PreTime"), next = OpeningJson.Number(data, "NextTime");
                    // Initial entries are one complete interval after zero; recorded advances/delays keep that interval.
                    rounds.Add(id, new BattleRoundData { EntityId = id, PreTime = pre, NextTime = next,
                        Interval = previous.TryGetValue(id, out var saved) ? saved.Interval : next - pre });
                }
            }
        }

        private void MountHud()
        {
            if (!assets.Ui.Prefabs.ContainsKey("record_fight_hud"))
            {
                log("官方录像战斗面板未随载荷交付，跳过 HUD");
                return;
            }
            hud = ui.Create("record_fight_hud");
            hud.SetActive(true);
            Transform dynamicContent = hud.transform.Find("Content/Top/DynamicContent");
            if (dynamicContent != null) presentation.MountBossHud(dynamicContent);
            foreach (TMPro.TMP_Text text in hud.GetComponentsInChildren<TMPro.TMP_Text>(true))
            {
                if (!text.name.EndsWith("RoundText", StringComparison.Ordinal)) continue;
                roundText = text;
                roundTemplate = text.text ?? string.Empty;
                break;
            }
            if (roundText == null) log("官方录像回合文本节点缺失");
            timeline = OfficialBattleSceneTimelineView.Mount(hud, battlefield.StageCamera);
            skipButton = FindNode(hud, "SkipBtn");
            if (skipButton != null)
            {
                skipButton.SetActive(false);
                Button button = skipButton.GetComponent<Button>() ?? skipButton.GetComponentInChildren<Button>(true);
                if (button != null)
                {
                    button.onClick.RemoveAllListeners();
                    button.onClick.AddListener(RequestFastForward);
                }
            }
        }

        private static GameObject FindNode(GameObject root, string suffix)
        {
            foreach (Transform child in root.GetComponentsInChildren<Transform>(true))
                if (child.name.EndsWith(suffix, StringComparison.Ordinal)) return child.gameObject;
            return null;
        }

        private void Dispatch(OpeningRecordStep step)
        {
            switch (step.MessageType)
            {
                case "GAME_ENTITY_ADD":
                    if (step.Data.TryGetValue("Entity", out object raw) && raw is Dictionary<string, object> entity)
                        AddEntity(entity);
                    break;
                case "GAME_ENTITY_REMOVE":
                    if (step.Data.TryGetValue("EntityId", out object removed) && removed is Dictionary<string, object> id)
                        RemoveEntity(OpeningJson.Int(id, "EntityId"));
                    break;
                case "GAME_MODIFACTION_RUN":
                    ApplyModification(step);
                    break;
                case "GAME_PLAY_STATUS_CHANGE":
                    break;
                case "GAME_FASTFORWARD":
                    skipRequested = true;
                    break;
                case "GAME_MODIFACTION_RUN_BATTLE_END":
                case "GAME_MODIFACTION_RUN_END":
                    break;
                default:
                    log("录像步骤类型未处理: " + step.MessageType);
                    break;
            }
        }

        private void AddEntity(Dictionary<string, object> raw)
        {
            var entity = OpeningRecordEntity.Parse(raw);
            nativePlayback.Add(raw);
            RegisterUnit(entity);
            if (entity.Components.Contains("FightDamageComponent"))
            {
                DamageNumbers++;
                presentation.RefreshRecordedHud();
                RebuildTimeline();
            }
        }

        public static string FormatBattleNumber(long value) => OfficialBattleSceneView.FormatBattleNumber(value);

        private void RemoveEntity(int entityId)
        {
            nativePlayback.Remove(entityId);
            rounds.Remove(entityId);
            presentation?.RemoveUnit(entityId);
            units.Remove(entityId);
            if (actingEntityId == entityId) actingEntityId = 0;
            RebuildTimeline();
        }

        private void ApplyModification(OpeningRecordStep step)
        {
            string type = step.DataType;
            switch (type)
            {
                case "FightRoundActingDataModification":
                    PlayActing(step);
                    break;
                case "FightRoundNewModification":
                    Round = OpeningJson.Int(step.Data, "GlobalRound");
                    UpdateRoundText();
                    RebuildTimeline();
                    break;
                case "FightRoundUpdateDataModification":
                    ApplyRoundUpdate(step);
                    break;
                case "FightPersonalRoundNewModification":
                case "FightRootStatusDataModification":
                    break;
                case "FightStatusInvokeModification":
                    nativePlayback.InvokeStatus(OpeningJson.Int(OpeningJson.Object(step.Data["EntityId"], "status id"), "EntityId"));
                    break;
                case "FightRoundRemoveDataModification":
                    rounds.Remove(OpeningJson.Int(OpeningJson.Object(step.Data["RoundEntityId"], "round entity"), "EntityId"));
                    RebuildTimeline();
                    break;
                case "FightRoleEnemyInViewModification":
                case "FightRoundFinishModification":
                    break;
                case "FightRoleResilienceModification":
                    nativePlayback.UpdateResilience(OpeningJson.Int(OpeningJson.Object(step.Data["EntityId"], "resilience owner"), "EntityId"),
                        (long)OpeningJson.Number(step.Data, "CurrentResilience"));
                    break;
                default:
                    break;
            }
        }

        private void ApplyRoundUpdate(OpeningRecordStep step)
        {
            if (!step.Data.TryGetValue("Data", out object raw) || !(raw is Dictionary<string, object> data)) return;
            if (!data.TryGetValue("EntityId", out object idValue) || !(idValue is Dictionary<string, object> id)) return;
            int entityId = OpeningJson.Int(id, "EntityId");
            if (entityId <= 0) return;
            if (!rounds.TryGetValue(entityId, out var entry))
                throw new InvalidOperationException("Recorded round update has no original queue entry: " + entityId);
            entry.PreTime = OpeningJson.Number(data, "PreTime");
            entry.NextTime = OpeningJson.Number(data, "NextTime");
            RebuildTimeline();
        }

        private void RebuildTimeline()
        {
            if (!timeline) return;
            timeline.RefreshRecorded(nativePlayback.State, rounds.Values, actingEntityId,
                presentation.RoundPortrait, presentation.RoundFaction, timeline.IsPlaying);
        }

        private void PlayActing(OpeningRecordStep step)
        {
            if (!step.Data.TryGetValue("RoundEntityId", out object raw) || !(raw is Dictionary<string, object> id)) return;
            int entityId = OpeningJson.Int(id, "EntityId");
            actingEntityId = entityId;
            RebuildTimeline();
        }

        private void ApplyFastForwardSnapshot(OpeningRecord record)
        {
            foreach (var round in record.Rounds)
                foreach (var step in round.Steps)
                    if (step.MessageType == "GAME_FASTFORWARD"
                        && step.Data.TryGetValue("EcEntities", out var raw) && raw is List<object> values)
                    {
                        var snapshot = new List<Dictionary<string, object>>();
                        foreach (var value in values) snapshot.Add(OpeningJson.Object(value, "snapshot entity"));
                        nativePlayback.ApplySnapshot(snapshot);
                        foreach (int id in new List<int>(units.Keys))
                            if (!nativePlayback.UnitTransform(id)) { units.Remove(id); presentation.RemoveUnit(id); }
                        foreach (var entity in snapshot) RegisterUnit(OpeningRecordEntity.Parse(entity));
                        RestoreRoundQueue(snapshot);
                        presentation.RefreshRecordedHud(); RebuildTimeline();
                        return;
                    }
        }

        private void TryCreateUnit(OpeningRecordEntity entity)
        {
            nativePlayback.Add(entity.Raw);
            RegisterUnit(entity);
        }

        private void RegisterUnit(OpeningRecordEntity entity)
        {
            Transform body = nativePlayback.UnitTransform(entity.EntityId);
            if (!body || units.ContainsKey(entity.EntityId)) return;
            units.Add(entity.EntityId, body);
            PreparedUnits++;
            presentation.TrackRecordedUnit(entity.EntityId, nativePlayback.State);
        }
    }
}
