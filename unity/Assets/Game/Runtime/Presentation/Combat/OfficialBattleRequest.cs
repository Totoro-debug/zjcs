using System;
using UnityEngine;
using Zjcs.Combat.Official;
using Zjcs.Offline.Progression;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.BattleRoundUI;

namespace Zjcs.Presentation.Combat
{
    // Mode-owned guard facts; the common HUD supplies its completed photograph
    // to the original card's temporary-appearance request.
    public sealed class OfficialBattleRoundGuardAppearance
    {
        public BattleRoundGuardKind Kind;
        public Sex Sex;
        public int Profession;
        public static OfficialBattleRoundGuardAppearance Arena(Sex sex, int profession) =>
            new OfficialBattleRoundGuardAppearance { Kind = BattleRoundGuardKind.Arena, Sex = sex, Profession = profession };
    }

    public interface IOfficialBattleCharacterSexSource
    {
        string Sex { get; }
    }

    /// <summary>Mode adapter inputs. Checkpoint contains official grid, roster, skills and result
    /// rules. The common module owns HUD, scene, movement, cooldowns, turns and statistics.
    /// Rewards and durable mode transactions remain with the caller.</summary>
    public sealed class OfficialBattleRequest
    {
        // Required. A fresh checkpoint starts once; use RestoreCheckpoint for persisted state.
        // Each request owns one active session until DisposeSession; mode rewards are committed
        // only after CanCompleteBattle (including the final hit presentation).
        public FightBattleCheckpoint Checkpoint;
        public Transform WorldRoot;
        public Transform HudParent;
        public IProfessionStoryNodeRegister StoryNodes;
        public OfficialBattleHostPresentation HostPresentation;
        // Optional mode adapter. The controller invokes it at the same completion boundaries
        // exposed by its public events, so mode runners do not need to subscribe manually.
        public IOfficialBattleModeAdapter ModeAdapter;
        // The common module resolves Battle.Speeds/PlayModeSpeeds from CombatAssets during Begin.
        // The mode supplies only its official condition evaluation; absent evaluation keeps
        // conditional speeds locked. No second initialization call is required.
        public int SpeedModeType;
        public Func<int, bool> SpeedConditionMet;
        // Optional presentation adapters. Omitted resolvers use the shared official catalogs;
        // maps with a captured player portrait or a version-specific NPC catalog override them.
        public Func<int, Sprite> SkillIcon;
        // Partial override: null results use the shared official monster/fallback catalog.
        public Func<FightBattleUnitState, Sprite> TimelinePortrait;
        public Func<FightBattleUnitState, OfficialBattleRoundGuardAppearance> TimelineGuardAppearance;
        public Func<FightBattleUnitState, string> ModelKey;
        public Func<FightBattleUnitState, FightBattleStepEvent, string> AnimationForEvent;
        public OfficialCombatAssetCatalog CombatAssets;
        public OfficialBattleModelCatalog ModelCatalog;
        public OfficialBattleHudCatalog HudCatalog;
        public bool RestoreCheckpoint;
        public Func<FightBattleUnitState, Sprite> TimelineFactionIcon;
        public int EnvironmentGameId;
        // A theme already selected by the mode. Zero uses original stage/scene music.
        public int FightThemeId;
        public bool? EnvironmentIsDay;
        public Func<FightBattleUnitState, string> AnimationGroupResolver;
        public OfflineMainlineProgressSession StatueProgress;
        public OfficialBattleSessionOptions Options;
        public Func<FightBattleUnitState, IOfficialBattleNativeModel> NativeNpcFactory;
        public OfficialBattlePlayerAppearanceSource PlayerAppearance;
        // Optional per-unit profiles for additional adventurers in the same battle.
        public Func<FightBattleUnitState, OfficialBattlePlayerAppearanceSource> PlayerAppearanceResolver;
        // Optional override for sound leaves inside native FightSkill graphs.
        // With an official environment and presentation camera, the common module
        // otherwise acquires the original Wwise scene listener and shared engine.
        public IProfessionSoundHost SkillPlayableSoundHost;
        // Local entry pacing; not an official battle rule.
        public float InitialStepDelay = 0.8f;
    }
}
