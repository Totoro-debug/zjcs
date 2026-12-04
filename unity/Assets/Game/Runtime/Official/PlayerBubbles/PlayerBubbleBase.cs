// Complete current original source; see player-bubble-core receipt.
using Zjcs.Official.ProfessionUI;
namespace Zjcs.Official.PlayerBubbles
{
using System;
using UnityEngine;

public abstract class PlayerBubbleBase : MonoBehaviour, IGameObjectPoolItem
{
	public PlayerBubblePriority Priority { get; protected set; }

	public PlayerBubbleType Type { get; protected set; }

	public PlayerBubbleState State { get; protected set; }

	public bool Trigger { get; protected set; }

	public GameObject AttachTarget { get; protected set; }

	public event Action<PlayerBubbleBase> OnStop;

	public void Init(PlayerBubbleType type, PlayerBubblePriority priority, bool trigger, GameObject attachTarget)
	{
		Type = type;
		Priority = priority;
		Trigger = trigger;
		AttachTarget = attachTarget;
	}

	public virtual void Play()
	{
		State = PlayerBubbleState.Show;
	}

	public virtual void Stop(bool instant = false)
	{
		State = PlayerBubbleState.Hide;
	}

	public abstract void Pause();

	public virtual void OnGameObjectPoolReset()
	{
	}

	public virtual void OnGameObjectPoolClear()
	{
	}

	protected virtual void FireOnStop()
	{
		OnStop?.Invoke(this);
	}
}
}
