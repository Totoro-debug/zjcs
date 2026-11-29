using System;
using System.IO;
using UnityEditor;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;

public static class InitialCharacterProfileValidation
{
    public static void Run()
    {
        try
        {
            string work = Path.GetFullPath(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"));
            if (!Path.GetFullPath(UnityEngine.Application.dataPath).StartsWith(work + Path.DirectorySeparatorChar))
                throw new InvalidOperationException("Owned validation project required.");
            var slots = new ProfileSlotCatalog(Path.Combine(work, "initial-profile-" + Guid.NewGuid().ToString("N")));
            string slot = slots.CreateSlot();
            var profile = OfflineMainlineProgressSession.OpenCharacter(slots, slot);
            ProgressionResult created = profile.ApplyCharacterMutation(player =>
            {
                player.CharacterCreated = true;
                player.CharacterName = "初始剧情";
                player.Wardrobe.Profession = 0;
                player.InitialWeaponType = 0;
            }, "initial-profile:create");
            Require(created.IsApplied, "Unpromoted character commits before the weapon choice: " + created.Message);
            profile = OfflineMainlineProgressSession.OpenCharacter(slots, slot);
            Require(profile.Save.Player.CharacterCreated && profile.Save.Player.Wardrobe.Profession == 0
                && profile.Save.Player.InitialWeaponType == 0, "Reload preserves unpromoted pre-choice state");
            Require(profile.Save.Player.Skills.Skills.Count == 0, "No initial skill appears before its source reward");
            Require(profile.ApplyCharacterMutation(player => player.InitialWeaponType = 201, "initial-profile:weapon").IsApplied,
                "Original weapon choice commits independently of profession promotion");
            profile = OfflineMainlineProgressSession.OpenCharacter(slots, slot);
            Require(profile.Save.Player.InitialWeaponType == 201 && profile.Save.Player.Wardrobe.Profession == 0,
                "Reload preserves the selected wand without promoting the player");
            ProgressionResult invalid = profile.ApplyCharacterMutation(player => player.Wardrobe.Profession = -1,
                "initial-profile:invalid-profession");
            Require(!invalid.IsApplied, "Negative profession remains invalid");
            profile = OfflineMainlineProgressSession.OpenCharacter(slots, slot);
            Require(profile.Save.Player.Wardrobe.Profession == 0, "Rejected mutation preserves the previous save");
            Require(profile.ApplyCharacterMutation(player => player.Wardrobe.Profession = 1, "initial-profile:existing-profession").IsApplied,
                "An existing promoted profile remains valid");
            profile = OfflineMainlineProgressSession.OpenCharacter(slots, slot);
            Require(profile.Save.Player.Wardrobe.Profession == 1 && profile.Save.Player.InitialWeaponType == 201,
                "Existing profession survives reload");
            UnityEngine.Debug.Log("INITIAL_CHARACTER_PROFILE_PASSED: unpromoted save/reload, independent weapon choice, invalid mutation rollback and existing profession.");
            EditorApplication.Exit(0);
        }
        catch (Exception error) { UnityEngine.Debug.LogException(error); EditorApplication.Exit(1); }
    }

    private static void Require(bool value, string message)
    { if (!value) throw new InvalidOperationException(message); }
}
