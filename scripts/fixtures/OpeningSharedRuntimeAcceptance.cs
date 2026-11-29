using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Zjcs.Presentation.Combat;
using Zjcs.Presentation.Opening;
using Zjcs.Official.BattleRoundUI;
using Zjcs.Combat.Official;

public static class OpeningSharedRuntimeAcceptance
{
    private const string Active = "OpeningSharedValidation.Active";
    public static void Run()
    {
        SessionState.SetBool(Active, true);
        SessionState.SetInt(Active + ".Result", 1);
        EditorApplication.playModeStateChanged += Changed;
        EditorApplication.isPlaying = true;
    }
    [InitializeOnLoadMethod]
    private static void Restore()
    {
        if (SessionState.GetBool(Active, false)) EditorApplication.playModeStateChanged += Changed;
    }
    private static void Changed(PlayModeStateChange state)
    {
        if (!SessionState.GetBool(Active, false)) return;
        if (state == PlayModeStateChange.EnteredPlayMode)
            new GameObject("Opening shared runtime validation").AddComponent<OpeningSharedRuntimeRunner>();
        if (state == PlayModeStateChange.EnteredEditMode)
        {
            SessionState.SetBool(Active, false);
            EditorApplication.Exit(SessionState.GetInt(Active + ".Result", 1));
        }
    }
    internal static void Finish(Exception error)
    {
        string folder = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        File.WriteAllText(Path.Combine(folder, "opening-shared-result.json"), JsonUtility.ToJson(new Result {
            passed = error == null, error = error?.ToString() ?? "" }));
        if (error != null) Debug.LogException(error);
        SessionState.SetInt(Active + ".Result", error == null ? 0 : 1);
        EditorApplication.isPlaying = false;
    }
    [Serializable] private sealed class Result { public bool passed; public string error; }
}

