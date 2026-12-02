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
        bool closeOnly = Environment.GetEnvironmentVariable("ZJCS_INITIAL_HOME_CLOSE_ONLY") == "1";
        Require(closeOnly == persisted.IsGuideCompleted("FirstEnterMap"), "Resume a real completed entry only for the cold Home close check.");
        scenePointer = new NativePointer();
        home = HomeFeatureRuntime.BeginWithNativePointer("slot-1", saves, null, scenePointer, onOpenMainland: () => initialMapHandoff = true);
        if (!UnityEngine.Object.FindObjectOfType<AudioListener>()) home.Scene.Camera.gameObject.AddComponent<AudioListener>();
        Require(!home.Hud.CharacterPageOpen, "A cold reopened Home defaults to its Home scene.");
        if (Environment.GetEnvironmentVariable("ZJCS_INITIAL_MAINLAND_CHARACTER_PAGE") == "1") home.Hud.SelectTab(0, false);
        var runner = (HomeTutorialRunner)typeof(HomeFeatureRuntime).GetField("initialTutorialRunner", BindingFlags.Instance | BindingFlags.NonPublic).GetValue(home);
        if (!closeOnly) yield return CheckMainlandEntry(runner);
        else {
            yield return null; yield return null;
            yield return Capture(Environment.GetEnvironmentVariable("ZJCS_INITIAL_MAINLAND_CHARACTER_PAGE") == "1"
                ? "initial-cold-character.png" : "initial-cold-home.png");
        }
        object furnitureResources = NativeFurnitureResources(home);
        home.Close(); home = null;
        for (int frame = 0; frame < 10; frame++) yield return null;
        RequireFurnitureResourcesReleased(furnitureResources);
        persisted = new HomeTutorialRunner(Zjcs.Offline.Home.HomeTutorialCatalog.LoadInitialMainline(), new CompletedHost(), storyPath);
        Require(persisted.IsGuideCompleted("FirstEnterMap") && persisted.LocalStoryCount("FirstEnterMap") == 1,
            "The resumed native entry survives cold reopen exactly once.");
    }
}
#endif
