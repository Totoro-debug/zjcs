using System;
using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Official.ProfessionUI;

[InitializeOnLoad]
public static class NativeUiAnimationPoseValidation
{
    const string Active = "NativeUiAnimationPoseValidation.Active";
    static int checks, errors;
    [Serializable] sealed class Result { public bool passed; public int checks; public string error; }
    static NativeUiAnimationPoseValidation()
    {
        EditorApplication.playModeStateChanged += state => {
            if (state != PlayModeStateChange.EnteredPlayMode || !SessionState.GetBool(Active, false)) return;
            AudioListener.volume = 0;
            Application.logMessageReceived += OnLog;
            Exception failure = null;
            try { Check(); } catch (Exception error) { failure = error; }
            Application.logMessageReceived -= OnLog;
            if (failure == null && errors != 0) failure = new Exception("Unexpected Unity errors: " + errors);
            File.WriteAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), "native-ui-pose-result.json"),
                JsonUtility.ToJson(new Result { passed = failure == null, checks = checks, error = failure?.ToString() }, true));
            SessionState.SetBool(Active, false);
            if (failure != null) Debug.LogException(failure);
            EditorApplication.Exit(failure == null ? 0 : 1);
        };
    }
    static void OnLog(string message, string stack, LogType type)
    { if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert) errors++; }
    public static void Run()
    {
        string project = Environment.GetEnvironmentVariable("ZJCS_POSE_PROJECT");
        if (string.IsNullOrEmpty(project) || Path.GetFullPath(Application.dataPath) != Path.Combine(Path.GetFullPath(project), "Assets"))
            throw new InvalidOperationException("Use the independent project.");
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        SessionState.SetBool(Active, true); EditorApplication.EnterPlaymode();
    }
    static ProfessionNativeUiGraphic Graphic(string name) => new GameObject(name, typeof(RectTransform),
        typeof(CanvasRenderer), typeof(ProfessionNativeUiGraphic)).GetComponent<ProfessionNativeUiGraphic>();
    static void Check()
    {
        Partner(); Player("male"); Player("female"); Weapon();
    }
    static void Partner()
    {
        var asset = AssetDatabase.LoadAssetAtPath<PartnerNativeUiSkeletonAsset>(
            "Assets/Official/Partners/UI/DetailActors/ActorData/e213859aac02cf67.asset");
        Require(asset, "Use the installed original 8402 UI rig");
        var graphic = Graphic("partner"); var oldGraphic = Graphic("legacy-partner");
        using var pose = new PartnerNativeUiPose(asset, graphic, (p,b) => null, p => null);
        using var old = new LegacyPartnerNativeUiPose(asset, oldGraphic, (p,b) => null, p => null);
        var skeleton = pose.CreateSkeleton("default"); var baseline = old.CreateSkeleton("default");
        int starts = 0, oldStarts = 0, ends = 0, oldEnds = 0;
        pose.Start += _ => starts++; old.Start += _ => oldStarts++;
        pose.Complete += _ => ends++; old.Complete += _ => oldEnds++;
        foreach (var clip in new[] { "npc_8402/idle_01", "npc_8402/idle_02" }) {
            Require(pose.GetOrLoadAnimation(clip) != null, "Original NPC clip " + clip);
            pose.Play(skeleton, clip, true); old.Play(baseline, clip, true);
            CompareFrames(pose, skeleton, old, baseline, 180);
        }
        pose.Play("npc_8402/idle_02", false, .25f, true);
        old.Play("npc_8402/idle_02", false, .25f, true);
        CompareFrames(pose, skeleton, old, baseline, 600);
        pose.Play("npc_8402/idle_01", false, .25f, true); old.Play("npc_8402/idle_01", false, .25f, true);
        pose.Apply(skeleton, .01f); old.Apply(baseline, .01f);
        pose.Play("npc_8402/idle_02", true, .25f, false); old.Play("npc_8402/idle_02", true, .25f, false);
        CompareFrames(pose, skeleton, old, baseline, 120);
        Require(starts == oldStarts && ends == oldEnds && ends > 0, "NPC start/completion/resume events match legacy");
        Require(pose.PhysicsTime == old.PhysicsTime, "NPC physical clocks match legacy");
        pose.ClearTrack(0); old.ClearTrack(0); CompareFrames(pose, skeleton, old, baseline, 10);
        UnityEngine.Object.DestroyImmediate(graphic.gameObject); UnityEngine.Object.DestroyImmediate(oldGraphic.gameObject);
    }
    static void CompareFrames(PartnerNativeUiPose pose, ProfessionNativeAppearanceSkeleton skeleton,
        LegacyPartnerNativeUiPose old, ProfessionNativeAppearanceSkeleton baseline, int frames)
    {
        for (int frame = 0; frame < frames; frame++) {
            float dt = frame % 13 == 0 ? 0 : 1f / 60;
            pose.Apply(skeleton, dt); old.Apply(baseline, dt); Compare(skeleton, baseline, "NPC frame " + frame, ((PartnerNativeUiSkeletonAsset)pose.Asset).Data.BoneCount);
        }
    }
    static void Player(string sex)
    {
        var asset = ProfessionNativeSceneCharacterAsset.LoadResource(sex);
        Require(asset, "Verified current player rig " + sex);
        var graphic = Graphic(sex);
        using var pose = new NativeUiAnimationPose(asset, graphic, (p,b) => null, p => null);
        var old = new ProfessionNativeUiCharacterPose(asset, (p,b) => null, p => null);
        var skeleton = pose.CreateSkeleton("default"); var baseline = old.CreateSkeleton("default");
        for (int frame = 0; frame < 10; frame++) {
            pose.Apply(skeleton, 1f / 60); old.Apply(baseline, 1f / 60); Compare(skeleton, baseline, sex + " unanimated", asset.Data.BoneCount);
        }
        foreach (var clip in new[] { "100/show_01", "200/show_01" }) {
            Require(pose.GetOrLoadAnimation(clip) != null, "Original player preview clip " + clip);
            pose.Play(skeleton, clip, true); old.Play(baseline, clip, true);
            for (int frame = 0; frame < 240; frame++) {
                float dt = frame % 13 == 0 ? 0 : 1f / 60;
                pose.Apply(skeleton, dt); old.Apply(baseline, dt); Compare(skeleton, baseline, sex + " " + clip + " " + frame, asset.Data.BoneCount);
            }
        }
        UnityEngine.Object.DestroyImmediate(graphic.gameObject);
    }
    static void Weapon()
    {
        var asset=AssetDatabase.LoadAssetAtPath<ProfessionNativeSkeletonAsset>(
            "Assets/Official/ProfessionUI/WeaponResources/primary-weapon-skeleton.asset");
        Require(asset&&!string.IsNullOrEmpty(asset.SourceManifest),"Verified fixed-source shared weapon model");
        var graphic=Graphic("native-ui-weapon");
        using var pose=new NativeUiAnimationPose(asset,graphic,(p,b)=>null,p=>null);
        var skeleton=pose.CreateSkeleton("pWeapon_100_G_007");
        var baseline=new ProfessionNativeAppearanceSkeleton(asset.Data);
        baseline.SetSkin(baseline.Data.FindSkin("pWeapon_100_G_007"));baseline.SetToSetupPose();baseline.UpdateCache();
        var old=new ProfessionNativeSceneWeaponPlayback();
        foreach(var clip in new[]{"100/100_loop","200/200_loop"}) {
            pose.Play(skeleton,clip,true);pose.Apply(skeleton,0);old.Play(baseline,clip,true);
            for(int frame=0;frame<240;frame++) {
                float dt=frame%13==0?0:1f/60;
                pose.Apply(skeleton,dt);old.Advance(dt);Compare(skeleton,baseline,"Weapon "+clip+" "+frame,asset.Data.BoneCount);
            }
            Require(Math.Abs(pose.PhysicsTime-old.PhysicsTime)<.00001f,"UI weapon retains the formal physical clock");
        }
        UnityEngine.Object.DestroyImmediate(graphic.gameObject);
    }
    static void Compare(ProfessionNativeAppearanceSkeleton a, ProfessionNativeAppearanceSkeleton b, string context, int bones)
    {
        for (int bone = 0; bone < bones; bone++) {
            if (a.Pose.IsActive(bone) != b.Pose.IsActive(bone)) throw new Exception(context + " activity " + bone);
            if (!a.Pose.IsActive(bone)) continue;
            var actual = a.Pose.World(bone); var expected = b.Pose.World(bone);
            for (int cell = 0; cell < 16; cell++)
                if (!float.IsFinite(actual[cell]) || Math.Abs(actual[cell] - expected[cell]) > .00001f)
                    throw new Exception(context + " bone " + bone + " cell " + cell + ": " + actual[cell] + " != " + expected[cell]);
        }
        checks++;
    }
    static void Require(bool value, string message) { if (!value) throw new Exception(message); checks++; }
}
