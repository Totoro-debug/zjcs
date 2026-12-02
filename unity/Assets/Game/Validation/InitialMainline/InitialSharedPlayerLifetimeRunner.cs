#if UNITY_EDITOR
using System;
using System.Collections;
using System.IO;
using System.Reflection;
using UnityEngine;
using Zjcs.Offline.CharacterCreation;
using Zjcs.Offline.NativeSpine;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Official.ProfessionUI;
using Zjcs.Presentation.Character;

public sealed partial class InitialMainlineHomeRunner
{
    private IEnumerator CheckSharedPlayerLifetime()
    {
        string saves = Path.Combine(work, "player-lifetime-" + Guid.NewGuid().ToString("N"));
        var creation = CharacterCreationOfflineService.OpenDefault(saves);
        string slot = creation.CreateSlot();
        var draft = creation.OpenDraft(slot); draft.name = "资源测试";
        Require(creation.TryCreateCharacter(slot, draft, out string error), error);
        var profile = OfflineMainlineProgressSession.OpenCharacter(new ProfileSlotCatalog(saves), slot);
        var data = OfficialCharacterAssetCatalog.LoadDefault().Load();
        var root = new GameObject("Native player lifetime validation");
        var resources = new OfflineProfessionBattlePlayerResources();
        var player = resources.CreateHome(root.transform, 10001, () => { profile.Reload(); return profile.Save.Player; }, item => data.ItemType(item));
        yield return null;
        var storage = Resources.Load<UnityEngine.Object>("Home/NativeStorageAssets");
        var catalog = (NativeSpineAppearanceCatalog)storage.GetType().GetProperty("WeaponAppearance").GetValue(storage);
        var manager = new AppearanceAssetManager(Resources.Load<AppearanceAssetManagerConfig>("Partners/appearance-asset-manager-config"), _ => new EmptyLease());
        var provider = new NativeSpineAppearanceBindings(catalog, manager);
        Require(creation.TrySetInitialWeapon(slot, 201, out error), error);
        player.RefreshAppearance();
        yield return null;
        Require(provider.OpenTextureHandles > 0, "The live native player borrows the newly selected weapon texture from the Home catalog.");
        player.Dispose(); resources.Dispose();
        for (int frame = 0; frame < 10; frame++) yield return null;
        Require(provider.OpenAssetHandles == 0 && provider.OpenTextureHandles == 0,
            "The shared player manager stays alive until deferred native weapon destruction returns its borrowed texture requests.");
        provider.Dispose(); manager.Dispose(); UnityEngine.Object.Destroy(root);
        Debug.Log("INITIAL_SHARED_PLAYER_RELEASE_PASSED: live native weapon selection borrows Home textures and returns every request before provider disposal.");
    }
    private sealed class EmptyLease : IDisposable { public void Dispose() { } }
}
#endif
