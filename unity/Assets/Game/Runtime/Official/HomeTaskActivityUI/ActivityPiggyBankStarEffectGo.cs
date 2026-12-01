namespace Zjcs.Official.HomeTaskActivityUI
{
using Object = UnityEngine.Object;
using Zjcs.Official.HomeTaskUI;
using Zjcs.Official.ProfessionUI;
using System.Collections.Generic;
using Coffee.UIExtensions;
using UnityEngine;

public class ActivityPiggyBankStarEffectGo : UIBase, IGameObjectPoolItem
{
	[SerializeField]
	private UIParticle mFlyParticle;

	[SerializeField]
	private UIParticle mFlashParticle;

	[SerializeField]
	private TrailRenderer mTrail;

	public UIParticle FlyParticle => mFlyParticle;

	public UIParticle FlashParticle => mFlashParticle;

	public void SetEffectGoPosition(Vector3 pos)
	{
		((Component)this).transform.localPosition = pos;
		mTrail.Clear();
		ResetParticle(mFlashParticle);
		ResetParticle(mFlyParticle);
	}

	private static void ResetParticle(UIParticle particle)
	{
		particle.Clear();
		particle.Stop();
		List<ParticleSystem> particles = particle.particles;
		for (int i = 0; i < particles.Count; i++)
		{
			ParticleSystem val = particles[i];
			if (val)
			{
				val.Stop(true, (ParticleSystemStopBehavior)0);
			}
		}
	}

	public void OnGameObjectPoolClear()
	{
	}

	public void OnGameObjectPoolReset()
	{
		ResetParticle(mFlashParticle);
		ResetParticle(mFlyParticle);
		mTrail.Clear();
	}
}

}
