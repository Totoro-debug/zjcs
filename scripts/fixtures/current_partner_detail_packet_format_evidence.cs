using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Security.Cryptography;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEngine;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.ProfessionUI;

// Called by an isolated adaptation of the existing original-prefab renderer.
public static class CurrentPartnerDetailPacketFormatEvidence
{
    static readonly HashSet<string> packets = new HashSet<string>(StringComparer.Ordinal);
    static readonly HashSet<int> models = new HashSet<int>();
    static readonly HashSet<string> parsed = new HashSet<string>(StringComparer.Ordinal);
    static readonly List<object> observations = new List<object>();
    static JObject input;
    static string Work => Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
    static JObject Input => input ??= JObject.Parse(File.ReadAllText(Path.Combine(Work, "partner-packet-input.json")));
    public static void CheckModel(GameObject model, int npcId)
    {
        foreach (var native in model.GetComponentsInChildren<PartnerNativeUiActor>(true))
        {
            if (native.Graphic.State == null || native.SkeletonDataAsset is not PartnerNativeUiSkeletonAsset asset) continue;
            string path = AssetDatabase.GetAssetPath(asset);
            var row = Input["rows"].SingleOrDefault(value => (string)value["wrapper_asset_path"] == path);
            if (row == null) continue;
            var payload = (TextAsset)typeof(PartnerNativeUiSkeletonAsset).GetField("payload", BindingFlags.Instance | BindingFlags.NonPublic).GetValue(asset);
            Require(payload && Sha(payload.bytes) == (string)row["sha256"], "Actual instantiated actor uses staged current bytes: " + path);
            Require(asset.Data.BoneCount > 0 && asset.Data.SlotCount > 0, "Complete current rig parsed: " + path);
            var pose = native.Pose;
            var skeleton = native.Graphic.State;
            Require(pose != null, "Original actor owns its original animation/physics adapter");
            if (parsed.Add(path))
            {
                foreach (string name in asset.Data.AnimationNames)
                    Require(pose.GetOrLoadAnimation(name) != null, "Parse every existing selected animation and timeline: " + name);
                CheckPhysicsParameters(asset.Data);
            }
            string previous = native.AnimationState.GetCurrent(0)?.Animation.Name;
            int sampled = 0;
            foreach (string name in asset.Data.AnimationNames.Where(name => !name.StartsWith("npc_", StringComparison.Ordinal)
                || name.StartsWith("npc_" + npcId + "/", StringComparison.Ordinal)))
            {
                var clip = pose.GetOrLoadAnimation(name);
                Require(float.IsFinite(clip.Duration) && clip.Duration >= 0, "Finite original clip duration");
                pose.ClearTrack(0);
                skeleton.SetToSetupPose(); skeleton.UpdateCache();
                pose.Play(skeleton, name, false);
                pose.Apply(skeleton, 0);
                CheckPose(asset.Data, skeleton);
                float delta = Math.Max(1f / 60f, clip.Duration / 2);
                pose.Apply(skeleton, delta); CheckPose(asset.Data, skeleton);
                pose.Apply(skeleton, delta); CheckPose(asset.Data, skeleton);
                sampled++;
            }
            Require(sampled > 0, "Exercise the affected NPC's actual animation channels");
            pose.ClearTrack(0); skeleton.SetToSetupPose(); skeleton.UpdateCache();
            if (!string.IsNullOrEmpty(previous)) { pose.Play(skeleton, previous, true); pose.Apply(skeleton, 1f / 60); }
            native.Graphic.ApplyAnimation();
            using (var meshes = new ProfessionNativeMeshBatches(skeleton.SlotCount))
            {
                meshes.Build(skeleton.Pose, skeleton.CreateDrawSlots(), true, false);
                Require(meshes.Batches.Count > 0 && meshes.Batches.Sum(batch => batch.Mesh.vertexCount) > 0,
                    "Changed current rig generates actual original clipped/deformed geometry");
                foreach (var batch in meshes.Batches)
                    foreach (var vertex in batch.Mesh.vertices)
                        Require(float.IsFinite(vertex.x) && float.IsFinite(vertex.y) && float.IsFinite(vertex.z), "Finite actual mesh vertices");
            }
            packets.Add(path); models.Add(npcId);
            observations.Add(new { npc_id = npcId, wrapper = path, sha256 = Sha(payload.bytes),
                bones = asset.Data.BoneCount, slots = asset.Data.SlotCount,
                animations_parsed = asset.Data.AnimationNames.Count(), animations_sampled = sampled });
            Debug.Log("CURRENT_PARTNER_PACKET_MODEL_OK " + npcId + " " + path);
        }
    }
    static void CheckPhysicsParameters(ProfessionNativeSkeletonData data)
    {
        var source = JObject.FromObject(data.SourceFields);
        int checkedChannels = 0;
        foreach (var animation in (JObject)source["animations"])
        {
            var physics = animation.Value["physics"] as JObject;
            if (physics == null || !physics.Properties().Any(target => ((JObject)target.Value).Properties().Any(channel => channel.Name != "mix"))) continue;
            var definitions = new JArray();
            foreach (var target in physics.Properties())
            {
                var original = ((JArray)source["physics"]).Single(row => (string)row["name"] == target.Name);
                var setup = (JObject)original.DeepClone();
                setup["bone"] = "root"; setup["skin"] = false; setup["order"] = definitions.Count;
                definitions.Add(setup);
            }
            var document = new JObject {
                ["bones"] = new JArray(new JObject { ["name"] = "root" }), ["physics"] = definitions,
                ["animations"] = new JObject { [animation.Key] = new JObject { ["physics"] = physics.DeepClone() } }
            };
            var reader = new Spine.SkeletonJson(new Spine.AtlasAttachmentLoader(new Spine.Atlas[0]));
            var originalData = reader.ReadSkeletonData(new StringReader(document.ToString()));
            var originalClip = originalData.FindAnimation(animation.Key);
            var bound = new ProfessionNativePhysicsAnimation(data, animation.Key);
            foreach (float time in new[] { 0f, .25f, 1f })
            foreach (float weight in new[] { 0f, .25f, 1f })
            {
                var original = new Spine.Skeleton(originalData);
                var states = physics.Properties().Select(target => bound.Sample(target.Name, 0)).ToArray();
                foreach (var state in states)
                {
                    state.Inertia = .27f; state.Damping = .13f; state.MassInverse = .5f; state.Mix = .4f;
                    var reference = original.FindPhysicsConstraint(state.Name);
                    reference.Inertia = state.Inertia; reference.Damping = state.Damping;
                    reference.MassInverse = state.MassInverse; reference.Mix = state.Mix;
                }
                bound.ApplyReplace(states, time, weight);
                originalClip.Apply(original, 0, time, false, null, weight, Spine.MixBlend.Replace, Spine.MixDirection.In);
                foreach (var state in states)
                {
                    var reference = original.FindPhysicsConstraint(state.Name);
                    Require(Math.Abs(state.Inertia - reference.Inertia) < .00002f
                        && Math.Abs(state.Damping - reference.Damping) < .00002f
                        && Math.Abs(state.MassInverse - reference.MassInverse) < .00002f
                        && Math.Abs(state.Mix - reference.Mix) < .00002f,
                        "Current physics parameter replacement matches original Spine timelines: " + animation.Key + "/" + state.Name);
                    checkedChannels++;
                }
            }
        }
        Require(checkedChannels > 0, "Exercise current parameter timelines against the original Spine runtime");
        Debug.Log("CURRENT_PARTNER_PHYSICS_PARAMETER_REFERENCE_OK " + checkedChannels);
    }
    static void CheckPose(ProfessionNativeSkeletonData data, ProfessionNativeAppearanceSkeleton skeleton)
    {
        for (int bone = 0; bone < data.BoneCount; bone++)
        {
            if (!skeleton.Pose.IsActive(bone)) continue;
            var matrix = skeleton.Pose.World(bone);
            Require(float.IsFinite(matrix.m00) && float.IsFinite(matrix.m01) && float.IsFinite(matrix.m03)
                && float.IsFinite(matrix.m10) && float.IsFinite(matrix.m11) && float.IsFinite(matrix.m13),
                "Current ordered constraints and inheritance timelines produce finite world matrices");
        }
    }
    public static Exception Finish(Exception error)
    {
        try
        {
            if (error == null)
            {
                Require(packets.SetEquals(Input["rows"].Select(row => (string)row["wrapper_asset_path"])), "Every staged changed-format packet was instantiated and exercised");
                Require(models.SetEquals(Input["model_ids"].Select(value => (int)value)), "Every affected existing model selection was exercised");
                foreach (int id in models)
                {
                    string file = Path.Combine(Work, "partner-all-model-" + id + ".png");
                    Require(File.Exists(file) && new FileInfo(file).Length > 100, "Actual current original model capture exists: " + id);
                }
            }
        }
        catch (Exception failure) { error = failure; }
        var result = new JObject {
            ["completed"] = error == null, ["error"] = error?.ToString(),
            ["plan_sha256"] = Input["plan_sha256"], ["packets"] = new JArray(packets.OrderBy(value => value)),
            ["models"] = new JArray(models.OrderBy(value => value)), ["observations"] = JArray.FromObject(observations),
            ["scope"] = "Original existing model prefabs, real High texture loader/manager, every selected animation parser, actual NPC animation sampling, ordered constraints, original geometry, actual camera renders, close and texture release. Newly unused split assets/textures are not converted."
        };
        File.WriteAllText(Path.Combine(Work, "partner-packet-unity-result.json"), result.ToString());
        return error;
    }
    static string Sha(byte[] bytes)
    { using var hash = SHA256.Create(); return BitConverter.ToString(hash.ComputeHash(bytes)).Replace("-", "").ToLowerInvariant(); }
    static void Require(bool condition, string message)
    { if (!condition) throw new InvalidDataException(message); }
}
