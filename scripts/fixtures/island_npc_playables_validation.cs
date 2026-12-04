using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Threading;
using UnityEditor;
using UnityEditor.Animations;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using Cysharp.Threading.Tasks;
using Zjcs.Official.EntityContainers;
using Zjcs.Official.EntityLoading;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.StoryAttachment;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.StoryPlayableRequests;
using Zjcs.Official.StoryPlayableManager;
using Zjcs.Official.StoryNpcRequests;
using Zjcs.Offline.World.MainlineStoryPlayables;
using Pos2d = Zjcs.Official.World.NativeTerrain.Common.Pos2d;
using ClientContainer = Zjcs.Official.EntityContainers.MyContainer;

[InitializeOnLoad]
public static class IslandNpcPlayablesValidation
{
    const string Active = "Zjcs.IslandNpcPlayablesValidation";
    static IslandNpcPlayablesValidation()
    {
        EditorApplication.playModeStateChanged += state => {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Active, false))
                new GameObject("Island native NPC playable validation").AddComponent<IslandNpcPlayablesRunner>();
        };
        EditorApplication.update += () => {
            if (SessionState.GetBool(Active, false) && EditorApplication.timeSinceStartup > SessionState.GetFloat(Active + ".deadline", float.MaxValue))
                Finish(new TimeoutException("Island native NPC playable validation timed out."));
        };
    }
    public static void Run()
    {
        var work = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        if (string.IsNullOrEmpty(work) || !Path.GetFullPath(Application.dataPath).StartsWith(Path.GetFullPath(work) + Path.DirectorySeparatorChar))
            throw new InvalidOperationException("Owned validation project required.");
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        GraphicsSettings.defaultRenderPipeline = AssetDatabase.LoadAssetAtPath<RenderPipelineAsset>("Assets/Official/World/Map/13/NativePipeline/UniversalRenderPipeline.asset");
        if (!GraphicsSettings.defaultRenderPipeline) throw new InvalidDataException("Original shared world render pipeline is absent.");
        QualitySettings.renderPipeline = null; PlayerSettings.colorSpace = ColorSpace.Linear;
        var controller = AnimatorController.CreateAnimatorControllerAtPath("Assets/ValidationNpc.controller");
        foreach (string parameter in new[] { "appear_01", "disappear_01" }) controller.AddParameter(parameter, AnimatorControllerParameterType.Bool);
        controller.layers[0].stateMachine.AddState("Validation source animator");
        AssetDatabase.SaveAssets();
        SessionState.SetBool(Active, true);
        SessionState.SetFloat(Active + ".deadline", (float)EditorApplication.timeSinceStartup + 300);
        EditorApplication.EnterPlaymode();
    }
    public static void Finish(Exception error)
    {
        SessionState.SetBool(Active, false);
        if (error == null) Debug.Log("ISLAND_NATIVE_NPC_PLAYABLES_PASSED"); else Debug.LogException(error);
        EditorApplication.Exit(error == null ? 0 : 1);
    }
}

