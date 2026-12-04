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

[RequireComponent(typeof(IMyMapController))]
public abstract class WorldActorInputBase : AWorldEntityInput
{
	protected MyEntity mMyEntity;

	protected IMyMapController mMyMapCharacter;

	public override MyEntity MyEntity => mMyEntity;

	public IMapActorInputTarget TargetData
	{
		get
		{
			if (mMyMapCharacter == null)
			{
				return null;
			}
			return (IMapActorInputTarget)mMyMapCharacter.MapCharacter?.Character?.TargetData;
		}
	}

	public IWorldActorInputBlockManager WorldActorInputBlockManager { get; set; }

	public IMapActorInputNames PlayerLiteInfoManager { get; set; }

	protected virtual void Awake()
	{
		mMyEntity = ((Component)this).GetComponent<MyEntity>();
		mMyMapCharacter = mMyEntity.GetECView<ECMapCharacterBaseView>();
	}

	public override bool ClickByColliderCheck()
	{
		IMapCharacterIdentity characterComponent = mMyMapCharacter.MapCharacter?.Character;
		if (characterComponent == null)
		{
			return false;
		}
		if (WorldActorInputBlockManager.ShouldBlock(characterComponent.PlayerId))
		{
			return false;
		}
		return true;
	}

	public override bool ClickByGridCheck()
	{
		return false;
	}

	public override string GetEntityMenuItemKey()
	{
		IMapActorInputLiteInfo playerLiteInfo;
		if (!TargetData.TryGetActorName(out var name))
		{
			return PlayerLiteInfoManager.TryGetLiteInfoFromCache(TargetData.TargetId, out playerLiteInfo) ? playerLiteInfo.Name : string.Empty;
		}
		return name;
	}

	public override bool ConflictWithInput(AWorldEntityInput input)
	{
		return false;
	}
}
}
