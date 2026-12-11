using System;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.WindowContainers;
using Zjcs.Official.World.Map13MiniMapWindows;
using Zjcs.Official.WorldUI;

namespace Zjcs.Offline.Story
{
    // Restores serialized original components onto the already migrated native
    // hierarchy. WindowManager/WindowContainer own all queue and lifecycle rules.
    public sealed class NativeStoryWindowBindings
    {
        [Serializable] private sealed class Document { public string manifest; public int mapClassId; public Prefab[] prefabs; }
        [Serializable] private sealed class Prefab { public string name, originalPath; public Binding[] bindings; }
        [Serializable] private sealed class Binding { public string path, type; public int enabled; public Fields fields; }
        [Serializable] private sealed class Reference { public string path, type, asset; }
        [Serializable] private sealed class Fields
        {
            public Reference mShowClip, mHideClip, mLoopClip, mBtn, mMaskImg, mImage;
            public Reference[] MaskList;
            public int mMaskType, mWindowType, mFullScreen, mCloseByClickMask, mAutoCloseWhenContainerDisable, mIsDuplicate;
            public int mContainerType, ContainerPriority;
            public Color MaskColor;
            public string[] StoryNodeKeys;
            public Reference[] StoryNodes;
            public Reference mMainCanvasGroup, mWorldPanel;
            public Reference[] myHideUI, myWithoutCharacterUIs, myWithCharacterUIs, myLeaderUIs, myMemberUIs;
        }
        private readonly Document data;
        public NativeStoryWindowBindings(int mapClassId)
        {
            var asset = Resources.Load<TextAsset>("Map" + mapClassId + "/Windows/window-bindings");
            data = asset ? JsonUtility.FromJson<Document>(asset.text) : null;
            if (data == null || string.IsNullOrEmpty(data.manifest) || data.mapClassId != mapClassId || data.prefabs == null)
                throw new InvalidDataException("Selected original map window bindings are missing.");
        }

        private Prefab Find(string name) => Array.Find(data.prefabs, row => row.name == name)
            ?? throw new InvalidDataException("Unbound original map window: " + name);
        public string PrefabNameForAssetPath(string path)
        {
            var prefab = Array.Find(data.prefabs, row => row.originalPath == "Assets/Prefabs/" + path);
            return prefab?.name ?? throw new InvalidDataException("Unbound original popup asset: " + path);
        }
        public string WindowPathForPrefab(string name)
        {
            string path = Find(name).originalPath;
            const string prefix = "Assets/Prefabs/UI/";
            if (!path.StartsWith(prefix, StringComparison.Ordinal) || !path.EndsWith(".prefab", StringComparison.Ordinal))
                throw new InvalidDataException("Original window asset path differs: " + path);
            return path.Substring(prefix.Length, path.Length - prefix.Length - ".prefab".Length);
        }
        private static GameObject Resolve(GameObject root, string path)
        {
            int split = path.IndexOf('/', 1);
            string name = split < 0 ? path.Substring(1) : path.Substring(1, split - 1);
            if (root.name != name && root.name != name + "(Clone)") throw new InvalidDataException("Original window root differs: " + path);
            return split < 0 ? root : root.transform.Find(path.Substring(split + 1))?.gameObject
                ?? throw new InvalidDataException("Original window hierarchy is incomplete: " + path);
        }
        private static void Set(object owner, string name, object value)
        {
            for (Type type = owner.GetType(); type != null; type = type.BaseType)
            {
                var field = type.GetField(name, BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.DeclaredOnly);
                if (field == null) continue;
                field.SetValue(owner, field.FieldType.IsEnum ? Enum.ToObject(field.FieldType, value) : value);
                return;
            }
            throw new InvalidDataException("Original window field is unavailable: " + name);
        }
        private static void RequireInactive(GameObject root)
        { if (root.activeInHierarchy) throw new InvalidOperationException("Bind original window services before enabling its hierarchy."); }

        public PopupWindow BindPopup(GameObject root, string prefabName, IMap13PopupWindowHost manager)
        {
            RequireInactive(root);
            PopupWindow result = null;
            foreach (var binding in Find(prefabName).bindings)
            {
                var owner = Resolve(root, binding.path);
                if (binding.type == "PopupWindow")
                {
                    var legacy = owner.GetComponent<WorldPopupWindow>();
                    if (!legacy) throw new InvalidDataException("Original imported popup clips are unavailable: " + binding.path);
                    var popup = owner.GetComponent<PopupWindow>() ?? owner.AddComponent<PopupWindow>();
                    foreach (string field in new[] { "mShowClip", "mHideClip", "mLoopClip" })
                    {
                        var reference = (Reference)typeof(Fields).GetField(field).GetValue(binding.fields);
                        var clip = (AnimationClip)typeof(WorldPopupWindow).GetField(field).GetValue(legacy);
                        if (string.IsNullOrEmpty(reference?.asset) ? clip != null : clip == null || clip.name != reference.asset)
                            throw new InvalidDataException("Original popup animation binding differs: " + prefabName + "/" + field);
                        Set(popup, field, clip);
                    }
                    foreach (string field in new[] { "mMaskType", "mWindowType" }) Set(popup, field, (int)typeof(Fields).GetField(field).GetValue(binding.fields));
                    foreach (string field in new[] { "mFullScreen", "mCloseByClickMask", "mAutoCloseWhenContainerDisable", "mIsDuplicate" })
                        Set(popup, field, (int)typeof(Fields).GetField(field).GetValue(binding.fields) != 0);
                    popup.WindowManager = manager;
                    popup.enabled = binding.enabled != 0;
                    legacy.enabled = false;
                    if (owner == root) result = popup;
                }
                else if (binding.type == "WindowMaskEffectColor")
                {
                    var effect = owner.AddComponent<WindowMaskEffectColor>();
                    effect.MaskColor = binding.fields.MaskColor;
                    effect.enabled = binding.enabled != 0;
                }
                else if (binding.type != "StoryNodeRegister") throw new InvalidDataException("Unexpected original popup binding: " + binding.type);
            }
            return result ? result : throw new InvalidDataException("Original root PopupWindow is missing: " + prefabName);
        }