public sealed class IslandNpcPlayablesRunner : MonoBehaviour, IStoryNpcMapRoot, IProfessionSoundHost
{
    public ClientContainer MyContainer { get; private set; }
    IProfessionSoundHost previousSound;
    readonly List<uint> sounds = new List<uint>();
    int errors;
    public uint PostEvent(uint eventId, GameObject emitter) { Require(eventId != 0 && emitter, "Native event identity/emitter"); sounds.Add(eventId); return (uint)sounds.Count; }
    void OnLog(string text, string stack, LogType type) { if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert) errors++; }
    void OnDestroy() { Application.logMessageReceived -= OnLog; OfficialWwiseEvent.Host = previousSound; }
    static void Require(bool value, string reason) { if (!value) throw new InvalidOperationException(reason); }
    static object Fixture(string name, params object[] args)
    {
        var type = typeof(Zjcs.Editor.Map14.OfficialMap14EntityContainerAcceptance).GetNestedType(name, BindingFlags.NonPublic);
        return Activator.CreateInstance(type, BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic, null, args, null);
    }
    IEnumerator Start()
    {
        Application.runInBackground = true; AudioListener.volume = 0;
        Application.logMessageReceived += OnLog;
        previousSound = OfficialWwiseEvent.Host; OfficialWwiseEvent.Host = this;
        var steps = Steps();
        while (true)
        {
            object current;
            try { if (!steps.MoveNext()) break; current = steps.Current; }
            catch (Exception e) { IslandNpcPlayablesValidation.Finish(e); yield break; }
            yield return current;
        }
        IslandNpcPlayablesValidation.Finish(errors == 0 ? null : new Exception("Native playback emitted " + errors + " errors."));
    }
    MyEntity Create(int classId)
    {
        MyEntity entity = null;
        MyContainer.MyClientStoryNPCEntityHandler.CreateClientEntity(classId, new Pos2d(0, 0), value => entity = value);
        Require(entity && entity.Id.ContainerId == -1, "Original exclusive NPC identity");
        var attach = entity.gameObject.AddComponent<AttachAgent>(); attach.myBoneNameList.Add(""); attach.myBoneList.Add(entity.transform); attach.Init();
        var animator = entity.gameObject.AddComponent<Animator>();
        animator.runtimeAnimatorController = AssetDatabase.LoadAssetAtPath<RuntimeAnimatorController>("Assets/ValidationNpc.controller");
        return entity;
    }
    IEnumerator Steps()
    {
        var registry = RegisteredStoryPlayableAssets.Load("Map10/Native/NpcPlayables/registry", "911_156995");
        Require(registry.GetRegisterProxy("missing") == null, "Original missing registration returns null");
        var scope = MainlineStoryPlayableScope.AttachTo(gameObject);
        var proxy = new StoryHandleProxy { RegisterProxyLookup = registry.GetRegisterProxy };
        proxy.BindMyPlayableManager(new ActivePlayableManagerInfo { MyPlayableManager = scope.Manager });
        var host = new GameObject("Original container boundary"); host.SetActive(false);
        MyContainer = host.AddComponent<ClientContainer>(); MyContainer.myEntitySlot = host.transform;
        var source = (IClientEntityContainer)Fixture("Source");
        MyContainer.SharedServices = (IClientEntityServices)Fixture("Services");
        MyContainer.MyContainerHandler = (IMyContainerHandler)Fixture("Registry"); host.SetActive(true);
        var init = MyContainer.Init(source, (IEntityLoadHandler)Fixture("Loader", MyContainer, source));
        while (init.MoveNext()) yield return init.Current;
        var camera = new GameObject("Native particle render").AddComponent<Camera>();
        camera.transform.position = new Vector3(0, 1, -10); camera.orthographic = true; camera.orthographicSize = 3;
        camera.clearFlags = CameraClearFlags.SolidColor; camera.backgroundColor = Color.black;
        var target = new RenderTexture(256, 256, 24); target.Create(); camera.targetTexture = target;
        foreach (var key in new[] { "FeiLe_appear", "npc_appear", "FeiLe_disappear", "npc_disappear" })
        {
            var entity = Create(8402);
            var select = new StoryPlayableSelect { Type = EStoryPlayableSelectType.PreDefine, PreDefineKey = key };
            var prefab = select.Load(proxy);
            Require(prefab.GetComponentsInChildren<Transform>(true).All(t => t.GetComponents<Component>().All(c => c)), "Complete native components: " + key);
            var playable = proxy.PlayPlayable(prefab, entity.gameObject, entity.gameObject);
            Require(playable && playable.myStatus != MyPlayable.PlayableStatus.Stop, "Native sequence started: " + key);
            bool stopped = false; playable.OnStop += value => stopped = true;
            bool captured = false;
            float start = Time.time;
            while (!stopped && Time.time - start < 4)
            {
                yield return null;
                if (!captured && Time.time - start > .1f)
                {
                    camera.Render();
                    foreach (var renderer in playable.GetComponentsInChildren<Renderer>(true))
                    if (renderer.enabled)
                    foreach (var material in renderer.sharedMaterials)
                        Require(material && material.shader && material.shader.isSupported && material.shader.name != "Hidden/InternalErrorShader", "Native effect materials: " + key + " / " + material + " / " + material?.shader + " / " + material?.shader?.isSupported);
                    if (!captured)
                    {
                        var previous = RenderTexture.active; RenderTexture.active = target;
                        var image = new Texture2D(256, 256, TextureFormat.RGB24, false);
                        image.ReadPixels(new Rect(0, 0, 256, 256), 0, 0); image.Apply(); RenderTexture.active = previous;
                        if (image.GetPixels32().Count(p => p.r > 10 || p.g > 10 || p.b > 10) > 10)
                        {
                            File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), "island-npc-" + key + ".png"), image.EncodeToPNG());
                            captured = true;
                        }
                        Destroy(image);
                    }
                }
            }
            Require(captured && stopped && Time.time - start < 3, "Native sequence completion: " + key);
            select.UnLoad(); MyContainer.MyClientStoryNPCEntityHandler.RemoveClientEntity(8402, null); yield return null;
        }
        var first = Create(8402); var second = Create(8417);
        var remove = new StoryEntityPlayRemovePlayableHandler { StoryHandleProxy = proxy, MapRootManagerProxy = this };
        var task = remove.Play(false, new List<MyEntity> { first, second }, new List<StoryPlayableSelect> {
            new StoryPlayableSelect { Type = EStoryPlayableSelectType.PreDefine, PreDefineKey = "FeiLe_disappear" },
            new StoryPlayableSelect { Type = EStoryPlayableSelectType.PreDefine, PreDefineKey = "npc_disappear" } }, CancellationToken.None);
        Require(!task.GetAwaiter().IsCompleted && first && second, "Removal waits for both original native sequences");
        float deadline = Time.realtimeSinceStartup + 4;
        while (!task.GetAwaiter().IsCompleted && Time.realtimeSinceStartup < deadline) yield return null;
        Require(task.GetAwaiter().IsCompleted, "Parallel native removal completed"); task.GetAwaiter().GetResult(); yield return null;
        Require(!first && !second && MyContainer.MyClientStoryNPCEntityHandler.ClientEntities.Count == 0, "Original handler removed both source NPCs");
        first = Create(8402); int before = sounds.Count;
        task = remove.Play(true, new List<MyEntity> { first }, new List<StoryPlayableSelect> {
            new StoryPlayableSelect { Type = EStoryPlayableSelectType.PreDefine, PreDefineKey = "FeiLe_disappear" } }, CancellationToken.None);
        Require(task.GetAwaiter().IsCompleted && sounds.Count == before, "Skipping removes without playing native sound/sequence");
        task.GetAwaiter().GetResult(); yield return null; Require(!first, "Skipped NPC removed");
        Require(sounds.Count >= 6, "Original sound events dispatched from native sequences");
        Debug.Log("Verified four complete current native sequences, materials, sound event routing, parallel removal wait, exclusive container cleanup and skip.");
        camera.targetTexture = null; target.Release(); Destroy(target); Destroy(camera.gameObject);
        Destroy(host); yield return null; scope.Dispose();
    }
}
