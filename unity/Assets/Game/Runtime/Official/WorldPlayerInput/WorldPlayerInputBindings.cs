using System;
using System.Collections.Generic;
using UnityEngine;
using Cysharp.Threading.Tasks;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityClientComponents;
using Zjcs.Official.EntityWorldInput;
using Zjcs.Official.MapCharacterViews;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.World.NativeTerrain.Common;
using Object = UnityEngine.Object;
namespace Zjcs.Official.WorldPlayerInput
{
public interface IMapActorInputTarget : IProfessionInfoTarget
{
    bool IsPlayer { get; }
    bool TryGetActorName(out string name);
}
public interface IMapPlayerInputTargets
{ IMapActorInputTarget GetTargetData(CharacterComponentData character); }
public interface IMapPlayerInputIcons
{ PlayerInfoUI MeInfoUI { get; } PlayerInfoUI OtherInfoUI { get; } }
public interface IMapActorInputLiteInfo { string Name { get; } }
public interface IMapActorInputNames
{ bool TryGetLiteInfoFromCache(long id,out IMapActorInputLiteInfo info); }
public interface IMapPlayerInputFight { long GameMapId { get; } }
public interface IMapPlayerInputPlayer
{
    long Id { get; }
    IEnumerable<KeyValuePair<long,IMapPlayerInputFight>> CurrentGames { get; }
}
public interface IMapPlayerInputMap : IWorldInputSupport
{ void FireOnClickEntityInput(ECViewEntityData entity,Pos2d position,bool isLogicClick); }
public interface IMapPlayerInputContext
{
    IMapPlayerInputPlayer MainPlayer { get; }
    UniTask<object> GetPlayerBriefInfo(long playerId);
    UniTask SwitchInGame(long gameId);
    object BuildPlayerBriefInfo(IMapPlayerInputPlayer player,bool isOnline);
    int GetSkillGroupId(StageType stage,long playerId,long targetId);
    UniTask Popup(Action<IProfessionPlayerInfoDetailPanel> initialize);
}
}
