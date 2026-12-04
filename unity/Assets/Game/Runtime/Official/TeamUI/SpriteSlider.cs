// Complete current original class; see player-icon-status receipt.
using System;
using System.Collections;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Object=UnityEngine.Object;
namespace Zjcs.Official.TeamUI
{
public class SpriteSlider : MonoBehaviour, ITeamHpSpriteSlider
{
	public float MinValue;

	public float MaxValue = 1f;

	public SpriteRenderer myRenderer;

	public float myMaxSizeX;

	private float myValue;

	public float Value
	{
		get
		{
			return myValue;
		}
		set
		{
			myValue = value;
			Refresh();
		}
	}

	public void Refresh()
	{
		float num = (myValue - MinValue) / (MaxValue - MinValue) * myMaxSizeX;
		myRenderer.size = new Vector2(num, myRenderer.size.y);
	}
    float ITeamHpSpriteSlider.MinValue {set=>MinValue=value;}
    float ITeamHpSpriteSlider.MaxValue {set=>MaxValue=value;}
    float ITeamHpSpriteSlider.Value {set=>Value=value;}
}
}