        public void BindRegistrations(GameObject root, string prefabName, Zjcs.Official.ProfessionUI.IProfessionStoryNodeRegister nodes)
        {
            RequireInactive(root);
            foreach (var binding in Find(prefabName).bindings)
            {
                if (binding.type != "StoryNodeRegister") continue;
                var owner = Resolve(root, binding.path);
                var registration = owner.GetComponent<Zjcs.Official.ProfessionUI.StoryNodeRegister>()
                    ?? owner.AddComponent<Zjcs.Official.ProfessionUI.StoryNodeRegister>();
                registration.StoryNodeKeys = new List<string>(binding.fields.StoryNodeKeys);
                registration.StoryNodes = new List<GameObject>();
                foreach (var reference in binding.fields.StoryNodes)
                    registration.StoryNodes.Add(string.IsNullOrEmpty(reference?.path) ? null : Resolve(root, reference.path));
                registration.enabled = binding.enabled != 0;
                registration.Init(nodes);
            }
        }
        public static void BindViewDrivers(GameObject root, IMap13PopupWindowHost manager)
        {
            foreach (var popup in root.GetComponentsInChildren<PopupWindow>(true))
            {
                var view = popup.GetComponent<WorldPopupWindow>();
                if (view && !view.HasNativeDriver) view.BindNativeDriver(new NativePopupWindowDriver(popup, manager));
            }
        }

        public NativeStorySceneUi BindSceneUi(GameObject root, string prefabName)
        {
            RequireInactive(root);
            var binding = Array.Find(Find(prefabName).bindings, row => row.type == "WorldUIRoot")
                ?? throw new InvalidDataException("Original world UI root binding is missing.");
            var target = Resolve(root, binding.fields.mWorldPanel.path);
            var source = Array.Find(Find(prefabName).bindings, row => row.type == "WorldPanel" && row.path == binding.fields.mWorldPanel.path)
                ?? throw new InvalidDataException("Original world panel binding is missing.");
            var panel = target.GetComponent<WorldPanel>() ?? target.AddComponent<WorldPanel>();
            foreach (string name in new[] { "myHideUI", "myWithoutCharacterUIs", "myWithCharacterUIs", "myLeaderUIs", "myMemberUIs" })
            {
                var references = (Reference[])typeof(Fields).GetField(name).GetValue(source.fields);
                Set(panel, name, Array.ConvertAll(references ?? Array.Empty<Reference>(), reference => Resolve(root, reference.path)));
            }
            var legacy = root.GetComponent<WorldPanel>();
            if (legacy && legacy != panel)
            {
                panel.matchContents = legacy.matchContents;
                panel.downloadContents = legacy.downloadContents;
                // This is an inactive scene clone; replace the historical host
                // attachment before either component can receive Awake.
                UnityEngine.Object.DestroyImmediate(legacy);
            }
            return new NativeStorySceneUi(Resolve(root, binding.fields.mMainCanvasGroup.path).GetComponent<CanvasGroup>(),
                panel);
        }

        public WindowContainer[] BindContainers(GameObject root, string prefabName, IWindowContainerManager manager,
            IPopupWindowsFactory factory, IWindowContainerApplication application, IBlurManager blur)
        {
            RequireInactive(root);
            var prefab = Find(prefabName);
            var masks = new Dictionary<string, WindowMaskBase>();
            foreach (var binding in prefab.bindings)
            {
                if (binding.type != "WindowMask" && binding.type != "WindowBlurMask") continue;
                var owner = Resolve(root, binding.path);
                WindowMaskBase mask;
                if (binding.type == "WindowMask") mask = owner.AddComponent<WindowMask>();
                else
                {
                    var image = owner.AddComponent<WindowBlurMask>();
                    image.BlurManager = blur ?? throw new ArgumentNullException(nameof(blur));
                    Set(image, "mImage", Resolve(root, binding.fields.mImage.path).GetComponent<RawImage>());
                    mask = image;
                }
                Set(mask, "mMaskType", binding.fields.mMaskType);
                Set(mask, "mBtn", Resolve(root, binding.fields.mBtn.path).GetComponent<Button>());
                Set(mask, "mMaskImg", string.IsNullOrEmpty(binding.fields.mMaskImg?.path) ? null : Resolve(root, binding.fields.mMaskImg.path).GetComponent<Image>());
                mask.enabled = binding.enabled != 0;
                masks.Add(binding.path, mask);
            }
            var result = new List<WindowContainer>();
            foreach (var binding in prefab.bindings)
            {
                if (binding.type != "WindowContainer") continue;
                var container = Resolve(root, binding.path).AddComponent<WindowContainer>();
                Set(container, "mContainerType", binding.fields.mContainerType);
                container.ContainerPriority = binding.fields.ContainerPriority;
                var orderedMasks = new List<WindowMaskBase>();
                foreach (var reference in binding.fields.MaskList) orderedMasks.Add(masks[reference.path]);
                Set(container, "MaskList", orderedMasks);
                container.WindowManager = manager;
                container.PopupWindowsFactory = factory;
                container.ApplicationService = application;
                container.enabled = binding.enabled != 0;
                result.Add(container);
            }
            if (result.Count == 0) throw new InvalidDataException("Original native window container is missing.");
            return result.ToArray();
        }
    }
}
