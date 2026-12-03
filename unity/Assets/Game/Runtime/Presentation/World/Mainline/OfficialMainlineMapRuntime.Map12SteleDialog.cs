using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEngine;
using Zjcs.Combat.Official;
using Zjcs.Official.PlayerPlay;
using Zjcs.Official.World.NativeMap12Labels;
using Zjcs.Official.WorldUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Offline.World;
using Zjcs.Presentation.Combat;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        private GameObject map12SteleDialog;
        private OfficialBattleAssistSelectionView map12SteleNpcPicker;
        private OfflineNpcAssistanceProgress map12NpcProgress;
        private FightOfficialNpcAssistanceCatalog map12NpcCatalog;
        private Map12SteleDialogServices map12SteleDialogServices;
        private Dictionary<string, string> map12NpcAssistanceNames;

        private void ShowMap12SteleDialog(Map10RuntimeEntity entity)
        {
            if (map12SteleDialog != null) return;
            OfficialMap12Stele stele = FindMap12Stele(entity);
            Map12LabelData labels = JsonUtility.FromJson<Map12LabelData>(
                Resources.Load<TextAsset>("Map12/Native/region-label-data").text);
            OfficialMap11UiAssets assets = Resources.Load<OfficialMap11UiAssets>(NativeUiResource("DynamicItems"));
            GameObject prefab = Resources.Load<GameObject>(NativeUiResource("BattleSteleWorldStageDialog"));
            if (labels == null || assets == null || prefab == null)
                throw new InvalidOperationException("Original Map12 battle stele dialog bindings are missing.");

            var root = Instantiate(prefab, hud.ui.OverlayRoot, false);
            map12SteleDialog = root;
            foreach (WorldMultiLanguageText text in root.GetComponentsInChildren<WorldMultiLanguageText>(true))
                text.Localizer = NativeUi.Text;
            var host = map12SteleDialogServices = new Map12SteleDialogServices(this, stele);
            var source = new WorldBattleSteleInitData
            {
                StageId = stele.StageId,
                PeriodicityGroupId = stele.PeriodicityGroupId,
                EntityLevel = stele.RegionLevel,
                EntitySubRank = stele.RegionSubRank,
                RegionSubRank = stele.RegionSubRank,
                MonsterLevelAdd = stele.MonsterLevelAdd,
                TeamMaxPlayer = map12Steles.Data.TeamMaxPlayer,
                RecommendCombatRatingIndex = map12Steles.Data.RecommendCombatRatingIndex,
                SupportTeam = stele.SupportTeam,
                CombatRatingLevelValues = stele.CombatRatingLevelValues,
                RuleIds = stele.RuleIds
            };
            var stage = new WorldStageUiContext
            {
                NameKey = "entity_" + entity.EntityClassId + "_name",
                DescriptionKey = "entity_" + entity.EntityClassId + "_desc",
                DialogIconPrefab = Resources.Load<GameObject>(NativeUiResource(entity.EntityClassId + "_DialogIcon")),
                Background = assets.mapBackground,
                IsActive = () => !closed && battleController == null && !IsEntityLocked(entity),
                StartStage = _ => StartEntityStage(entity, null),
                Close = CloseMap12SteleDialog
            };
            WorldBattleSteleContextFactory.Bind(stage, source, labels, host);
            root.GetComponent<StageDialog>().Init(stage);
            root.GetComponent<WorldPopupWindow>().Show();
        }

        private void CloseMap12SteleDialog()
        {
            if (map12SteleDialog == null) return;
            GameObject root = map12SteleDialog;
            map12SteleDialog = null;
            map12SteleDialogServices = null;
            root.GetComponent<WorldPopupWindow>().Hide(() => Destroy(root));
        }

        private void OpenMap12SteleNpcPicker(OfficialMap12Stele stele)
        {
            if (map12SteleNpcPicker != null) return;
            map12NpcProgress ??= OfflineNpcAssistanceProgress.Open(new ProfileSlotCatalog(persistentDataPath), slotId);
            map12NpcCatalog ??= OfficialCombatAssetCatalog.LoadDefault().LoadNpcAssistance();
            TextAsset names = Resources.Load<TextAsset>("Map12/Team/npc-assistance-texts");
            var namesCatalog = names == null ? null : JsonUtility.FromJson<Map12TeamInviteTextCatalog>(names.text);
            if (namesCatalog?.texts == null)
                throw new InvalidOperationException("Original NPC assistance names are missing.");
            map12NpcAssistanceNames ??= namesCatalog.texts.ToDictionary(value => value.key, value => value.value,
                StringComparer.Ordinal);
            var portraits = OfficialBattleNpcPortraitCatalog.Load();
            int maximum = Math.Max(0, map12Steles.Data.TeamMaxPlayer - 1);
            string entryId = Map12SteleAssistKey(stele.PlacementId);
            map12SteleNpcPicker = new OfficialBattleAssistSelectionView(hud.ui.OverlayRoot,
                Map12SteleAssistCandidates(entryId, maximum, portraits, retainSelection: true), maximum,
                (npcId, selected) => SelectMap12SteleAssist(entryId, maximum, portraits, npcId, selected),
                () =>
                {
                    CloseMap12SteleNpcPicker();
                    map12SteleDialogServices?.RaiseTeamUpdated();
                }, CloseMap12SteleNpcPicker,
                presentation: new OfficialBattleAssistSelectionView.Presentation
                {
                    Title = "选择助战伙伴",
                    FallbackLocalizer = NativeUi.Text,
                    ClampedScrollSensitivity = 35f
                });
        }

        private List<OfficialBattleAssistSelectionView.Candidate> Map12SteleAssistCandidates(string entryId,
            int maximum, OfficialBattleNpcPortraitCatalog portraits, bool retainSelection = false)
        {
            int playType = WorldBattleSteleTeamTarget.TargetCatalog;
            var candidates = OfflineNpcAssistanceCandidates.Build(map12NpcCatalog,
                OfflineNpcAssistCandidateMode.TeamInvite, 0, progression.Player.Level, MapAssistFriendships(),
                progressionSave.StoryCount, OfficialMap12NpcBattleModelView.HasBinding, null,
                map12NpcProgress.Selected(playType, entryId), maximum, DateTimeOffset.UtcNow.ToUnixTimeSeconds(), false);
            if (retainSelection)
                PruneMapAssistSelection(map12NpcProgress, playType, entryId, candidates, maximum);

            return candidates.Select(candidate =>
            {
                string key = map12NpcCatalog.NpcNameKey(candidate.NpcClassId);
                return new OfficialBattleAssistSelectionView.Candidate
                {
                    Id = candidate.NpcClassId,
                    Name = map12NpcAssistanceNames.TryGetValue(key, out string name) ? name : key,
                    Portrait = portraits.Find(candidate.NpcClassId),
                    UseNameWhenPortraitMissing = true,
                    Available = candidate.Available,
                    Selected = candidate.Selected,
                    FriendshipLevel = candidate.FriendshipLevel,
                    FriendshipBlocked = candidate.FriendshipBlocked,
                    Reason = candidate.ModelAvailable ? MainlineAssistReason(candidate) : "本地战斗模型未安装"
                };
            }).ToList();
        }

        private void SelectMap12SteleAssist(string entryId, int maximum, OfficialBattleNpcPortraitCatalog portraits,
            int npcId, bool selected)
        {
            if (map12SteleNpcPicker == null) return;
            var rows = Map12SteleAssistCandidates(entryId, maximum, portraits);
            var candidate = rows.Single(value => value.Id == npcId);
            var change = ChangeAssistSelection(map12NpcProgress, WorldBattleSteleTeamTarget.TargetCatalog,
                entryId, candidate, selected, maximum);
            if (change == AssistSelectionChange.LimitReached) ShowAssistSelectionLimit(maximum);
            map12SteleNpcPicker.Refresh(change == AssistSelectionChange.Saved
                ? Map12SteleAssistCandidates(entryId, maximum, portraits) : rows, maximum);
        }

        private void CloseMap12SteleNpcPicker()
        {
            var view = map12SteleNpcPicker;
            map12SteleNpcPicker = null;
            view?.CloseAnimated();
        }

        private static string Map12SteleAssistKey(int placementId) => "map12-stele:" + placementId;

        [Serializable]
        private sealed class Map12TeamInviteTextCatalog
        {
            public string manifest;
            public Map12TeamInviteText[] texts;
        }

        [Serializable]
        private sealed class Map12TeamInviteText
        {
            public string key;
            public string value;
        }

        private sealed class Map12SteleDialogServices : IWorldBattleSteleServices, IPlayerPlayServices,
            IPlayerPlayStateSource
        {
            private readonly OfficialMainlineMapRuntime host;
            private readonly OfficialMap12Stele stele;
            private readonly PlayerPlayStateModule playState;
            public Map12SteleDialogServices(OfficialMainlineMapRuntime host, OfficialMap12Stele stele)
            {
                this.host = host; this.stele = stele;
                playState = new PlayerPlayStateModule(this);
            }
            public int PlayerSubRank => host.progression.Player.SubRank;
            public long PlayerCombatRating => host.progression.EvaluateProps(DateTimeOffset.UtcNow.ToUnixTimeSeconds()).CombatRating;
            public int? TeamMembers
            {
                get
                {
                    var selected = host.map12NpcProgress?.Selected(WorldBattleSteleTeamTarget.TargetCatalog,
                        Map12SteleAssistKey(stele.PlacementId));
                    return selected == null || selected.Count == 0 ? (int?)null : selected.Count + 1;
                }
            }
            public event Action TeamPlayerAdded, TeamPlayerRemoved, TeamUpdated;
            public PlayerPlayStateModule PlayStateModule => playState;
            IPlayerPlayStateSource IPlayerPlayServices.MainPlayer => this;
            public IEnumerable<IPlayerPlayState> GetStates() => Array.Empty<IPlayerPlayState>();
            public PlayerPlayStateExitHandleBase GetExitHandle(IPlayerPlayState state, IPlayerPlayAction action,
                IPlayerPlayActionEnv env) => null;
            public void Notify(PlayerPlayText text) => Notify(text.Key);
            public void Error(string message) => Debug.LogError(message, host);
            public PlayerPlayStageInfo GetStageInfo(int stageId)
            {
                if (!host.stages.TryGetValue(stageId, out Map10RuntimeStage stage))
                    throw new InvalidOperationException("Original Map12 stele stage is missing: " + stageId);
                return new PlayerPlayStageInfo(stele.SupportTeam, stage.JoinInMiddle, stage.Background,
                    stage.LeaveInPreparing, stage.LeaveInPlaying);
            }
            public string Compact(long value) => WorldBattleReportNumberFormat.Compact(value);
            public void OpenTeam(WorldBattleSteleTeamTarget target)
            {
                if (target.StageId != stele.StageId || target.GroupId != stele.PeriodicityGroupId)
                    throw new InvalidOperationException("Original Map12 stele team target changed.");
                host.OpenMap12SteleNpcPicker(stele);
            }
            public void Confirm(string key, Action accepted) => host.ConfirmMap12Stele(key, accepted);
            public void Notify(string key) => host.hud.ShowOfficialNotice(host.NativeUi.Text(key));
            public void PopulateRewardPreview(Transform slot, int[] ruleIds, int level, int subRank)
            {
                if (!ruleIds.SequenceEqual(stele.RuleIds)) throw new InvalidOperationException("Map12 stele reward rules changed.");
                var assets = Resources.Load<OfficialMap11UiAssets>(host.NativeUiResource("DynamicItems"));
                OfficialMap12SteleRewardView.Populate(slot, host.map12Steles, stele, assets,
                    host.MapProfile.NativeUiRoot, host.NativeUi.Text,
                    item => host.hud.ShowOfficialNotice(host.NativeUi.Text("item_" + item + "_name")));
            }
            public void RaiseTeamUpdated() => TeamUpdated?.Invoke();
        }

        private void ConfirmMap12Stele(string key, Action accepted)
        {
            GameObject prefab = Resources.Load<GameObject>(NativeUiResource("ConfirmDialog"));
            if (prefab == null) throw new InvalidOperationException("Original confirmation dialog is missing.");
            GameObject root = Instantiate(prefab, hud.ui.OverlayRoot, false);
            foreach (WorldMultiLanguageText text in root.GetComponentsInChildren<WorldMultiLanguageText>(true))
                text.Localizer = NativeUi.Text;
            WorldConfirmDialog dialog = root.GetComponent<WorldConfirmDialog>();
            if (dialog == null) throw new InvalidOperationException("Original confirmation component is missing.");
            dialog.Init(key, accepted);
            dialog.CloseWindow = () => dialog.PopupWindow.Hide(() => Destroy(root));
            dialog.PopupWindow.Show();
        }

        private void AddMap12SteleNpcUnits(FightBattleCheckpoint checkpoint, Map10RuntimeBattleScene scene,
            Map10RuntimeFactionInfo playerFaction, int moveMask, OfficialMap12Stele stele)
        {
            if (stele == null) return;
            map12NpcProgress ??= OfflineNpcAssistanceProgress.Open(new ProfileSlotCatalog(persistentDataPath), slotId);
            map12NpcCatalog ??= OfficialCombatAssetCatalog.LoadDefault().LoadNpcAssistance();
            IReadOnlyList<int> selected = map12NpcProgress.Selected(WorldBattleSteleTeamTarget.TargetCatalog,
                Map12SteleAssistKey(stele.PlacementId));
            int maximum = Math.Max(0, map12Steles.Data.TeamMaxPlayer - 1);
            if (selected.Count > maximum) throw new InvalidOperationException("Map12 stele NPC roster exceeds the original team capacity.");
            if (selected.Count == 0) return;
            IReadOnlyList<OfflineNpcAssistCandidate> candidateRows =
                OfflineNpcAssistanceCandidates.Build(map12NpcCatalog,
                    OfflineNpcAssistCandidateMode.TeamInvite, 0, progression.Player.Level,
                    MapAssistFriendships(), progressionSave.StoryCount,
                    npcId => OfficialMap12NpcBattleModelView.HasBinding(npcId), null, selected,
                    maximum, DateTimeOffset.UtcNow.ToUnixTimeSeconds(), false);
            var candidateById = candidateRows.ToDictionary(value => value.NpcClassId);
            foreach (int npcId in selected)
            {
                if (!candidateById.TryGetValue(npcId, out OfflineNpcAssistCandidate candidate)
                    || !candidate.Available)
                    throw new InvalidOperationException("Selected Map12 stele NPC no longer meets the original assistance conditions: " + npcId);
            }
            AddAssistNpcUnits(checkpoint, scene, playerFaction, moveMask, selected, map12NpcCatalog,
                "Original Map12 stele scene has no player entry position.",
                "Original Map12 stele scene has too few NPC entry positions.");
        }
    }
}
