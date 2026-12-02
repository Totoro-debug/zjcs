using System;
using System.Collections;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;

namespace Zjcs.Editor
{
    public static partial class OfficialBattleStatusPlayableAcceptance
    {
        public static void RunCurrentTrapMesh()
        {
            Environment.SetEnvironmentVariable("ZJCS_BATTLE_INPUT_AUTOMATION", "1");
            Run();
        }

        [Serializable] private sealed class CurrentMeshExpected
        {
            public Vector3[] positions, normals;
            public Vector2[] uv;
            public int[] triangles;
        }

        private sealed partial class Scope
        {
            public IEnumerator CurrentTrapMeshSteps()
            {
                AudioListener.pause = true;
                AudioListener.volume = 0;
                Zjcs.Official.ProfessionUI.OfficialWwiseEvent.Host = new BurnSound();
                Time.captureFramerate = 30;
                const string resource = "Combat/GridEntities/Effect/models/SM_Common_Zhh_002";
                var mesh = Resources.Load<Mesh>(resource);
                Require(mesh != null, "Current trap Mesh did not import.");
                var expected = JsonUtility.FromJson<CurrentMeshExpected>(Resources.Load<TextAsset>("CurrentTrapMeshExpected").text);
                Require(mesh.vertexCount == expected.positions.Length && !mesh.isReadable,
                    "Current vertex count or original read-access setting differs.");
                Require(mesh.GetVertexAttributeDimension(VertexAttribute.Normal) == 3
                    && mesh.GetVertexAttributeOffset(VertexAttribute.Normal) == 12
                    && mesh.GetVertexAttributeOffset(VertexAttribute.TexCoord0) == 24
                    && mesh.GetVertexBufferStride(0) == 32, "Current native vertex layout did not survive Unity import.");
                using (var snapshots = MeshUtility.AcquireReadOnlyMeshData(mesh))
                {
                    var data = snapshots[0];
                    var vertices = data.GetVertexData<float>(0);
                    Require(vertices.Length == mesh.vertexCount * 8, "Current vertex buffer length differs.");
                    for (int i = 0; i < mesh.vertexCount; i++)
                    {
                        var p = expected.positions[i]; var n = expected.normals[i]; var uv = expected.uv[i];
                        float[] values = { p.x, p.y, p.z, n.x, n.y, n.z, uv.x, uv.y };
                        for (int j = 0; j < values.Length; j++)
                            Require(vertices[i * 8 + j] == values[j], "Current vertex/normal/UV data differs at " + i + "/" + j);
                    }
                    var indices = data.GetIndexData<ushort>();
                    Require(indices.Length == expected.triangles.Length, "Current index count differs.");
                    for (int i = 0; i < indices.Length; i++)
                        Require(indices[i] == expected.triangles[i], "Current index differs at " + i);
                }
                const string effect = "Combat/GridEntities/Prefabs/EcEntity/Fight/FightSkill/62300/playable62303_trap";
                var prefab = Resources.Load<GameObject>(effect);
                Require(prefab != null && prefab.GetComponentsInChildren<Component>(true).All(c => c != null),
                    "Actual trap prefab or one of its components is missing.");
                var live = manager.Play(prefab, sourceA, sourceB);
                Require(live != null, "Original manager did not start the trap playable.");
                // The original playable detaches its apply component into the
                // source attachment hierarchy; it is no longer under live.
                yield return null; Flush();
                var renderer = UnityEngine.Object.FindObjectsOfType<ParticleSystemRenderer>(true)
                    .SingleOrDefault(value => value.name == "rongyan eb 9" && value.mesh == mesh);
                Require(renderer != null, "Original Mesh consumer was not instantiated.");
                var target = renderer.transform;
                var particles = target.GetComponent<ParticleSystem>();
                var meshes = new Mesh[4];
                Require(renderer != null && particles != null && renderer.GetMeshes(meshes) == 1 && meshes[0] == mesh,
                    "Actual particle renderer is not using the replaced Mesh.");
                // Isolate this renderer in the test camera, retaining the complete
                // playable and its original particle simulation/lifecycle.
                target.gameObject.layer = 31;
                camera.cullingMask = 1 << 31;
                camera.aspect = 675f / 400f;
                camera.backgroundColor = Color.black;
                int maxParticles = 0, visiblePixels = 0;
                for (int frame = 0; frame < 120; frame++)
                {
                    yield return null; Flush();
                    maxParticles = Math.Max(maxParticles, particles.particleCount);
                    if (frame % 6 != 0 || particles.particleCount == 0) continue;
                    Bounds bounds = renderer.bounds;
                    camera.transform.position = new Vector3(bounds.center.x, bounds.center.y, bounds.min.z - 10);
                    camera.orthographicSize = Mathf.Max(.1f, bounds.extents.y, bounds.extents.x / camera.aspect) * 1.15f;
                    var render = new RenderTexture(675, 400, 24);
                    var image = new Texture2D(675, 400, TextureFormat.RGBA32, false);
                    var oldTarget = camera.targetTexture; var oldActive = RenderTexture.active;
                    try
                    {
                        camera.targetTexture = render; camera.Render(); RenderTexture.active = render;
                        image.ReadPixels(new Rect(0, 0, 675, 400), 0, 0); image.Apply();
                        int count = image.GetPixels32().Count(pixel => pixel.r > 40 || pixel.g > 40 || pixel.b > 40);
                        if (count > visiblePixels)
                        {
                            visiblePixels = count;
                            File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),
                                "current-grid-trap-mesh.png"), image.EncodeToPNG());
                        }
                    }
                    finally
                    {
                        camera.targetTexture = oldTarget; RenderTexture.active = oldActive;
                        UnityEngine.Object.Destroy(image); UnityEngine.Object.Destroy(render);
                    }
                }
                Require(maxParticles > 0 && visiblePixels > 20, "Replaced Mesh did not produce visible native particles.");
                live.Stop();
                for (int frame = 0; frame < 5; frame++) { yield return null; Flush(); }
                manager.RemoveAllPlayable(true); center.RemoveAll();
                yield return null;
                Require(live == null || !live.gameObject.activeInHierarchy, "Stopped trap remained active in its original pool.");
                Time.captureFramerate = 0;
                var proof = "{\"passed\":true,\"vertices\":" + mesh.vertexCount + ",\"indices\":" + expected.triangles.Length
                    + ",\"maxParticles\":" + maxParticles + ",\"visiblePixels\":" + visiblePixels + "}";
                File.WriteAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),
                    "current-grid-trap-mesh-result.json"), proof);
                Debug.Log("Current trap Mesh import, native vertex buffers, original playable/particle render and pool cleanup passed: " + proof);
            }
        }
    }
}
