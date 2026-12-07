using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Official.ProfessionUI;
using Object = UnityEngine.Object;

[InitializeOnLoad]
public static class HomeStoryPlayerRenderingValidation
{
    const string Key = "Zjcs.HomeStoryPlayerRenderingValidation.Active";
    static HomeStoryPlayerRenderingValidation()
    {
        EditorApplication.playModeStateChanged += state => {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Key, false))
                new GameObject("Original Home player validation").AddComponent<HomeStoryPlayerRenderingRunner>();
        };
        EditorApplication.update += () => {
            if (SessionState.GetBool(Key, false) && EditorApplication.timeSinceStartup > SessionState.GetFloat(Key + ".Deadline", float.MaxValue))
                Finish(new TimeoutException("Original Home actor rendering exceeded its deadline"));
        };
    }

    public static void Run()
    {
        string work = Path.GetFullPath(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"));
        var owner = new DirectoryInfo(Path.GetFullPath(Application.dataPath));
        while (owner != null && !File.Exists(Path.Combine(owner.FullName, ".zjcs-validation.json"))) owner = owner.Parent;
        if (!File.Exists(Path.Combine(work, ".zjcs-validation.json")) || owner == null)
            throw new InvalidOperationException("Owned isolated Unity project required");
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        SessionState.SetBool(Key, true);
        var prior = Environment.GetEnvironmentVariable("ZJCS_BATTLE_INPUT_AUTOMATION");
        SessionState.SetBool(Key + ".hadEnv", prior != null);
        SessionState.SetString(Key + ".env", prior ?? "");
        Environment.SetEnvironmentVariable("ZJCS_BATTLE_INPUT_AUTOMATION", "1");
        SessionState.SetFloat(Key + ".Deadline", (float)EditorApplication.timeSinceStartup + 600);
        EditorApplication.EnterPlaymode();
    }

    public static void Finish(Exception error)
    {
        SessionState.SetBool(Key, false);
        Environment.SetEnvironmentVariable("ZJCS_BATTLE_INPUT_AUTOMATION",
            SessionState.GetBool(Key + ".hadEnv", false) ? SessionState.GetString(Key + ".env", "") : null);
        if (error != null) Debug.LogException(error);
        else Debug.Log("HOME_STORY_PLAYER_RENDERING_PASSED: " + HomeStoryPlayerRenderingRunner.Checks
            + " checks; both saved bodies use the original Home hierarchy and shared renderer; prone/wake, exact sleep/stair clips, native sleep clothing and restoration, unchanged cold-read wardrobe, controller refresh and formal Game actor coexistence.");
        EditorApplication.Exit(error == null ? 0 : 1);
    }
}

public sealed class HomeStoryPlayerRenderingRunner : MonoBehaviour
{
    public static int Checks { get; private set; }
    Exception loggedError;
    void OnEnable() => Application.logMessageReceived += OnLog;
    void OnDisable() => Application.logMessageReceived -= OnLog;
    void OnLog(string message, string stack, LogType type)
    {
        if (loggedError == null && (type == LogType.Error || type == LogType.Exception || type == LogType.Assert))
            loggedError = new InvalidOperationException(message + "\n" + stack);
    }

    IEnumerator Start()
    {
        IEnumerator test = Check();
        while (true)
        {
            object next;
            try { if (!test.MoveNext()) break; next = test.Current; }
            catch (Exception error) { HomeStoryPlayerRenderingValidation.Finish(error); yield break; }
            yield return next;
        }
        HomeStoryPlayerRenderingValidation.Finish(loggedError);
    }