public sealed class OpeningSharedRuntimeRunner : MonoBehaviour
{
    private OpeningUiView ui;
    private OpeningBattlefield field;
    private OpeningFightPlayback playback;
    private string output;
    private string runtimeError;
    private void ObserveLog(string message, string trace, LogType type)
    {
        if (runtimeError == null && (type == LogType.Error || type == LogType.Exception || type == LogType.Assert))
            runtimeError = message + "\n" + trace;
    }
    private IEnumerator Start()
    {
        output = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        Exception failure = null;
        Application.logMessageReceived += ObserveLog;
        var stack = new Stack<IEnumerator>(); stack.Push(Check());
        while (stack.Count > 0)
        {
            if (runtimeError != null) { failure = new InvalidOperationException(runtimeError); break; }
            object value = null; bool more = false;
            try { more = stack.Peek().MoveNext(); if (more) value = stack.Peek().Current; }
            catch (Exception error) { failure = error; break; }
            if (!more) { (stack.Pop() as IDisposable)?.Dispose(); continue; }
            if (value is IEnumerator nested) stack.Push(nested); else yield return value;
        }
        playback?.Dispose(); field?.Dispose(); ui?.Dispose();
        Application.logMessageReceived -= ObserveLog;
        OpeningSharedRuntimeAcceptance.Finish(failure);
    }
    private IEnumerator Check()
    {
        var assets = OpeningAssets.LoadDefault();
        ui = new OpeningUiView(assets.Ui, OfficialBattleHudCatalog.LoadDefault().Font, null, 60);
        field = OpeningBattlefield.Load(transform, Debug.Log);
        Require(field.BatchCount == 142 && field.ParticleCount == 23, "Official opening environment changed.");
        playback = new OpeningFightPlayback(assets, ui, OfficialBattleModelCatalog.LoadDefault(),
            field.UnitRoot, field, () => true, Debug.Log);
        yield return playback.Prepare();
        var rules = OfficialCombatAssetCatalog.LoadDefault().Load();
        Require(rules.ReadRecordedSkill(15300, -1, 0).HitGraphEntities.Count == 0,
            "The presentation-only recorded skill acquired a synthetic hit graph.");
        bool strict = false;
        try { rules.CreateSkill(15300, -1, 0, 1, 1, 1, null); }
        catch (InvalidOperationException) { strict = true; }
        Require(strict, "Recorded playback weakened the live simulation graph check.");
        var native = playback.NativePlayback;
        Require(native.UnitCount == 18 && playback.TimelineItems == 18, "Original roster/timeline is incomplete.");
        var timeline = FindObjectOfType<OfficialBattleSceneTimelineView>();
        Require(timeline && timeline.Driver.FindData(1017).NextTime == 336.6621724436966
            && timeline.transform.Find("Slot/GameRoundCharacterItem_1017"), "The shared native queue lost original precision/cards.");
        // Exercise live checkpoint scheduling through the same projection, then restore the untouched record queue.
        var recorded = new List<BattleRoundData>();
        var live = new FightBattleCheckpoint();
        live.Units.AddRange(native.State.Units);
        foreach (var data in timeline.Driver.DataList)
        {
            recorded.Add(new BattleRoundData { EntityId = data.EntityId, PreTime = data.PreTime,
                NextTime = data.NextTime, Interval = data.Interval });
            live.Timeline.Entries.Add(new FightTurnEntry { Id = data.EntityId, Next = (long)data.NextTime });
        }
        live.Timeline.Acting = 1017; live.Timeline.Current = 17;
        timeline.Refresh(live, _ => null, _ => null, false, null);
        Require(timeline.Driver.FindData(1017).NextTime == 17
            && live.Timeline.Entries.Find(entry => entry.Id == 1017).Next == 336,
            "Live timeline no longer preserves the scheduled queue/current actor projection.");
        timeline.RefreshRecorded(native.State, recorded, 0, _ => null, _ => null, false);
        var sword = native.UnitTransform(1017); var staff = native.UnitTransform(1018);
        Require(sword && staff && sword.GetComponentInChildren<MeshRenderer>(true)
            && staff.GetComponentInChildren<MeshRenderer>(true), "Shared native NPC meshes are unavailable.");
        var catalog = OfficialBattleModelCatalog.LoadDefault();
        foreach (int id in new[] {1017, 1018})
        {
            var state = native.State.Units.Find(unit => unit.Id == id);
            var expected = catalog.Find(catalog.ResolveModelKey(state));
            var skeleton = native.UnitTransform(id).GetComponentInChildren<Spine.Unity.SkeletonMecanim>(true);
            Require(skeleton && skeleton.skeletonDataAsset == OfficialBattleNpcMecanimCatalog.Load().Find(state.NpcClassId).Skeleton,
                "The NPC did not use the formal battle catalog/model binding: " + id);
        }
        foreach (int id in new[] {1017, 1018})
        {
            var skeleton = native.UnitTransform(id).GetComponentInChildren<Spine.Unity.SkeletonMecanim>(true);
            var filter = skeleton.GetComponent<MeshFilter>();
            var renderer = skeleton.GetComponent<MeshRenderer>();
            Debug.Log("OPENING_MODEL " + id + " position=" + skeleton.transform.position + " scale=" + skeleton.transform.lossyScale
                + " vertices=" + (filter.sharedMesh ? filter.sharedMesh.vertexCount : -1) + " bounds=" + renderer.bounds
                + " shader=" + (renderer.sharedMaterial ? renderer.sharedMaterial.shader.name : "missing") + " mode=" + skeleton.UpdateMode);
            Require(filter.sharedMesh && filter.sharedMesh.vertexCount > 0 && renderer.enabled, "Shared NPC mesh is empty: " + id);
        }
        yield return Capture("prepared");
        var startSword = sword.position; var startStaff = staff.position;
        float swordDistance = 0, staffDistance = 0;
        var swordAnimations = new HashSet<string>(); var staffAnimations = new HashSet<string>();
        sword.GetComponentInChildren<Spine.Unity.SkeletonMecanim>(true).Translator.OnClipApplied +=
            (animation, layer, weight, time, previous, backwards) => swordAnimations.Add(animation.Name);
        staff.GetComponentInChildren<Spine.Unity.SkeletonMecanim>(true).Translator.OnClipApplied +=
            (animation, layer, weight, time, previous, backwards) => staffAnimations.Add(animation.Name);
        var sequence = playback.Play();
        var states = new Stack<IEnumerator>(); states.Push(sequence);
        float deadline = Time.realtimeSinceStartup + 400;
        int captureSkill = 0, captureDamage = 0, captureMove = 0;
        while (states.Count > 0)
        {
            Require(Time.realtimeSinceStartup < deadline, "Official opening playback timed out.");
            var item = states.Peek();
            if (!item.MoveNext()) { states.Pop(); continue; }
            if (item.Current is IEnumerator nested) { states.Push(nested); continue; }
            if (sword) swordDistance = Mathf.Max(swordDistance, Vector3.Distance(sword.position, startSword));
            if (staff) staffDistance = Mathf.Max(staffDistance, Vector3.Distance(staff.position, startStaff));
            if (captureSkill == 0 && native.SkillsStarted > 0 && native.NativePlayablesStarted > 0)
            { captureSkill++; yield return Capture("native-skill"); }
            if (captureDamage == 0 && native.DamagesStarted > 5)
            { captureDamage++; yield return Capture("native-damage"); }
            if (captureMove == 0 && native.MovementsStarted > 0 && (swordDistance > .2f || staffDistance > .2f))
            { captureMove++; yield return Capture("native-movement"); }
            yield return item.Current;
        }
        Require(playback.Finished && native.SkillsStarted > 0 && native.HitsStarted > 0
            && native.DamagesStarted > 0 && native.NativePlayablesStarted > 0, "Native record playback is incomplete.");
        Require(native.SoundEvents > 0 && native.SoundPlaybacksStarted > 0, "Native skill audio events did not start local playback.");
        Debug.Log("OPENING_ANIMATIONS sword=" + string.Join(",", swordAnimations) + " staff=" + string.Join(",", staffAnimations));
        Require(swordAnimations.Count >= 3 && staffAnimations.Count >= 3, "Shared NPC Mecanim graphs did not animate the actual skeletons: sword=" + string.Join(",", swordAnimations) + "; staff=" + string.Join(",", staffAnimations));
        Require(new List<string>(swordAnimations).Exists(name => name.Contains("/skill_"))
            && new List<string>(staffAnimations).Exists(name => name.Contains("/skill_")),
            "Native skill overrides did not reach both original NPC skeletons.");
        Require(swordDistance > 2 && staffDistance > 2, "Original NPC movement was not rendered.");
        foreach (int id in new[] {11190,11530,11820,10660,11250,11000,10890,11130,10920})
            Require(native.PlayedSkillClasses.Contains(id), "Original NPC skill was not replayed: " + id);
        yield return Capture("finished");
        // The final scene remains available to AfterFight until the owner leaves it.
        Require(playback.NativePlayback == native, "Playback disposed the scene before LeaveFight.");
        playback.Dispose();
        yield return null;
        // Open a second independent scene and feed only its own original skip button.
        playback = new OpeningFightPlayback(assets, ui, OfficialBattleModelCatalog.LoadDefault(),
            field.UnitRoot, field, () => true, Debug.Log);
        yield return playback.Prepare();
        var events = new GameObject("Validation pointer", typeof(EventSystem)).GetComponent<EventSystem>();
        bool clicked = false;
        sequence = playback.Play(); states.Push(sequence);
        deadline = Time.realtimeSinceStartup + 60;
        while (states.Count > 0)
        {
            Require(Time.realtimeSinceStartup < deadline, "Recorded skip did not complete.");
            var item = states.Peek();
            if (!item.MoveNext()) { states.Pop(); continue; }
            if (item.Current is IEnumerator nested) { states.Push(nested); continue; }
            foreach (var button in ui.Root.GetComponentsInChildren<Button>())
                if (!clicked && button.name == "SkipBtn" && button.IsInteractable())
                {
                    var pointer = new PointerEventData(events) { button = PointerEventData.InputButton.Left };
                    ExecuteEvents.Execute(button.gameObject, pointer, ExecuteEvents.pointerDownHandler);
                    ExecuteEvents.Execute(button.gameObject, pointer, ExecuteEvents.pointerUpHandler);
                    ExecuteEvents.Execute(button.gameObject, pointer, ExecuteEvents.pointerClickHandler);
                    clicked = true;
                }
            yield return item.Current;
        }
        Require(clicked && playback.SkipRequested && playback.Finished, "Original skip button did not finish replay.");
        Debug.Log("OPENING_SHARED_RUNTIME_PASSED skills=" + native.SkillsStarted + " hits=" + native.HitsStarted
            + " damages=" + native.DamagesStarted + " moves=" + native.MovementsStarted + " skip-pointer=passed");
    }
    private IEnumerator Capture(string name)
    {
        yield return null;
        var camera = field.StageCamera;
        var canvas = ui.Root.GetComponentInParent<Canvas>();
        var previousTarget = camera.targetTexture;
        int previousMask = camera.cullingMask;
        var previousMode = canvas.renderMode; var previousCamera = canvas.worldCamera;
        var target = new RenderTexture(450, 800, 24);
        var pixels = new Texture2D(450, 800, TextureFormat.RGBA32, false);
        var previousActive = RenderTexture.active;
        var uiTarget = new RenderTexture(450, 800, 24);
        var uiPixels = new Texture2D(450, 800, TextureFormat.RGBA32, false);
        var layers = new Dictionary<GameObject, int>();
        var uiCameraObject = new GameObject("Validation UI capture camera", typeof(Camera));
        var uiCamera = uiCameraObject.GetComponent<Camera>();
        uiCamera.enabled = false;
        try
        {
            camera.targetTexture = target;
            foreach (var node in ui.Root.GetComponentsInChildren<Transform>(true)) camera.cullingMask |= 1 << node.gameObject.layer;
            canvas.renderMode = RenderMode.ScreenSpaceCamera; canvas.worldCamera = camera;
            canvas.planeDistance = 10;
            Canvas.ForceUpdateCanvases();
            yield return null;
            Canvas.ForceUpdateCanvases();
            // Batch rendering does not composite overlay canvases into Camera.Render.
            // Keep the actual laid-out geometry and render it as a separate camera pass.
            foreach (var node in ui.Root.GetComponentsInChildren<Transform>(true))
            { layers.Add(node.gameObject, node.gameObject.layer); node.gameObject.layer = 31; }
            canvas.renderMode = RenderMode.WorldSpace;
            uiCamera.CopyFrom(camera); uiCamera.enabled = false;
            uiCamera.transform.SetPositionAndRotation(camera.transform.position, camera.transform.rotation);
            uiCamera.clearFlags = CameraClearFlags.Depth; uiCamera.cullingMask = 1 << 31;
            canvas.worldCamera = uiCamera;
            camera.cullingMask &= ~(1 << 31);
            Canvas.ForceUpdateCanvases();
            var timeline = FindObjectOfType<OfficialBattleSceneTimelineView>();
            var roundUi = ui.Root.GetComponentInChildren<GameRoundUI>();
            timeline.Scene.SetAttachUI(roundUi.IconBack, camera);
            Canvas.ForceUpdateCanvases();
            camera.Render();
            RenderTexture.active = target;
            pixels.ReadPixels(new Rect(0, 0, 450, 800), 0, 0); pixels.Apply();
            // Render actual UI geometry to transparent pixels; URP Camera.Render
            // does not include camera stacks or overlay canvases in batch mode.
            uiCamera.targetTexture = uiTarget; uiCamera.clearFlags = CameraClearFlags.SolidColor;
            uiCamera.backgroundColor = Color.clear; uiCamera.Render();
            RenderTexture.active = uiTarget;
            uiPixels.ReadPixels(new Rect(0, 0, 450, 800), 0, 0); uiPixels.Apply();
            var worldColors = pixels.GetPixels(); var uiColors = uiPixels.GetPixels();
            for (int index = 0; index < worldColors.Length; index++)
                worldColors[index] = uiColors[index] + worldColors[index] * (1f - uiColors[index].a);
            pixels.SetPixels(worldColors); pixels.Apply();
            if (name == "native-skill" || name == "native-damage")
                foreach (int id in new[] {1017, 1018})
                {
                    var skeleton = playback.NativePlayback.UnitTransform(id).GetComponentInChildren<Spine.Unity.SkeletonMecanim>(true);
                    var animator = skeleton.GetComponent<Animator>();
                    var clips = new List<AnimatorClipInfo>(); animator.GetCurrentAnimatorClipInfo(0, clips);
                    Debug.Log("OPENING_ANIMATOR " + name + " " + id + " mode=" + skeleton.UpdateMode
                        + " visible=" + skeleton.GetComponent<MeshRenderer>().isVisible + " state=" + animator.GetCurrentAnimatorStateInfo(0).shortNameHash
                        + " clips=" + string.Join(",", clips.ConvertAll(clip => clip.clip.name)));
                }
            File.WriteAllBytes(Path.Combine(output, "opening-shared-" + name + ".png"), pixels.EncodeToPNG());
        }
        finally
        {
            foreach (var pair in layers) if (pair.Key) pair.Key.layer = pair.Value;
            Destroy(uiCameraObject);
            camera.targetTexture = previousTarget; camera.cullingMask = previousMask;
            canvas.renderMode = previousMode; canvas.worldCamera = previousCamera;
            var timeline = FindObjectOfType<OfficialBattleSceneTimelineView>();
            var roundUi = ui.Root.GetComponentInChildren<GameRoundUI>();
            if (timeline && roundUi) timeline.Scene.SetAttachUI(roundUi.IconBack, camera);
            RenderTexture.active = previousActive;
            target.Release(); Destroy(target); Destroy(pixels);
            uiTarget.Release(); Destroy(uiTarget); Destroy(uiPixels);
        }
    }
    private static void Require(bool value, string message) { if (!value) throw new InvalidOperationException(message); }
}
