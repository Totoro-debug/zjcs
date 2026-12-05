using System;
using Object=UnityEngine.Object;
using Zjcs.Official.EntityViews;
using Zjcs.Official.MapCharacterViews;
using Zjcs.Official.ProfessionUI;
namespace Zjcs.Official.MapCharacterWaiting
{
using UnityEngine;

public class MapCharacterActionWaitingIconSprite : MonoBehaviour
{
	[SerializeField]
	private SpriteRenderer mIconSpriteRenderer;

	public SpriteRenderer IconSpriteRenderer => mIconSpriteRenderer;
}

}
