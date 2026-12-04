using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Offline.Progression;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Editor.Combat
{
    public static partial class OfficialBattlePlayerModelClipValidation
    {
        [Serializable] private sealed class CurrentMeshPaths { public string[] paths; }
        private static void CheckCurrentEffectImports()
        {
            var catalog = Resources.Load<OfflineProfessionImageCatalog>("Combat/PlayerEffects/catalog");
            Require(catalog && catalog.Entries.Length == 32, "current installed effect catalog");
            var boundMeshes = new HashSet<Mesh>();
            foreach (var entry in catalog.Entries)
            {
                var prefab = entry.Asset as GameObject;
                Require(prefab && prefab.GetComponentsInChildren<MonoBehaviour>(true).All(component => component),
                    "current effect imports with every original component: " + entry.Path);
                foreach (var component in prefab.GetComponentsInChildren<Component>(true))
                {
                    var properties = new SerializedObject(component).GetIterator();
                    while (properties.Next(true))
                        if (properties.propertyType == SerializedPropertyType.ObjectReference
                            && properties.objectReferenceValue is Mesh mesh) boundMeshes.Add(mesh);
                }
            }
            var meshes = JsonUtility.FromJson<CurrentMeshPaths>(File.ReadAllText(Path.Combine(
                Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), "current-effect-mesh-paths.json")));
            foreach (string path in meshes.paths)
            {
                var mesh = AssetDatabase.LoadAssetAtPath<Mesh>(path);
                Require(mesh && mesh.vertexCount > 0 && mesh.subMeshCount > 0 && mesh.GetIndexCount(0) > 0,
                    "current referenced mesh imports with real geometry: " + path);
                Require(boundMeshes.Contains(mesh), "current mesh fileID/GUID resolves on an installed effect component: " + path);
            }
        }

        private static IEnumerator CheckCurrentPlayerEffects(GameObject prefab,
            ProfessionNativeSceneAppearanceResources catalog, ProfessionNativeSceneWeaponCatalog weapons,
            IAppearanceAssetManager manager, IProfessionAppearanceUILiteBindings materials,
            AppearanceConfig config, ProfessionAppearanceResolver resolver)
        {
            var tables = ProfessionAppearanceTables.Load(Resources.Load<TextAsset>("Combat/SceneAppearance/appearance-tables").text);
            var rules = Resources.Load<AppearanceAnimNameCombineRule>("Combat/SceneAppearance/AppearanceAnimNameCombineRule");
            var defaults = new ProfessionAppearanceSkinDefaults(tables,
                Resources.Load<TextAsset>("Combat/SceneAppearance/skin-defaults").text,
                message => { throw new InvalidOperationException(message); });
            foreach (Sex sex in new[] { Sex.Male, Sex.Female })
            {
                const int profession = 1;
                var source = resolver.BuildDefaultAppearanceData(config, sex, (Profession)profession);
                var profile = new OfflinePlayerProgress { InitialWeaponType = 200 };
                profile.Wardrobe.Sex = (int)sex; profile.Wardrobe.Profession = profession;
                foreach (var pair in source.SkinMap)
                    profile.Wardrobe.BaseSkins.Add(new OfflineAppearanceSkin { Type = (int)pair.Key, Id = pair.Value.SkinId });
                string saved = JsonUtility.ToJson(profile);
                var appearance = new OfflineProfessionAppearanceBindings(17, () => profile,
                    _ => profile.InitialWeaponType, tables, config, rules, defaults);
                var host = new GameObject("Current original player effect fixture");
                host.AddComponent<SortingGroup>().sortingLayerID = 1182434123;
                var parts = new OfflineProfessionAppearancePartBindings(config, tables.SpineSkinInfoParser,
                    Resources.Load<OfflineProfessionImageCatalog>("Combat/PlayerEffects/catalog"));
                var poolBindings = new OfflineProfessionScenePartPoolBindings(weapons, materials, parts, () => true);
                using var pool = new CharacterPartEntryProvider(poolBindings);
                var binding = new OfflineProfessionScenePlayerBindings(catalog, manager, parts, pool, appearance);
                using (var actor = new ProfessionNativeBattlePlayerActor(prefab, host.transform, binding, 17))
                {
                    var cameraObject = new GameObject("Current effect offscreen visibility camera");
                    var camera = cameraObject.AddComponent<Camera>();
                    var target = new RenderTexture(384, 512, 24);
                    var visibleBounds = actor.Renderer.GetComponent<MeshRenderer>().bounds;
                    camera.orthographic = true; camera.aspect = .75f;
                    camera.orthographicSize = Mathf.Max(visibleBounds.extents.y, visibleBounds.extents.x / .75f) * 1.5f;
                    camera.transform.position = visibleBounds.center + Vector3.back * 100;
                    camera.targetTexture = target;
                    try
                    {
                    for (int frame = 0; frame < 10; frame++) yield return null;
                    var check = CheckPlayerEffects(actor, sex, profession, tables, config, resolver,
                        label => {
                            var renderers = host.GetComponentsInChildren<Renderer>().Where(value => value.enabled && value.gameObject.activeInHierarchy).ToArray();
                            Require(renderers.Length > 0, "current actor has actual renderers");
                            Bounds bounds = renderers[0].bounds;
                            foreach (var renderer in renderers.Skip(1)) bounds.Encapsulate(renderer.bounds);
                            Capture(bounds, sex + "-current-" + label);
                        });
                    try { while (check.MoveNext()) yield return check.Current; }
                    finally { (check as IDisposable)?.Dispose(); }
                    Require(JsonUtility.ToJson(profile) == saved, "current effect probe preserves its isolated profile");
                    }
                    finally
                    {
                        camera.targetTexture = null;
                        UnityEngine.Object.Destroy(target); UnityEngine.Object.Destroy(cameraObject);
                    }
                }
                pool.ClearPool();
                Require(poolBindings.LiveInstanceCount == 0, "current effect probe releases its owned part instances");
                UnityEngine.Object.Destroy(host);
                yield return null;
            }
            Debug.Log("Current player effects passed: both sexes, complete native effects, separator membership/restoration, actual meshes, ordering, GPU captures and unchanged isolated profiles.");
        }
    }
}