    IEnumerator Check()
    {
        AudioListener.volume = 0;
        Application.runInBackground = true;
        var pipeline = UniversalRenderPipelineAsset.Create(ScriptableObject.CreateInstance<Renderer2DData>());
        GraphicsSettings.defaultRenderPipeline = pipeline;
        QualitySettings.renderPipeline = pipeline;
        var light = new GameObject("Validation global light").AddComponent<Light2D>();
        light.lightType = Light2D.LightType.Global;
        light.intensity = 1;
        var camera = new GameObject("Validation render camera").AddComponent<Camera>();
        camera.orthographic = true;
        camera.clearFlags = CameraClearFlags.SolidColor;
        camera.backgroundColor = new Color(.06f, .08f, .1f, 1);
        camera.nearClipPlane = .01f;
        camera.farClipPlane = 100;
        var target = new RenderTexture(720, 1280, 24);
        target.Create();
        camera.targetTexture = target;
        camera.gameObject.AddComponent<UniversalAdditionalCameraData>();
        string work = Path.GetFullPath(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"));
        var slots = new ProfileSlotCatalog(Path.Combine(work, "native-home-profiles-" + Guid.NewGuid().ToString("N")));
        var tables = ProfessionAppearanceTables.Load(Resources.Load<TextAsset>("Combat/SceneAppearance/appearance-tables").text);
        var config = Resources.Load<AppearanceConfig>("Combat/SceneAppearance/AppearanceConfig");
        var resolver = new ProfessionAppearanceResolver(tables);
        using var resources = new OfflineProfessionBattlePlayerResources();
        var formalFailures = new List<Exception>();
        foreach (int sex in new[] { 0, 1 })
        {
            string slot = slots.CreateSlot();
            var profile = OfflineMainlineProgressSession.OpenCharacter(slots, slot);
            var defaults = resolver.BuildDefaultAppearanceData(config, (Sex)sex, Profession.None);
            Require(profile.ApplyCharacterMutation(player => {
                player.CharacterCreated = true;
                player.CharacterName = "原始家园";
                player.InitialWeaponType = 0;
                player.Wardrobe.Sex = sex;
                player.Wardrobe.Profession = 0;
                foreach (var pair in defaults.SkinMap)
                    player.Wardrobe.BaseSkins.Add(new OfflineAppearanceSkin { Type = (int)pair.Key, Id = pair.Value.SkinId });
                foreach (var pair in defaults.DyeMap)
                    player.Wardrobe.Dyes.Add(new OfflineAppearanceDye { Type = (int)pair.Key, ColorId = pair.Value.ColorId,
                        Hue = pair.Value.Hsv.H, Saturation = pair.Value.Hsv.S, Value = pair.Value.Hsv.V });
            }, "home-native:create").IsApplied, "Unpromoted source appearance saves before weapon choice");
            profile = OfflineMainlineProgressSession.OpenCharacter(slots, slot);
            using var player = resources.CreateHome(transform, 10001 + sex, () => profile.Save.Player, _ => null);
            var actor = player.Actor;
            Require(actor.Root.GetComponentsInChildren<MonoBehaviour>(true).All(value => value),
                "Every original Home player component has its formal runtime script");
            actor.Root.transform.localScale = Vector3.one * .4f;
            Require(actor.Appearance.PlayerPhase == Zjcs.Official.CombatAppearance.PlayerPhase.Home
                && actor.Appearance.AppendSkinType == AppendSkinType.Home, "Original Home appearance phase and append mode");
            Require(actor.Root.transform.Find("PartSlot") && actor.Root.GetComponent<SortingGroup>()
                && actor.Root.CompareTag("Character"), "Original Home model's nodes, sorting boundary and tag");
            Require(actor.Renderer.UpdateWhenInvisible == 3 && Mathf.Abs(actor.Renderer.ZSpacing + .0002f) < .00000001f,
                "Original Home offscreen updates and layer depth survive the shared renderer");
            actor.Renderer.UpdateAnimationAndMesh();
            yield return null;
            Bounds standing = VisibleBounds(actor.Root);
            actor.PlayMotion("home/wakeUp_02");
            actor.FlushTrigger();
            float elapsed = 0;
            while (elapsed < .25f) { resources.Update(); elapsed += Time.deltaTime; yield return null; }
            Bounds prone = VisibleBounds(actor.Root);
            Bounds framing = standing;
            framing.Encapsulate(prone);
            camera.orthographicSize = Mathf.Max(framing.extents.y * 1.25f, framing.extents.x / camera.aspect * 1.25f);
            camera.transform.position = new Vector3(framing.center.x, framing.center.y, -10);
            yield return null;
            Capture(camera, target, Path.Combine(work, "home-" + sex + "-prone.png"));
            actor.PlayMotion("home/wakeUp_01");
            actor.FlushTrigger();
            elapsed = 0;
            while (elapsed < 1.5f) { resources.Update(); elapsed += Time.deltaTime; yield return null; }
            yield return null;
            Capture(camera, target, Path.Combine(work, "home-" + sex + "-waking.png"));
            while (elapsed < 3.2f) { resources.Update(); elapsed += Time.deltaTime; yield return null; }
            yield return null;
            Capture(camera, target, Path.Combine(work, "home-" + sex + "-standing.png"));
            Bounds risen = VisibleBounds(actor.Root);
            Require(risen.size.y > prone.size.y, "The original wake motion visibly raises the shared character body");
            player.RefreshAppearance();
            Require(actor.Animator.runtimeAnimatorController.animationClips.Any(clip => clip && clip.name == "home/wakeUp_02")
                && actor.Animator.runtimeAnimatorController.animationClips.Any(clip => clip && clip.name == "home/wakeUp_01"),
                "Original forced-motion overrides survive appearance refresh");
            var graphBindings=JObject.Parse(Resources.Load<TextAsset>("Home/ActorGraphs/animation-clips").text);
            var wanted=new[]{"home/sleep_01","home/sleep_02","home/sleep_03","home/sleep_04","home/sleep_05","home/climbStairs_02"};
            foreach(string name in wanted) {
                var motion=((JObject)graphBindings["clips"]).Properties().Select(value=>value.Value)
                    .Single(value=>(string)value["name"]==name && ((string)value["resource"]).Contains("/Male_1/"));
                var clip=Resources.Load<AnimationClip>((string)motion["resource"]);
                Require(clip && actor.TryPlayClip(clip),"Actual original graph clip binds directly to the shared actor: "+name);
                actor.FlushTrigger();
                actor.Animator.Update(Mathf.Min(.25f,clip.length*.5f));actor.Renderer.UpdateAnimationAndMesh();
                yield return null;
                Bounds bounds=VisibleBounds(actor.Root);
                camera.orthographicSize=Mathf.Max(bounds.extents.y*1.25f,bounds.extents.x/camera.aspect*1.25f);
                camera.transform.position=new Vector3(bounds.center.x,bounds.center.y,-10);
                Require(actor.Animator.GetCurrentAnimatorClipInfo(0).Concat(actor.Animator.GetNextAnimatorClipInfo(0))
                    .Any(value=>value.clip==clip),"Actual actor controller plays the exact graph clip object: "+name);
                var applied = actor.Renderer.ApplyAnimatorPose();
                var motionFrame = applied.Current.Clip == clip ? applied.Current : applied.Incoming.Value;
                var motionState = applied.Current.Clip == clip ? actor.Animator.GetCurrentAnimatorStateInfo(0)
                    : actor.Animator.GetNextAnimatorStateInfo(0);
                Require(Mathf.Abs(motionFrame.MotionTime - motionState.normalizedTime * clip.length) < .00001f,
                    "Original graph carrier keeps its actual Animator clock without stretching the skeleton");
                if (sex == 1 && name == "home/climbStairs_02")
                    Require(Mathf.Abs(motionFrame.Animation.Duration - clip.length) > .9f,
                        "The female skeleton retains its own longer motion under the exact original graph carrier");
                Capture(camera,target,Path.Combine(work,"home-"+sex+"-"+name.Replace('/','_')+".png"));
                player.RefreshAppearance();
                Require(actor.Animator.runtimeAnimatorController.animationClips.Contains(clip),"Graph clip survives native appearance refresh");
            }
            Require(actor.TryPlayAnimation("idle"),"Actual graph animation trigger reaches the shared actor");
            actor.FlushTrigger();
            string savedAppearance = JsonUtility.ToJson(profile.Save.Player.Wardrobe);
            var runtimeBefore = actor.Appearance.AppearanceRuntimeData;
            var originalSkins = new Dictionary<SkinType, string>(runtimeBefore.SkinMap);
            var sleepConfig = config.GetOverrideConfig(AppearanceOverrideType.Sleep);
            var sleepIds = sex == 0 ? sleepConfig.MaleOverrideSkinIdList : sleepConfig.FemaleOverrideSkinIdList;
            Require(sleepIds.Count > 0 && !player.IsWearingSleepCloth(), "Saved Home actor starts without a runtime sleep override");
            Require(player.SetSleepClothAppearance(true) && player.IsWearingSleepCloth(), "Original Home sleep host applies its lazily-owned override");
            Require(ReferenceEquals(runtimeBefore, actor.Appearance.AppearanceRuntimeData), "Sleep change rebuilds the same native runtime appearance object");
            foreach (int id in sleepIds)
            {
                var skin = tables.SpineSkinInfoParser.Get(id);
                Require(actor.Appearance.AppearanceRuntimeData.SkinMap[skin.SkinType] == skin.SkinName,
                    "Actual saved sex selects exact configured sleep skin: " + id);
            }
            player.RefreshAppearance();
            Require(player.SetSleepClothAppearance(true), "Repeated graph sleep request remains valid after native appearance refresh");
            actor.Renderer.UpdateAnimationAndMesh();
            yield return null;
            Bounds sleepBounds = VisibleBounds(actor.Root);
            camera.orthographicSize = Mathf.Max(sleepBounds.extents.y * 1.25f, sleepBounds.extents.x / camera.aspect * 1.25f);
            camera.transform.position = new Vector3(sleepBounds.center.x, sleepBounds.center.y, -10);
            Capture(camera, target, Path.Combine(work, "home-" + sex + "-sleep-clothes.png"));
            Require(JsonUtility.ToJson(profile.Save.Player.Wardrobe) == savedAppearance, "Sleep runtime override leaves the saved wardrobe intact");
            Require(player.SetSleepClothAppearance(false) && !player.IsWearingSleepCloth(), "Original Home wake host clears its sleep override");
            Require(originalSkins.Count == actor.Appearance.AppearanceRuntimeData.SkinMap.Count
                && originalSkins.All(pair => actor.Appearance.AppearanceRuntimeData.SkinMap[pair.Key] == pair.Value),
                "Waking restores every saved skin through the same native appearance implementation");
            actor.Renderer.UpdateAnimationAndMesh();
            yield return null;
            Capture(camera, target, Path.Combine(work, "home-" + sex + "-sleep-clothes-restored.png"));
            profile.Reload();
            Require(JsonUtility.ToJson(profile.Save.Player.Wardrobe) == savedAppearance, "Sleep and wake leave the cold-read wardrobe unchanged");
            // Original onboarding reaches a map only after choosing its weapon.
            var mapPlayer = JsonUtility.FromJson<OfflinePlayerProgress>(JsonUtility.ToJson(profile.Save.Player));
            mapPlayer.InitialWeaponType = sex == 0 ? 200 : 201;
            try
            {
                using var formal = resources.Create(transform, 11001 + sex, () => mapPlayer, _ => null);
                formal.Actor.Root.transform.localPosition = Vector3.right * 20;
                formal.Actor.Renderer.UpdateAnimationAndMesh();
                Require(formal.Actor.Renderer.UpdateWhenInvisible == 0 && formal.Actor.Renderer.ZSpacing == 0,
                    "Formal Game renderer retains its own source settings");
            }
            catch (Exception error) { formalFailures.Add(error); }
            yield return null;
        }
        if (formalFailures.Count > 0) throw new AggregateException("Formal Game actor coexistence failed", formalFailures);
        camera.targetTexture = null;
        target.Release();
        Object.Destroy(target);
    }

    static Bounds VisibleBounds(GameObject root)
    {
        var renderers = root.GetComponentsInChildren<MeshRenderer>().Where(value => value.enabled
            && value.GetComponent<MeshFilter>()?.sharedMesh?.vertexCount > 0).ToArray();
        Require(renderers.Length > 0, "Native actor contains visible original attachment geometry");
        Bounds result = renderers[0].bounds;
        foreach (var renderer in renderers.Skip(1)) result.Encapsulate(renderer.bounds);
        return result;
    }

    static void Capture(Camera camera, RenderTexture target, string path)
    {
        camera.Render();
        RenderTexture prior = RenderTexture.active;
        var image = new Texture2D(target.width, target.height, TextureFormat.RGBA32, false);
        try
        {
            RenderTexture.active = target;
            image.ReadPixels(new Rect(0, 0, target.width, target.height), 0, 0);
            image.Apply();
            var pixels = image.GetPixels32();
            Color32 background = pixels[0];
            Require(pixels.Count(value => Math.Abs(value.r - background.r) + Math.Abs(value.g - background.g)
                + Math.Abs(value.b - background.b) > 30) > 500, "Actual render contains the original character");
            File.WriteAllBytes(path, image.EncodeToPNG());
        }
        finally { RenderTexture.active = prior; Object.Destroy(image); }
    }

    static void Require(bool value, string message)
    { if (!value) throw new InvalidOperationException(message); Checks++; }
}
