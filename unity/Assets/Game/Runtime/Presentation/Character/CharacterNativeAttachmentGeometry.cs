using System;
using System.Collections.Generic;
using System.Security.Cryptography;
using UnityEngine;

namespace Zjcs.Presentation.CharacterCreation
{
    /// <summary>Evaluates official bone-local attachment geometry on the existing native Animator bones.</summary>
    public sealed class CharacterNativeAttachmentGeometry : MonoBehaviour,
        Zjcs.Presentation.Combat.IOfficialBattleCharacterSexSource
    {
        [Serializable] private sealed class Payload { public string manifest; public Body[] sexes; }
        [Serializable] private sealed class Receipt { public string manifest, output_sha256; }
        [Serializable] private sealed class Body { public string sex; public string[] bones; public Attachment[] attachments; public Region[] regions; }
        [Serializable] private sealed class Attachment
        {
            public string skin, slot, attachment, path, kind;
            public int bone;
            public float x, y, rotation, scaleX, scaleY, width, height;
            public float[] vertices, uvs;
            public int[] triangles;
        }
        [Serializable] private sealed class Region
        {
            public string page, name;
            public int[] size, bounds, offsets;
            public int rotate;
        }
        private struct Influence { public int Bone; public Vector3 Position; public float Weight; }
        private sealed class Draw
        {
            public Renderer Source;
            public Mesh Mesh;
            public string Name;
            public string Skin, Slot, Attachment;
            public Vector2[] Uvs;
            public Color[] Colors;
            public MeshRenderer Renderer;
            public Influence[][] Vertices;
            public Vector3[] Positions;
            public int[] Triangles;
            public bool PreviousForceOff;
            public readonly MaterialPropertyBlock Properties = new MaterialPropertyBlock();
        }
        private static Payload payload;
        private readonly List<Draw> draws = new List<Draw>();
        private Transform[] bones;
        private bool initialized;
        private Body sourceBody;
        private readonly List<Material> appendMaterials = new List<Material>();
        public IReadOnlyList<string> OriginalBoneNames => Array.ConvertAll(bones, value => value.name);
        public string SourceSex => sourceBody == null ? null : sourceBody.sex;
        string Zjcs.Presentation.Combat.IOfficialBattleCharacterSexSource.Sex => SourceSex;
        private PoseBinding currentPose;

        private sealed class PoseBinding : IDisposable
        {
            private CharacterNativeAttachmentGeometry owner;
            internal readonly PoseBinding Previous;
            internal readonly Func<int, Matrix4x4> World;
            internal readonly Func<string, string, string, bool> Visible;
            internal readonly Func<string, int> Order;
            internal bool Released;

            internal PoseBinding(CharacterNativeAttachmentGeometry owner, PoseBinding previous,
                Func<int, Matrix4x4> world, Func<string, string, string, bool> visible,
                Func<string, int> order)
            { this.owner = owner; Previous = previous; World = world; Visible = visible; Order = order; }

            public void Dispose()
            {
                if (Released) return;
                Released = true;
                if (owner != null) owner.ReleasePose(this);
                owner = null;
            }
        }

        // A directly evaluated original skeleton supplies affine matrices,
        // attachment switches and draw order without decomposing shear into
        // Unity Transform rotations/scales or changing the atlas geometry.
        // Dispose restores the previous live binding, or the Animator bones.
        // Leases may be released out of order; a failed bind restores its predecessor.
        public IDisposable BindOriginalPose(Func<int, Matrix4x4> boneWorld,
            Func<string, string, string, bool> visible, Func<string, int> order)
        {
            var binding = new PoseBinding(this, currentPose,
                boneWorld ?? throw new ArgumentNullException(nameof(boneWorld)),
                visible ?? throw new ArgumentNullException(nameof(visible)),
                order ?? throw new ArgumentNullException(nameof(order)));
            currentPose = binding;
            try { LateUpdate(); return binding; }
            catch { binding.Dispose(); throw; }
        }

        private void ReleasePose(PoseBinding binding)
        {
            if (currentPose != binding) return;
            while (currentPose != null && currentPose.Released) currentPose = currentPose.Previous;
            LateUpdate();
        }

        public void Initialize(string sex)
        {
            if (initialized) throw new InvalidOperationException("Native geometry is already initialized.");
            Load();
            Body body = Array.Find(payload.sexes, value => value.sex == sex);
            sourceBody = body;
            if (body == null) throw new InvalidOperationException("Native attachment source is missing: " + sex);
            var wantedBones = new HashSet<string>(body.bones, StringComparer.Ordinal);
            var byName = new Dictionary<string, Transform>(StringComparer.Ordinal);
            foreach (Transform child in GetComponentsInChildren<Transform>(true))
                if (wantedBones.Contains(child.name))
                {
                    if (byName.ContainsKey(child.name)) throw new InvalidOperationException("Ambiguous native bone: " + child.name);
                    byName.Add(child.name, child);
                }
            bones = new Transform[body.bones.Length];
            for (int i = 0; i < bones.Length; i++)
                if (!byName.TryGetValue(body.bones[i], out bones[i]))
                    throw new InvalidOperationException("Native character bone is missing: " + body.bones[i]);
            var attachments = new Dictionary<string, Attachment>(StringComparer.Ordinal);
            foreach (var attachment in body.attachments)
                attachments.Add(attachment.skin + "\n" + attachment.slot + "\n" + attachment.attachment, attachment);
            var regions = new Dictionary<string, Region>(StringComparer.Ordinal);
            foreach (Region region in body.regions) regions.Add(region.name, region);
            foreach (Renderer source in GetComponentsInChildren<Renderer>(true))
            {
                if (!source.name.StartsWith("__skin__", StringComparison.Ordinal)) continue;
                Mesh original;
                if (source is SkinnedMeshRenderer skinned) original = skinned.sharedMesh;
                else
                {
                    MeshFilter filter = source.GetComponent<MeshFilter>();
                    original = filter == null ? null : filter.sharedMesh;
                }
                Transform attachmentRoot = source.transform.parent;
                Transform slotRoot = attachmentRoot == null ? null : attachmentRoot.parent;
                if (slotRoot == null) throw new InvalidOperationException("Native attachment has no official slot hierarchy.");
                string key = source.name.Substring(8) + "\n" + slotRoot.name + "\n" + attachmentRoot.name;
                if (!attachments.TryGetValue(key, out Attachment attachment))
                    throw new InvalidOperationException("Official native attachment is missing: " + key);
                if (!regions.TryGetValue(attachment.path, out Region region))
                    throw new InvalidOperationException("Official attachment atlas path is missing: " + attachment.path);
                Texture texture = source.sharedMaterial == null ? null : source.sharedMaterial.mainTexture;
                if (texture == null || texture.name != region.page)
                    throw new InvalidOperationException("Native material differs from the official atlas page: " + key);
                Vector2[] uv = AttachmentUvs(attachment, region);
                if (original != null)
                {
                    Vector2[] previousUvs = original.uv;
                    if (previousUvs.Length != uv.Length)
                        throw new InvalidOperationException("Native attachment vertex count differs from the official source: " + key);
                    for (int i = 0; i < uv.Length; i++)
                    {
                        float distance = attachment.kind == "mesh" ? (uv[i] - previousUvs[i]).sqrMagnitude : float.MaxValue;
                        if (attachment.kind != "mesh")
                            foreach (Vector2 point in previousUvs) distance = Mathf.Min(distance, (uv[i] - point).sqrMagnitude);
                        if (distance > 1e-8f)
                            throw new InvalidOperationException("Native attachment UV differs from the official atlas: " + key);
                    }
                }
                Influence[][] vertices = attachment.kind == "mesh"
                    ? MeshVertices(attachment, uv.Length)
                    : RegionVertices(attachment, uv, region);
                var draw = new Draw { Source = source, Vertices = vertices,
                    Skin = attachment.skin, Slot = attachment.slot, Attachment = attachment.attachment,
                    Name = "[" + attachment.slot + "] " + attachment.attachment,
                    Uvs = uv, Colors = original != null ? original.colors : null,
                    Positions = new Vector3[vertices.Length], PreviousForceOff = source.forceRenderingOff,
                    Triangles = attachment.kind == "mesh" ? attachment.triangles : new[] { 0, 1, 2, 2, 3, 0 } };
                draws.Add(draw);
                source.forceRenderingOff = true;
            }
            initialized = true;
            LateUpdate();
        }

        private static void Load()
        {
            if (payload != null) return;
            TextAsset asset = Resources.Load<TextAsset>("CharacterCreation/native-character-geometry");
            TextAsset source = Resources.Load<TextAsset>("CharacterCreation/native-character-geometry-source-manifest");
            if (asset == null || source == null) throw new InvalidOperationException("Official native character geometry is not installed.");
            Receipt receipt = JsonUtility.FromJson<Receipt>(source.text);
            string hash;
            using (var sha = SHA256.Create()) hash = BitConverter.ToString(sha.ComputeHash(asset.bytes)).Replace("-", "").ToLowerInvariant();
            if (receipt == null || string.IsNullOrEmpty(receipt.manifest) || receipt.output_sha256 != hash)
                throw new InvalidOperationException("Official native character geometry differs from its source receipt.");
            Payload decoded = JsonUtility.FromJson<Payload>(asset.text);
            if (decoded == null || decoded.manifest != receipt.manifest || decoded.sexes == null)
                throw new InvalidOperationException("Official native character geometry payload is invalid.");
            payload = decoded;
        }

        private Influence[][] MeshVertices(Attachment attachment, int count)
        {
            if (attachment.uvs == null || attachment.uvs.Length != count * 2)
                throw new InvalidOperationException("Native vertex layout differs from the official attachment: " + attachment.attachment);
            var result = new Influence[count][];
            float[] source = attachment.vertices;
            bool weighted = source.Length != count * 2;
            int cursor = 0;
            for (int vertex = 0; vertex < count; vertex++)
            {
                int influences = weighted ? checked((int)source[cursor++]) : 1;
                result[vertex] = new Influence[influences];
                for (int i = 0; i < influences; i++)
                {
                    int bone = weighted ? checked((int)source[cursor++]) : attachment.bone;
                    float x = source[cursor++], y = source[cursor++];
                    float weight = weighted ? source[cursor++] : 1f;
                    if (bone < 0 || bone >= bones.Length) throw new InvalidOperationException("Official attachment bone index is invalid.");
                    result[vertex][i] = new Influence { Bone = bone, Position = new Vector3(x, y, 0f) * .01f, Weight = weight };
                }
            }
            if (cursor != source.Length) throw new InvalidOperationException("Official attachment vertex data has trailing values.");
            return result;
        }

        private static Vector2[] AttachmentUvs(Attachment attachment, Region region)
        {
            bool mesh = attachment.kind == "mesh";
            int count = mesh ? attachment.uvs.Length / 2 : 4;
            var result = new Vector2[count];
            for (int i = 0; i < count; i++)
            {
                float u = mesh ? (attachment.uvs[2 * i] * region.offsets[2] - region.offsets[0]) / region.bounds[2]
                    : (i >= 2 ? 1f : 0f);
                float v = mesh ? (attachment.uvs[2 * i + 1] * region.offsets[3]
                    - (region.offsets[3] - region.offsets[1] - region.bounds[3])) / region.bounds[3]
                    : (i == 0 || i == 3 ? 1f : 0f);
                float x, y;
                switch (region.rotate)
                {
                    case 0: x = u * region.bounds[2]; y = v * region.bounds[3]; break;
                    case 90: x = v * region.bounds[3]; y = (1f - u) * region.bounds[2]; break;
                    case 180: x = (1f - u) * region.bounds[2]; y = (1f - v) * region.bounds[3]; break;
                    case 270: x = (1f - v) * region.bounds[3]; y = u * region.bounds[2]; break;
                    default: throw new InvalidOperationException("Unsupported official atlas rotation.");
                }
                result[i] = new Vector2((region.bounds[0] + x) / region.size[0], 1f - (region.bounds[1] + y) / region.size[1]);
            }
            return result;
        }

        private static Influence[][] RegionVertices(Attachment attachment, Vector2[] uv, Region match)
        {
            if (uv.Length != 4) throw new InvalidOperationException("A native region must have exactly four UV corners.");
            var result = new Influence[4][];
            float angle = attachment.rotation * Mathf.Deg2Rad, cos = Mathf.Cos(angle), sin = Mathf.Sin(angle);
            for (int i = 0; i < 4; i++)
            {
                float atlasX = uv[i].x * match.size[0] - match.bounds[0];
                float atlasY = (1f - uv[i].y) * match.size[1] - match.bounds[1];
                float u, v;
                switch (match.rotate)
                {
                    case 0: u = atlasX / match.bounds[2]; v = atlasY / match.bounds[3]; break;
                    case 90: u = 1f - atlasY / match.bounds[2]; v = atlasX / match.bounds[3]; break;
                    case 180: u = 1f - atlasX / match.bounds[2]; v = 1f - atlasY / match.bounds[3]; break;
                    case 270: u = atlasY / match.bounds[2]; v = 1f - atlasX / match.bounds[3]; break;
                    default: throw new InvalidOperationException("Unsupported official atlas rotation.");
                }
                float x = ((match.offsets[0] + u * match.bounds[2]) / match.offsets[2] - .5f) * attachment.width * attachment.scaleX;
                float y = ((match.offsets[1] + (1f - v) * match.bounds[3]) / match.offsets[3] - .5f) * attachment.height * attachment.scaleY;
                result[i] = new[] { new Influence { Bone = attachment.bone,
                    Position = new Vector3(attachment.x + cos * x - sin * y, attachment.y + sin * x + cos * y, 0f) * .01f,
                    Weight = 1f } };
            }
            return result;
        }

        public void RefreshForCapture() => LateUpdate();

        public void EnsureOriginalAppendSkins(IEnumerable<string> skins, Func<string, Texture2D> texture,
            Func<string, Color> slotColor, Func<string, int> slotOrder = null)
        {
            var wanted = new HashSet<string>(skins, StringComparer.Ordinal);
            var regions = new Dictionary<string, Region>(StringComparer.Ordinal);
            foreach (var region in sourceBody.regions) regions.Add(region.name, region);
            var present = new HashSet<string>(StringComparer.Ordinal);
            var materials = new Dictionary<string, Material>(StringComparer.Ordinal);
            foreach (var draw in draws) {
                present.Add(draw.Skin + "\n" + draw.Slot + "\n" + draw.Attachment);
                var material = draw.Source.sharedMaterial;
                if (material != null && material.mainTexture != null)
                    materials[material.mainTexture.name] = material;
            }
            foreach (var attachment in sourceBody.attachments) {
                if (!wanted.Contains(attachment.skin) || present.Contains(attachment.skin + "\n" + attachment.slot + "\n" + attachment.attachment)) continue;
                Region region = regions[attachment.path];
                if (!materials.TryGetValue(region.page, out var material)) {
                    material = new Material(draws[0].Source.sharedMaterial) { name = region.page + " original append skin" };
                    material.mainTexture = texture(region.page) ?? throw new InvalidOperationException("Original append texture is unavailable: " + region.page);
                    material.SetTexture("_DyeTex", Texture2D.blackTexture);
                    appendMaterials.Add(material); materials.Add(region.page, material);
                }
                var source = new GameObject("__skin__" + attachment.skin, typeof(MeshRenderer));
                source.transform.SetParent(transform, false); source.layer = gameObject.layer;
                var renderer = source.GetComponent<MeshRenderer>(); renderer.sharedMaterial = material;
                renderer.sortingLayerID = draws[0].Source.sortingLayerID;
                renderer.sortingOrder = slotOrder == null ? 0 : slotOrder(attachment.slot);
                renderer.forceRenderingOff = true;
                Vector2[] uvs = AttachmentUvs(attachment, region);
                var vertices = attachment.kind == "mesh" ? MeshVertices(attachment, uvs.Length) : RegionVertices(attachment, uvs, region);
                var colors = new Color[vertices.Length];
                for (int vertex = 0; vertex < colors.Length; vertex++) colors[vertex] = slotColor(attachment.slot);
                draws.Add(new Draw { Source = renderer, Skin = attachment.skin, Slot = attachment.slot, Attachment = attachment.attachment,
                    Name = "[" + attachment.slot + "] " + attachment.attachment, Uvs = uvs, Colors = colors,
                    Vertices = vertices, Positions = new Vector3[vertices.Length],
                    Triangles = attachment.kind == "mesh" ? attachment.triangles : new[] { 0, 1, 2, 2, 3, 0 } });
            }
        }

        private void LateUpdate()
        {
            if (!initialized) return;
            foreach (Draw draw in draws)
            {
                if (draw.Source == null) continue;
                Transform drawParent = currentPose == null ? draw.Source.transform : transform;
                if (draw.Renderer != null && draw.Renderer.transform.parent != drawParent)
                    draw.Renderer.transform.SetParent(drawParent, false);
                bool visible = currentPose == null ? draw.Source.gameObject.activeInHierarchy
                    : draw.Source.gameObject.activeSelf && currentPose.Visible(draw.Skin, draw.Slot, draw.Attachment);
                if (!visible) { if (draw.Renderer != null) draw.Renderer.enabled = false; continue; }
                if (draw.Renderer == null) CreateDraw(draw);
                if (draw.Renderer.transform.parent != drawParent) draw.Renderer.transform.SetParent(drawParent, false);
                draw.Renderer.enabled = draw.Source.enabled && !draw.PreviousForceOff;
                if (!draw.Renderer.enabled) continue;
                draw.Renderer.sortingLayerID = draw.Source.sortingLayerID;
                draw.Renderer.sortingOrder = currentPose == null ? draw.Source.sortingOrder : currentPose.Order(draw.Slot);
                draw.Source.GetPropertyBlock(draw.Properties);
                draw.Renderer.SetPropertyBlock(draw.Properties);
                Matrix4x4 toLocal = draw.Renderer.transform.worldToLocalMatrix;
                for (int vertex = 0; vertex < draw.Vertices.Length; vertex++)
                {
                    Vector3 world = Vector3.zero;
                    foreach (Influence influence in draw.Vertices[vertex])
                        world += (currentPose == null ? bones[influence.Bone].TransformPoint(influence.Position)
                            : currentPose.World(influence.Bone).MultiplyPoint3x4(influence.Position)) * influence.Weight;
                    draw.Positions[vertex] = toLocal.MultiplyPoint3x4(world);
                }
                draw.Mesh.vertices = draw.Positions;
                draw.Mesh.RecalculateBounds();
            }
        }

        private static void CreateDraw(Draw draw)
        {
            var child = new GameObject("Official native attachment geometry", typeof(MeshFilter), typeof(MeshRenderer));
            child.transform.SetParent(draw.Source.transform, false);
            child.layer = draw.Source.gameObject.layer;
            draw.Mesh = new Mesh { name = draw.Name + " official bone geometry" };
            draw.Mesh.MarkDynamic();
            draw.Mesh.vertices = draw.Positions;
            draw.Mesh.uv = draw.Uvs;
            if (draw.Colors != null && draw.Colors.Length == draw.Positions.Length) draw.Mesh.colors = draw.Colors;
            draw.Mesh.triangles = draw.Triangles;
            child.GetComponent<MeshFilter>().sharedMesh = draw.Mesh;
            draw.Renderer = child.GetComponent<MeshRenderer>();
            draw.Renderer.sharedMaterials = draw.Source.sharedMaterials;
            draw.Renderer.shadowCastingMode = draw.Source.shadowCastingMode;
            draw.Renderer.receiveShadows = draw.Source.receiveShadows;
        }

        private void OnDestroy()
        {
            initialized = false;
            currentPose = null;
            foreach (var material in appendMaterials) {
                if (Application.isPlaying) Destroy(material); else DestroyImmediate(material);
            }
            foreach (Draw draw in draws)
            {
                if (draw.Source != null) draw.Source.forceRenderingOff = draw.PreviousForceOff;
                if (draw.Renderer != null)
                {
                    if (Application.isPlaying) Destroy(draw.Renderer.gameObject);
                    else DestroyImmediate(draw.Renderer.gameObject);
                }
                if (draw.Mesh != null)
                {
                    if (Application.isPlaying) Destroy(draw.Mesh);
                    else DestroyImmediate(draw.Mesh);
                }
            }
            draws.Clear();
        }
    }
}
