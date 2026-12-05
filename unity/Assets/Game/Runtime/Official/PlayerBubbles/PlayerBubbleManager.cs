// Complete current original class; see player-bubble-manager receipt.
namespace Zjcs.Official.PlayerBubbles
{
using Object=UnityEngine.Object;
using Zjcs.Official.ProfessionUI;
using System;
using System.Collections.Generic;
using UnityEngine;

public class PlayerBubbleManager : MonoBehaviour
{
	[Serializable]
	public struct BubbleConfig
	{
		public PlayerBubbleType Type;

		public PlayerBubbleBase Bubble;
	}

	public static PlayerBubbleManager Instace;

	public List<BubbleConfig> BubbleConfigs;

	private GameObjectTypeSetPools<PlayerBubbleType, PlayerBubbleBase> mPools;

	private GameObjectTypeSetPools<PlayerBubbleType, PlayerBubbleBase> Pools => mPools ?? (mPools = new GameObjectTypeSetPools<PlayerBubbleType, PlayerBubbleBase>(((Component)this).transform, (PlayerBubbleType type) => ((Component)GetBubbleItem(type)).gameObject));

	private void OnEnable()
	{
		Instace = this;
	}

	private void OnDisable()
	{
		if ((Object)(object)Instace == (Object)(object)this)
		{
			Instace = null;
		}
	}

	public T GetBubble<T>(PlayerBubbleType type) where T : PlayerBubbleBase
	{
		return Pools.GetPoolByType(type).Borrow(((Component)this).transform) as T;
	}

	public void RecycleBubble(PlayerBubbleBase bubble)
	{
		if ((Object)(object)bubble != (Object)null)
		{
			Pools.GetPoolByType(bubble.Type).Return(bubble);
		}
	}

	private PlayerBubbleBase GetBubbleItem(PlayerBubbleType type)
	{
		foreach (BubbleConfig bubbleConfig in BubbleConfigs)
		{
			if (bubbleConfig.Type == type)
			{
				return bubbleConfig.Bubble;
			}
		}
		return null;
	}
}
}
