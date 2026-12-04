using System;
using System.IO;
using System.Reflection;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEngine;
using Zjcs.Presentation.World;

public static class StoryWorldCameraMotionValidation
{
    static readonly Type MotionType = typeof(OfficialMainlineMapRuntime).Assembly.GetType("Zjcs.Presentation.World.StoryWorldCameraMotion", true);
    static void Require(bool condition, string message) { if (!condition) throw new InvalidOperationException(message); }
    static void Near(float actual, float expected, string message) => Require(Mathf.Abs(actual - expected) < .0001f, message + ": " + actual + " != " + expected);
    static void Near(Vector3 actual, Vector3 expected, string message) => Require(Vector3.Distance(actual, expected) < .0001f, message);
    static object Create(JObject node, Func<Vector2, Vector3> target = null, bool unlockArea = false) => Activator.CreateInstance(MotionType,
        node.ToString(), new Vector3(2, 3, -20), 10f, 7.5f, target ?? (_ => new Vector3(5, 7, 999)), unlockArea);
    static void Apply(object motion, float ratio, Action<Vector3> position, Action<float> size) =>
        MotionType.GetMethod("Apply").Invoke(motion, new object[] { ratio, position, size });
    static JObject Curve(float end) => JObject.Parse("{\"m_PreInfinity\":2,\"m_PostInfinity\":2,\"m_Curve\":[{\"time\":0,\"value\":0,\"inSlope\":0,\"outSlope\":0,\"weightedMode\":0,\"inWeight\":0,\"outWeight\":0},{\"time\":1,\"value\":" + end.ToString(System.Globalization.CultureInfo.InvariantCulture) + ",\"inSlope\":0,\"outSlope\":0,\"weightedMode\":0,\"inWeight\":0,\"outWeight\":0}]}");

    public static void Run()
    {
        try
        {
            var payload = Resources.Load<TextAsset>("StoryCameraValidation/island-stories");
            var graphs = JObject.Parse(payload.text)["graphs"];
            int count = 0;
            foreach (JProperty graph in graphs)
            foreach (JProperty node in graph.Value["nodes"])
            {
                if ((string)node.Value["_type"] != "WorldCameraNode") continue;
                var motion = Create((JObject)node.Value);
                foreach (float ratio in new[] { 0, .25f, .5f, .75f, 1 })
                    Apply(motion, ratio, position => Require(!float.IsNaN(position.x) && !float.IsNaN(position.y) && position.z == -20,
                        "All original island camera paths preserve start depth"), size => Require(!float.IsNaN(size) && !float.IsInfinity(size), "Original view-size output is finite"));
                count++;
            }
            Require(count == 12, "Cover every current island WorldCameraNode");
            var first = (JObject)graphs["FirstBattle"]["nodes"]["60"].DeepClone();
            Vector3 point = default; float viewSize = 0;
            var actual = Create(first);
            Apply(actual, .5f, p => point = p, size => viewSize = size);
            Near(point, new Vector3(3.5f, 5, -20), "Official first-battle midpoint follows the path curve");
            Near(viewSize, 8.75f, "A nonpositive absolute target resolves to the default view size");
            Apply(actual, 1, p => point = p, size => viewSize = size);
            Near(point, new Vector3(5, 7, -20), "Finish at the target XY with unchanged start Z"); Near(viewSize, 7.5f, "Absolute view target");

            first["MoveXCurve"] = Curve(.5f);
            Apply(Create(first), .5f, p => point = p, size => viewSize = size);
            Near(point, new Vector3(4.5f, 4.25f, -20), "X curve bends perpendicular to the path; it is not a world-X interpolation");

            first["ViewSizeOffsetCurve"] = Curve(2);
            first["ViewSizeOffset"] = 3;
            Apply(Create(first), 1, _ => { }, size => viewSize = size);
            Near(viewSize, 3, "Absolute view size normalizes by the curve's endpoint");
            first["ViewSizeOffsetType"] = 0;
            Apply(Create(first), 1, _ => { }, size => viewSize = size);
            Near(viewSize, 16, "Relative view size multiplies the curve without endpoint normalization");
            first["ViewSizeOffset"] = -1;
            Apply(Create(first), 1, _ => { }, size => viewSize = size);
            Near(viewSize, 25, "Original nonpositive relative target also selects the default size");

            bool resolved = false, moved = false;
            first["IsMoveCamera"] = 0;
            actual = Create(first, _ => { resolved = true; return new Vector3(5, 7, 0); });
            Apply(actual, .5f, _ => moved = true, _ => { });
            Require(resolved && !moved, "Original initialization resolves a target even when camera movement is disabled");
            first["MoveXCurve"]["m_Curve"] = new JArray();
            resolved = false;
            actual = Create(first, _ => { resolved = true; return Vector3.zero; });
            Apply(actual, 1, _ => moved = true, _ => { });
            Require(!resolved && !moved, "An empty movement curve disables movement before resolving its input");
            first["ViewSizeOffsetCurve"]["m_Curve"] = new JArray();
            bool scaled = false; Apply(Create(first), 1, _ => { }, _ => scaled = true);
            Require(!scaled, "An empty size curve leaves the controller size unchanged");

            var unlock = (JObject)graphs["SavingChick"]["nodes"]["53"].DeepClone();
            Apply(Create(unlock, unlockArea: true), 1, p => point = p, size => viewSize = size);
            Near(point, new Vector3(5, 7, -20), "The original rescue unlock camera completes its path");
            Near(viewSize, 7, "Rescue unlock uses its authored absolute lens");
            unlock["ViewSizeOffset"] = -1;
            Apply(Create(unlock, unlockArea: true), 1, _ => { }, size => viewSize = size);
            Near(viewSize, -1, "Unlock nodes preserve nonpositive offsets rather than using the ordinary camera default");
            unlock["ViewSizeOffsetType"] = 0;
            Apply(Create(unlock, unlockArea: true), 1, _ => { }, size => viewSize = size);
            Near(viewSize, 9, "Unlock relative offsets retain their original sign");
            unlock["IsMoveCamera"] = false;
            moved = scaled = false;
            Apply(Create(unlock, unlockArea: true), 1, _ => moved = true, _ => scaled = true);
            Require(!moved && !scaled, "Unlock IsMoveCamera disables both position and lens");
            Debug.Log("STORY_WORLD_CAMERA_MOTION_PASSED"); EditorApplication.Exit(0);
        }
        catch (Exception error) { Debug.LogException(error); EditorApplication.Exit(1); }
    }
}
