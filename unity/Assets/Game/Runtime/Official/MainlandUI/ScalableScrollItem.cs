// Fixed source current source; source math, serialized fields and update order retained.
using UnityEngine;
using Object = UnityEngine.Object;
namespace Zjcs.Official.MainlandUI
{
public class ScalableScrollItem : MonoBehaviour
{
	public bool AdaptiveSize = true;

	[Min(1f)]
	public float FocusScale;

	public RectTransform[] IgnoreAdaptiveScaleNode;

	public RectTransform[] IgnoreAdaptivePosNode;

	public RectTransform RectTransform
	{
		get
		{


			return (RectTransform)((Component)this).transform;
		}
	}

	public Vector3 OriginScale { get; private set; }

	public Vector3[] IgnoreTransOriginScale { get; private set; }

	public Vector3[] IgnoreTransOriginPos { get; private set; }

	private void Awake()
	{





		OriginScale = ((Component)this).transform.localScale;
		if (IgnoreAdaptiveScaleNode != null)
		{
			int num = IgnoreAdaptiveScaleNode.Length;
			IgnoreTransOriginScale = new Vector3[num];
			for (int i = 0; i < num; i++)
			{
				IgnoreTransOriginScale[i] = ((Transform)IgnoreAdaptiveScaleNode[i]).localScale;
			}
		}
		if (IgnoreAdaptivePosNode != null)
		{
			int num2 = IgnoreAdaptivePosNode.Length;
			IgnoreTransOriginPos = new Vector3[num2];
			for (int j = 0; j < num2; j++)
			{
				IgnoreTransOriginPos[j] = ((Transform)IgnoreAdaptivePosNode[j]).localPosition;
			}
		}
	}
}
}
