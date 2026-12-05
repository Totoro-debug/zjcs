using System;
using System.Threading;
using Cysharp.Threading.Tasks;
using Zjcs.Official.EntityClientComponents;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldPlayerInput;
namespace Zjcs.Official.CharacterHonorPlayables
{
    public interface IHonorTitleCancellation:IDisposable { CancellationToken Token { get; } }
    public interface IHonorTitleItems { bool TryGetValue(HonorType type,out int value); }
    public interface IHonorTitleAppearance { IHonorTitleItems HonorItemDict { get; } }
    public interface IHonorTitleLiteInfo { IHonorTitleAppearance AppearanceData { get; } }
    public interface IHonorTitleState
    {
        long MainPlayerId { get; }
        int WorldFastTransferActionId { get; }
        int ActionClassId(ActionAgentActionData action);
        IHonorTitleCancellation CreateCancellation();
        IMapActorInputTarget GetTargetData(CharacterComponentData character);
        UniTask<IHonorTitleLiteInfo> GetLiteInfo(IMapActorInputTarget target,CancellationToken cancellationToken);
    }
}
