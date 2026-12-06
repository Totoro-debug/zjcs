using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.World.NativeTerrain.Common;
namespace Zjcs.Official.MapTracking
{
public static class DirectionGuiderUtils
{
public static Vector2 GetGuiderPosition(Vector2 focusObjViewPort, Vector2 itemViewPort, float angleOfLine)
	{
		if (focusObjViewPort == itemViewPort)
		{
			return default;
		}
		float num = (itemViewPort.y - focusObjViewPort.y) / (itemViewPort.x - focusObjViewPort.x);
		if (angleOfLine <= 45f && angleOfLine > -45f)
		{
			return new Vector2(0f, (0f - focusObjViewPort.x) * num + focusObjViewPort.y);
		}
		if (angleOfLine <= 135f && angleOfLine > 45f)
		{
			return new Vector2((0f - focusObjViewPort.y) * (1f / num) + focusObjViewPort.x, 0f);
		}
		if (angleOfLine <= -45f && angleOfLine > -135f)
		{
			return new Vector2((1f - focusObjViewPort.y) * (1f / num) + focusObjViewPort.x, 1f);
		}
		return new Vector2(1f, (1f - focusObjViewPort.x) * num + focusObjViewPort.y);
	}
public static Pos2d GetCenterPos(List<Pos2d> posList)
	{
		Pos2d pos2d = new Pos2d(int.MinValue, int.MinValue);
		Pos2d pos2d2 = new Pos2d(int.MaxValue, int.MaxValue);
		foreach (Pos2d pos in posList)
		{
			pos2d.X = Mathf.Max(pos2d.X, pos.X);
			pos2d.Y = Mathf.Max(pos2d.Y, pos.Y);
			pos2d2.X = Mathf.Min(pos2d2.X, pos.X);
			pos2d2.Y = Mathf.Min(pos2d2.Y, pos.Y);
		}
		return new Pos2d((pos2d.X + pos2d2.X) / 2, (pos2d.Y + pos2d2.Y) / 2);
	}
public static Pos2d GetCenterTopPos(List<Pos2d> posList)
	{
		Pos2d pos2d = new Pos2d(int.MinValue, int.MinValue);
		Pos2d pos2d2 = new Pos2d(int.MaxValue, int.MaxValue);
		foreach (Pos2d pos in posList)
		{
			pos2d.X = Mathf.Max(pos2d.X, pos.X);
			pos2d.Y = Mathf.Max(pos2d.Y, pos.Y);
			pos2d2.X = Mathf.Min(pos2d2.X, pos.X);
			pos2d2.Y = Mathf.Min(pos2d2.Y, pos.Y);
		}
		return new Pos2d((pos2d.X + pos2d2.X) / 2, pos2d.Y + 1);
	}
public static Vector3 GetCenterTopWorldPos(System.Func<Pos2d, Vector3> gridToPos, List<Pos2d> posList)
	{
		Pos2d centerTopPos = GetCenterTopPos(posList);
		Vector3 result = gridToPos(centerTopPos);
		result.y -= 0.25f;
		if (isEvenPosList(posList))
		{
			result.x += 0.5f;
		}
		return result;
		static bool isEvenPosList(List<Pos2d> list)
		{
			int num = int.MaxValue;
			int num2 = int.MinValue;
			foreach (Pos2d item in list)
			{
				num = Mathf.Min(num, item.X);
				num2 = Mathf.Max(num2, item.X);
			}
			return (num2 - num + 1) % 2 == 0;
		}
	}
}
}
