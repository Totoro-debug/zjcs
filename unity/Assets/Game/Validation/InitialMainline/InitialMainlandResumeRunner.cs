#if UNITY_EDITOR
using System;
using System.Collections;
using System.IO;
using System.Reflection;
using UnityEngine;
using Zjcs.Offline.State;
using Zjcs.Presentation.Home;

public sealed partial class InitialMainlineHomeRunner
{
    private IEnumerator CheckResumedMainland(string source)
    {
        string owned = Path.GetFullPath(work).TrimEnd(Path.DirectorySeparatorChar) + Path.DirectorySeparatorChar;
        source = Path.GetFullPath(source);
        Require(source.StartsWith(owned, StringComparison.OrdinalIgnoreCase) && Directory.Exists(source), "Resume only an isolated profile from this validation workspace.");
        string saves = Path.Combine(work, "mainland-resume-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(saves);
        foreach (string file in Directory.GetFiles(source, "*", SearchOption.AllDirectories))
        {
            string target = Path.Combine(saves, file.Substring(source.Length).TrimStart(Path.DirectorySeparatorChar));
            Directory.CreateDirectory(Path.GetDirectoryName(target)); File.Copy(file, target, false);
        }
        string storyPath = Path.Combine(new ProfileSlotCatalog(saves).GetSlotDirectory("slot-1"), "initial-mainline.json");
        var persisted = new HomeTutorialRunner(Zjcs.Offline.Home.HomeTutorialCatalog.LoadInitialMainline(), new CompletedHost(), storyPath);
        foreach (string story in new[] { "FirstStory", "RepaireFurniture2", "InitialWeapon", "FirstWearEquip", "FirstEquipSkill" })
            Require(persisted.IsGuideCompleted(story) && persisted.LocalStoryCount(story) == 1, "Resume real completed preparation: " + story);
        Require(!persisted.IsGuideCompleted("FirstEnterMap"), "The source profile has not skipped or completed the entry guide.");
        scenePointer = new NativePointer();
        home = HomeFeatureRuntime.BeginWithNativePointer("slot-1", saves, null, scenePointer, onOpenMainland: () => initialMapHandoff = true);
        if (!UnityEngine.Object.FindObjectOfType<AudioListener>()) home.Scene.Camera.gameObject.AddComponent<AudioListener>();
        var runner = (HomeTutorialRunner)typeof(HomeFeatureRuntime).GetField("initialTutorialRunner", BindingFlags.Instance | BindingFlags.NonPublic).GetValue(home);
        yield return CheckMainlandEntry(runner);
        home.Close(); home = null;
        persisted = new HomeTutorialRunner(Zjcs.Offline.Home.HomeTutorialCatalog.LoadInitialMainline(), new CompletedHost(), storyPath);
        Require(persisted.IsGuideCompleted("FirstEnterMap") && persisted.LocalStoryCount("FirstEnterMap") == 1,
            "The resumed native entry survives cold reopen exactly once.");
    }
}
#endif
