using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using Spine.Unity;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using Zjcs.Official.BattleMaterialPlayables;
using Zjcs.Official.MapMonsterLoading;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.StoryAnimation;
using Zjcs.Official.StorySourceFade;
using Zjcs.Presentation.World;
using Object = UnityEngine.Object;
using Follower = Zjcs.Official.ProfessionUI.SkeletonRendererFollower;

[InitializeOnLoad]
public static class MapMonsterLoaderValidation
{
    const string Active = "Zjcs.CurrentMapMonsterLoaderValidation";
    static MapMonsterLoaderValidation()
    {
        EditorApplication.playModeStateChanged += state => {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Active, false))
                new GameObject("Original map monster loader probe").AddComponent<Runner>();
        };
    }
    public static void Run()
    {
        string work = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        if (string.IsNullOrEmpty(work) || !File.Exists(Path.Combine(work, ".zjcs-validation.json"))
            || Path.GetFullPath(Application.dataPath) != Path.GetFullPath(Path.Combine(work, "world-unity/Assets")))
            throw new InvalidOperationException("Use the owned island validation project.");
        Environment.SetEnvironmentVariable("ZJCS_BATTLE_INPUT_AUTOMATION", "1");
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        SessionState.SetBool(Active, true); EditorApplication.EnterPlaymode();
    }
    static void Require(bool value, string message) { if (!value) throw new InvalidOperationException(message); }
    static void Set(object owner, string name, object value) => owner.GetType()
        .GetField(name, BindingFlags.Instance | BindingFlags.NonPublic).SetValue(owner, value);

    // The fixture supplies prefab-serialized lists before activation. Avoid the
    // inspector callback that AddComponent invokes before those inputs exist.
    public sealed class SpriteListFixture : SpriteRendererList { void OnValidate() { } }

    // This probes the loader's SDK/host boundary with an already verified native
    // actor. It does not substitute that actor for any game's monster identity.
    sealed class Handler : IMapMonsterLoadHandler
    {
        public GameObject Model, Shadow;
        public Transform OriginalParent;
        public Vector3 OriginalPosition, OriginalScale;
        public Quaternion OriginalRotation;
        public SpriteRendererList Sprites;
        public Follower ExternalFollower;
        public readonly List<string> Events = new List<string>();
        public int Borrowed;
        public GameObject BorrowMonster(int id, Transform slot, bool autoActive)
        {
            Require(id == 42 && Borrowed == 0 && slot, "Borrow the requested model through the original host port");
            Events.Add("borrow-model"); Borrowed++;
            Model.transform.SetParent(slot, false); Model.SetActive(autoActive); return Model;
        }
        public void ReturnMonster(int id, GameObject model)
        {
            Require(id == 42 && model == Model && Borrowed == 1 && Sprites.mySpriteList.Count == 0
                && ExternalFollower.SkeletonAnimation == null && !ExternalFollower.SkeletonRenderer,
                "Original cleanup removes shadow sprites and clears external followers before returning the model");
            Events.Add("return-model"); Borrowed--;
            model.transform.SetParent(OriginalParent, false);
            model.transform.localPosition = OriginalPosition; model.transform.localRotation = OriginalRotation;
            model.transform.localScale = OriginalScale;
        }
        public GameObject BorrowShadow(GameObject prefab, Transform slot, bool autoActive)
        {
            Events.Add("borrow-shadow"); Shadow = Object.Instantiate(prefab, slot, false);
            Shadow.SetActive(autoActive); return Shadow;
        }
        public void ReturnShadow(GameObject prefab, GameObject shadow)
        {
            Require(shadow == Shadow && Borrowed == 0, "The original loader returns the model before its shadow");
            Events.Add("return-shadow"); shadow.SetActive(false); Object.Destroy(shadow); Shadow = null;
        }
    }
    public sealed class Runner : MonoBehaviour
    {
        string failure;
        void Observe(string message, string stack, LogType type)
        { if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert) failure ??= message; }
        IEnumerator Start()
        {
            Application.runInBackground = true; AudioListener.volume = 0;
            Application.logMessageReceived += Observe;
            var steps = Check();
            while (true)
            {
                bool more;
                try { more = steps.MoveNext(); }
                catch (Exception error) { Debug.LogException(error); SessionState.SetBool(Active, false); EditorApplication.Exit(1); yield break; }
                if (!more) break;
                yield return steps.Current;
            }
            Application.logMessageReceived -= Observe;
            Debug.Log("CURRENT_MAP_MONSTER_LOADER_NATIVE_BINDINGS_PASSED");
            SessionState.SetBool(Active, false); EditorApplication.Exit(0);
        }
        IEnumerator Check()
        {
            var actor = new GameObject("Actual native SDK actor fixture").AddComponent<OfficialNativeMapNpcModel>();
            actor.Initialize("Map10/Native/Npcs/8402-model");
            float deadline = Time.realtimeSinceStartup + 30;
            while (!actor.IsReady)
            {
                Require(Time.realtimeSinceStartup < deadline && failure == null, "The actual native skeleton initializes: " + failure);
                yield return null;
            }
            var skeleton = actor.GetComponentInChildren<SkeletonMecanim>();
            Require(skeleton && skeleton.Skeleton.FindBone("shadow") != null,
                "The original SDK actor supplies a real shadow bone for the loader branch");
            var appearance = actor.GetComponentsInChildren<AppearanceRendererLite>().Single();
            var root = new GameObject("Original loader owner"); root.SetActive(false);
            var controller = root.AddComponent<AnimationController>();
            var property = root.AddComponent<MeshMaterialProperty>();
            var sprites = root.AddComponent<SpriteListFixture>();
            sprites.mySpriteList = new List<SpriteRenderer>(); sprites.FadeInCompleteActiveGO = new List<GameObject>();
            typeof(SpriteRendererList).GetField("mFordingSpriteList", BindingFlags.Instance | BindingFlags.NonPublic)
                .SetValue(sprites, new List<FordingSpriteRenderer>());
            var slot = new GameObject("Original model slot").transform; slot.SetParent(root.transform, false);
            var shadowSlot = new GameObject("Original explicit shadow slot").transform; shadowSlot.SetParent(root.transform, false);
            var followerObject = new GameObject("Original external follower"); followerObject.SetActive(false);
            var follower = followerObject.AddComponent<Follower>(); follower.InitializeOnAwake = false; follower.BoneName = "shadow";
            follower.Gos = Array.Empty<GameObject>(); followerObject.SetActive(true);
            var shadowPrefab = new GameObject("Shadow host-port fixture"); shadowPrefab.SetActive(false);
            var shadowFollower = shadowPrefab.AddComponent<Follower>(); shadowFollower.InitializeOnAwake = false;
            shadowFollower.BoneName = "shadow"; shadowFollower.Gos = Array.Empty<GameObject>();
            shadowPrefab.AddComponent<SpriteRenderer>().sprite = actor.GetComponentsInChildren<SpriteRenderer>(true).First().sprite;
            var handler = new Handler { Model = skeleton.gameObject, OriginalParent = skeleton.transform.parent,
                OriginalPosition = skeleton.transform.localPosition, OriginalRotation = skeleton.transform.localRotation,
                OriginalScale = skeleton.transform.localScale, Sprites = sprites, ExternalFollower = follower };
            var loader = root.AddComponent<MapMonsterLoader>(); loader.SpriteRendererList = sprites;
            loader.Slot = slot; loader.ShadowPrefab = shadowPrefab;
            Set(loader, "mSkeletonFollower", new List<BaseSkeletonFollower> { follower });
            Set(loader, "mShadowSlot", shadowSlot);
            loader.Configure(handler, NativeSpineMapMonsterFadeRenderer.Bind);
            int preUnload = 0;
            loader.OnMonsterPreUnload += () => {
                if (handler.Borrowed > 0)
                    Require(sprites.mySpriteList.Count == (loader.ShadowPrefab ? 1 : 0) && follower.SkeletonAnimation != null,
                        "The original pre-unload event precedes sprite and follower cleanup");
                handler.Events.Add("pre-unload"); preUnload++;
            };
            root.SetActive(true); sprites.Alpha = .63f;
            loader.Load(42);
            Require(controller.myAnimator == skeleton.GetComponent<Animator>() && controller.myInited,
                "The original loader initializes the actual model animator on its owner");
            Require(skeleton.transform.parent == slot && skeleton.transform.localPosition == Vector3.zero,
                "The original loader binds its borrowed model at the authored slot origin");
            Require(handler.Shadow && handler.Shadow.transform.parent == shadowSlot && sprites.mySpriteList.Count == 1
                && handler.Shadow.GetComponent<Follower>().SkeletonAnimation != null && follower.SkeletonAnimation != null,
                "The real shadow bone initializes original shadow and external followers");
            Require(Mathf.Abs(skeleton.Skeleton.A - .63f) < .00001f
                && Mathf.Abs(handler.Shadow.GetComponent<SpriteRenderer>().color.a - .63f) < .00001f,
                "The shared original sprite fade controls the actual native skeleton and borrowed shadow");
            property.Init(); Require(property.Valid, "The original material target resolves the native appearance's independent materials");
            yield return null; yield return null;
            Require(failure == null, "Original native model bindings remain valid while running: " + failure);
            loader.Release(); yield return null;
            Require(handler.Events.SequenceEqual(new[] { "pre-unload", "borrow-model", "borrow-shadow", "pre-unload", "return-model", "return-shadow" })
                && handler.Borrowed == 0 && preUnload == 2, "The original release order is retained without outstanding borrows");
            // Exercise the original null-shadow and nonpositive-ID branches too.
            loader.ShadowPrefab = null; loader.Load(42); loader.Load(0); loader.Load(-1); loader.Release();
            Require(handler.Borrowed == 0 && sprites.mySpriteList.Count == 0 && follower.SkeletonAnimation == null,
                "Repeated load and nonpositive IDs release prior bindings without creating another model");
            Object.Destroy(root); Object.Destroy(followerObject); Object.Destroy(shadowPrefab); Object.Destroy(actor.gameObject);
            yield return null; yield return null;
            Require(failure == null, "Original loader exit releases its actual native bindings: " + failure);
        }
    }
}
