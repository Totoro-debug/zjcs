using System;
using System.Collections;
using System.IO;
using System.Linq;
using System.Reflection;
using Spine.Unity;
using UnityEngine;
using UnityEngine.Tilemaps;
using Zjcs.Official.World.NativeEnvironment;
using Zjcs.Presentation.World;

public static class Map10NativeGroundValidation
{
    [Serializable] sealed class GridData { public int width, height; public float[] origin; }
    static void Require(bool value, string reason) { if (!value) throw new InvalidOperationException(reason); }
    public static IEnumerator Check(OfficialMainlineMapRuntime runtime)
    {
        var roots = runtime.GetComponentsInChildren<MapGroundRoot>(true);
        Require(roots.Length == 1 && roots[0].gameObject.activeInHierarchy,
            "The real island mounts one active original native ground");
        var root = roots[0];
        Require(root.GetComponentsInChildren<Transform>(true).All(t => t.GetComponents<Component>().All(c => c)),
            "Every original ground component resolves its migrated runtime script");
        Require(root.GetComponentsInChildren<Tilemap>(true).Any(tilemap => tilemap.GetUsedTilesCount() > 0),
            "The real ground contains its actual authored native tile cells");
        var data = JsonUtility.FromJson<GridData>(Resources.Load<TextAsset>("Map10/Native/region-label-data").text);
        var session = (OfficialWorldMapSession)typeof(OfficialMainlineMapRuntime)
            .GetField("session", BindingFlags.Instance | BindingFlags.NonPublic).GetValue(runtime);
        var navigation = session.Definition.Navigation;
        Require(data.width == navigation.Width && data.height == navigation.Height
            && data.origin.SequenceEqual(new[] { navigation.Origin.X, navigation.Origin.Y, navigation.Origin.Z }),
            "Current region labels and actual navigation use the same original world coordinate grid");
        var avatar = (GameObject)typeof(OfficialMainlineMapRuntime)
            .GetField("avatar", BindingFlags.Instance | BindingFlags.NonPublic).GetValue(runtime);
        Require(root.GetComponentsInChildren<Tilemap>(true).Any(tilemap => tilemap.HasTile(tilemap.WorldToCell(avatar.transform.position))),
            "The actual player entry position lies on an authored original ground tile");
        var skeletons = root.GetComponentsInChildren<SkeletonAnimation>(true);
        Require(skeletons.Length > 0 && skeletons.All(skeleton => skeleton.skeletonDataAsset
            && skeleton.skeletonDataAsset.GetSkeletonData(false) != null),
            "All original ground actors retain complete native SDK skeleton data");
        yield return new WaitForSeconds(.7f);
        yield return new WaitForEndOfFrame();
        ScreenCapture.CaptureScreenshot(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),
            "map10-native-ground-entry.png"));
        yield return new WaitForEndOfFrame();
        foreach (var renderer in root.GetComponentsInChildren<Renderer>().Where(renderer => renderer.enabled))
            Require(renderer.sharedMaterials.All(material => material && material.shader && material.shader.isSupported
                && material.shader.name != "Hidden/InternalErrorShader"),
                "The live native ground resolves supported original shaders: " + renderer.name + " "
                    + string.Join(";", renderer.sharedMaterials.Select(material => !material ? "null material"
                        : material.name + "/" + (material.shader ? material.shader.name + "/" + material.shader.isSupported : "null shader"))));
        Debug.Log("MAP10_NATIVE_GROUND_RENDER_PASSED");
    }
}
