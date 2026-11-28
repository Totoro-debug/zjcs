using System;
using System.Collections.Generic;
using Zjcs.Official.BattleHudUI;
using UnityEngine.Events;

namespace Zjcs.Official.BattleSpeedUI
{
    // Projections of the state consumed by the complete selected client scripts.
    // Implementations own save data, conditions, clock and asynchronous operations.
    public interface IBattleSpeedBound { IBattleSpeedServices SpeedServices { set; } }
    public interface IBattleSpeedServices
    {
        IBattleSpeedPlayer MainPlayer { get; }
        object MainTeam { get; }
        IBattleSpeedPlayers Players { get; }
        IBattleSpeedSettings Settings { get; }
        IBattleSpeedStages Stages { get; }
        IBattleSpeedModes Modes { get; }
        IBattleSpeedLanguage Language { get; }
        IBattleSpeedMessages Messages { get; }
        IBattleSpeedRequests Requests { get; }
        IBattleSpeedFightRoot FightRoot { get; }
        IBattleSpeedGamePlayManager GamePlay { get; }
        IBattleSpeedTipDotSystem TipDots { get; }
        IBattleSpeedAudio Audio { get; }
        float MaxSpeed { get; }
    }
    public interface IBattleSpeedFightRoot
    {
        bool HasFightRoot { get; }
        BattleHudFight Fight { get; }
        IBattleSpeedStageInfo StageInfo { get; }
    }
    public interface IBattleSpeedFightComponent
    {
        float Speed { get; set; }
        event Action OnSpeedUpdate;
        IBattleSpeedStageInfo StageInfo { get; }
        long StageId { get; }
        FightCreateModeType FightCreateMode { get; }
    }
    public interface IBattleSpeedStageInfo { StageType Type { get; } bool JoinInMiddle { get; } }
    public interface IBattleSpeedStages
    {
        bool TryGet(long stageId, out IBattleSpeedStageInfo info);
        bool IsTeamChallengeStage(StageType type);
        bool IsDomainTeamChallengeStage(StageType type);
    }
    public interface IBattleSpeedModes { GamePlayModeType GetGamePlayModeByStageType(StageType type); }
    public interface IBattleSpeedSettings { IBattleSpeedBattleSettings Battle { get; } float RealTeamGameSpeed { get; } }
    public interface IBattleSpeedBattleSettings
    {
        List<float> Speeds { get; }
        List<string> SpeedUIs { get; }
        List<BattleSpeedMode> PlayModeSpeeds { get; }
        int RecordPlaybackSpeedDefaultIndex { get; }
    }
    public sealed class BattleSpeedMode { public GamePlayModeType Type; public List<BattleSpeedEntry> Speeds; }
    public sealed class BattleSpeedEntry { public int SpeedIndex; public List<int> Conditions; }
    public interface IBattleSpeedConditions { IBattleSpeedCondition GetCondition(int condition); }
    public interface IBattleSpeedCondition { bool IsMet(IBattleSpeedPlayer player); }
    public interface IBattleSpeedPlayer
    {
        bool IsBattleAccelerateLimited();
        PlayerFightState GameState { get; }
        IBattleSpeedConditions Conditions { get; }
        T GetBlackboardDataValue<T>(BattleSpeedBlackboardKey key);
        event Action<IBattleSpeedBlackboardKey, object> OnUpdateBlackboardData;
    }
    public interface IBattleSpeedPlayers
    {
        IBattleSpeedPlayerGame GameData { get; }
        UnityEvent OnTeamUpdate { get; }
        UnityEvent OnPlayerUpdate { get; }
    }
    public interface IBattleSpeedPlayerGame { bool IsGamePlayback { get; } IBattleSpeedRoleCharacter GameCharacter { get; } }
    public interface IBattleSpeedRoleCharacter { IBattleSpeedCharacter Character { get; } }
    public interface IBattleSpeedCharacter { bool IsMember { get; } }
    // Adapter roles, deliberately independent of the official numeric key IDs.
    public enum BattleSpeedBlackboardValue { GameSpeedClicked, MaxGameSpeed }
    public interface IBattleSpeedBlackboardKey { bool IsPlayerData { get; } }
    public sealed class BattleSpeedBlackboardKey : IBattleSpeedBlackboardKey
    {
        public BattleSpeedBlackboardValue Value { get; }
        public bool IsPlayerData => true;
        public BattleSpeedBlackboardKey(BattleSpeedBlackboardValue value) { Value=value; }
    }
    public sealed class BattleSpeedTextArguments { public string Key; public object[] Args; }
    public interface IBattleSpeedLanguage
    {
        string GetText(string key);
        string GetTextFormated(string key, params object[] args);
        BattleSpeedTextArguments GetBattleAccelerateLimitText();
    }
    public interface IBattleSpeedMessages
    {
        void SystemMsg(string text);
        void ShowErrText(int id, object[] args, bool showLog);
        void WarnSpeedOutOfRange(float speed, float maximum);
    }
    public sealed class BattleSpeedChangeRequest { public StageType StageType; public float Speed; }
    public interface IBattleSpeedChangeOperation { event Action<object> OnSuccess; }
    public interface IBattleSpeedRequests { IBattleSpeedChangeOperation ChangeSpeed(BattleSpeedChangeRequest request); }
    public interface IBattleSpeedGamePlayManager { event Action OnPlayGameFinished; void ResetTimeScale(); }
    public interface IBattleSpeedTipDotSystem { Action OnTipDotShowChanged { get; set; } bool IsShowTipDot { get; } }
    public interface IBattleSpeedAudio { void Post(uint eventId, UnityEngine.GameObject owner); }
}
