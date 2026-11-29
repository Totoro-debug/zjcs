namespace Zjcs.Official.WorldUI
{
using UnityEngine;

public static class WorldRectTransformUtils
{
	private static readonly Vector3[] sWorldCorners = new Vector3[4];

	private static readonly Vector2[] sScreenA = new Vector2[4];

	private static readonly Vector2[] sScreenB = new Vector2[4];

	private static readonly Vector2[] sAxes = new Vector2[4];

	private static void GetScreenCorners(RectTransform rt, Vector2[] output)
	{



		rt.GetWorldCorners(sWorldCorners);
		Camera val = null;
		Canvas componentInParent = ((Component)rt).GetComponentInParent<Canvas>();
		if ((Object)(object)componentInParent != (Object)null)
		{
			val = componentInParent.worldCamera;
		}
		for (int i = 0; i < 4; i++)
		{
			output[i] = RectTransformUtility.WorldToScreenPoint(val, sWorldCorners[i]);
		}
	}

	public static bool IntersectsAABB(RectTransform a, RectTransform b, float threshold = 0f)
	{




















		if (!(bool)a || !(bool)b)
		{
			return false;
		}
		GetScreenCorners(a, sScreenA);
		GetScreenCorners(b, sScreenB);
		float x = sScreenA[0].x;
		float num = x;
		float y = sScreenA[0].y;
		float num2 = y;
		float x2 = sScreenB[0].x;
		float num3 = x2;
		float y2 = sScreenB[0].y;
		float num4 = y2;
		for (int i = 1; i < 4; i++)
		{
			Vector2 val = sScreenA[i];
			if (val.x < x)
			{
				x = val.x;
			}
			if (val.x > num)
			{
				num = val.x;
			}
			if (val.y < y)
			{
				y = val.y;
			}
			if (val.y > num2)
			{
				num2 = val.y;
			}
			Vector2 val2 = sScreenB[i];
			if (val2.x < x2)
			{
				x2 = val2.x;
			}
			if (val2.x > num3)
			{
				num3 = val2.x;
			}
			if (val2.y < y2)
			{
				y2 = val2.y;
			}
			if (val2.y > num4)
			{
				num4 = val2.y;
			}
		}
		x -= threshold;
		num += threshold;
		y -= threshold;
		num2 += threshold;
		if (!(num < x2) && !(x > num3) && !(num2 < y2))
		{
			return !(y > num4);
		}
		return false;
	}

	public static bool IntersectsSAT(RectTransform a, RectTransform b, float threshold = 0f)
	{




		if (!(bool)a || !(bool)b)
		{
			return false;
		}
		GetScreenCorners(a, sScreenA);
		GetScreenCorners(b, sScreenB);
		GenerateAxes(sScreenA, 0);
		GenerateAxes(sScreenB, 2);
		for (int i = 0; i < 4; i++)
		{
			Vector2 axis = sAxes[i];
			Project(sScreenA, axis, out var min, out var max);
			Project(sScreenB, axis, out var min2, out var max2);
			if (Mathf.Min(max, max2) - Mathf.Max(min, min2) < 0f - threshold)
			{
				return false;
			}
		}
		return true;
	}

	private static void GenerateAxes(Vector2[] corners, int startIndex)
	{














		for (int i = 0; i < 2; i++)
		{
			Vector2 val = corners[i];
			Vector2 val2 = corners[i + 1] - val;
			Vector2 val3 = new Vector2(0f - val2.y, val2.x);
			Vector2 normalized = val3.normalized;
			sAxes[startIndex + i] = normalized;
		}
	}

	private static void Project(Vector2[] corners, Vector2 axis, out float min, out float max)
	{




		float num = Vector2.Dot(corners[0], axis);
		min = (max = num);
		for (int i = 1; i < 4; i++)
		{
			num = Vector2.Dot(corners[i], axis);
			if (num < min)
			{
				min = num;
			}
			if (num > max)
			{
				max = num;
			}
		}
	}
}

}
