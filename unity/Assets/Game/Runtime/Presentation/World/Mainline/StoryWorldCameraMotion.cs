using System;
using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEngine;

namespace Zjcs.Presentation.World
{
    // WorldCameraNode / CameraMoveAndUnlockAreaNode and StoryUtils.MoveEvaluate.
    internal sealed class StoryWorldCameraMotion
    {
        private readonly AnimationCurve xCurve, yCurve, sizeCurve;
        private readonly Vector3 start, target;
        private readonly float startSize, targetSize;
        private readonly bool move, absolute, scale;
        public readonly float Duration;
        public readonly Vector2 TargetGrid;

        public StoryWorldCameraMotion(string sourceJson, Vector3 start, float startSize,
            float defaultSize, Func<Vector2, Vector3> resolveTarget, bool unlockArea = false)
        {
            var data = JObject.Parse(sourceJson);
            xCurve = Curve(data["MoveXCurve"]); yCurve = Curve(data["MoveYCurve"]);
            sizeCurve = Curve(data["ViewSizeOffsetCurve"]);
            Duration = (float)data["Duration"];
            TargetGrid = new Vector2((float)data["MoveToTargetPos"]["x"], (float)data["MoveToTargetPos"]["y"]);
            bool needMove = xCurve.length != 0 && yCurve.length != 0;
            bool isMoveCamera = data["IsMoveCamera"].Type == JTokenType.Boolean
                ? (bool)data["IsMoveCamera"] : (int)data["IsMoveCamera"] != 0;
            move = needMove && isMoveCamera;
            scale = sizeCurve.length != 0 && (!unlockArea || isMoveCamera);
            this.start = start; this.startSize = startSize;
            target = needMove ? resolveTarget(TargetGrid) : start;
            float offset = (float)data["ViewSizeOffset"];
            targetSize = unlockArea || offset > 0 ? offset : defaultSize;
            absolute = (int)data["ViewSizeOffsetType"] == 1;
        }

        public void Apply(float ratio, Action<Vector3> position, Action<float> size)
        {
            if (move)
            {
                float x = xCurve.Evaluate(ratio), y = yCurve.Evaluate(ratio);
                Vector3 displacement = target - start; displacement.z = 0;
                Quaternion rotation = !Mathf.Approximately(displacement.sqrMagnitude, 0)
                    ? Quaternion.FromToRotation(Vector3.up, displacement) : Quaternion.identity;
                position(start + rotation * new Vector3(x, y, 0) * displacement.magnitude);
            }
            if (scale)
            {
                float value = sizeCurve.Evaluate(ratio);
                float offset = absolute ? (targetSize - startSize) * value / sizeCurve.Evaluate(1)
                    : targetSize * value;
                size(startSize + offset);
            }
        }

        private static AnimationCurve Curve(JToken data)
        {
            if (data == null) throw new InvalidDataException("Original world-camera curve is missing.");
            // Native constant extrapolation is 2; public WrapMode value 2 is Loop.
            if ((int)data["m_PreInfinity"] != 2 || (int)data["m_PostInfinity"] != 2)
                throw new InvalidDataException("Restore the original camera curve extrapolation mode.");
            return new AnimationCurve(data["m_Curve"].Select(row => new Keyframe(
                (float)row["time"], (float)row["value"], (float)row["inSlope"], (float)row["outSlope"],
                (float)row["inWeight"], (float)row["outWeight"])
                { weightedMode = (WeightedMode)(int)row["weightedMode"] }).ToArray())
                { preWrapMode = WrapMode.ClampForever, postWrapMode = WrapMode.ClampForever };
        }
    }
}
