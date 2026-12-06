using System;
using UnityEngine;
using Zjcs.Official.ProfessionUI;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Offline.Progression;

namespace Zjcs.Offline.World.MapTracking
{
    // Reuse the formal local player-info and portrait modules for the source
    // PlayerIconMe inside the direction arrow, including its native request pose.
    public sealed class MapTrackingPlayerPresentation : IDisposable
    {
        readonly OfflinePartnerActorUiRuntime actors;
        readonly OfflineProfessionPortraitSession portraits;
        readonly OfflineProfessionSceneTextureResources textures;
        readonly AppearanceAssetManager materials;
        readonly CharacterPartEntryProvider partsPool;
        readonly IProfessionAppearanceTextureBindings previousTextures;
        readonly IProfessionAppearanceTextureBindings currentTextures;
        readonly GAction lowMemory = new GAction();
        public MapTrackingPlayerPresentation(OfflineMainlineProgressSession profile, OfflineCharacterProgressionService growth,
            string cacheRoot, MapTrackingUiResources ui, Func<bool> usePool, Action openPlayer)
        {
            previousTextures = ProfessionAppearanceTextureBindings.Current;
            try
            {
                profile.EnsureLocalActorIdentities();
                var resources = ProfessionNativePortraitStudioResources.LoadDefault();
                var weapons = Resources.Load<ProfessionNativeSceneWeaponCatalog>("ProfessionUI/scene-weapon-sources");
                var tables = ProfessionAppearanceTables.Load(Resources.Load<TextAsset>("Combat/SceneAppearance/appearance-tables").text);
                var rules = Resources.Load<AppearanceAnimNameCombineRule>("Combat/SceneAppearance/AppearanceAnimNameCombineRule");
                var defaults = new ProfessionAppearanceSkinDefaults(tables, Resources.Load<TextAsset>("Combat/SceneAppearance/skin-defaults").text,
                    message => Debug.LogError(message));
                textures = new OfflineProfessionSceneTextureResources(resources.Characters);
                materials = new AppearanceAssetManager(weapons.Textures.ManagerConfig, lowMemory.Subscribe);
                var weaponMaterials = new OfflineProfessionWeaponTextureResources(resources.AppearanceConfig, materials, weapons.Textures);
                var partImages = ScriptableObject.CreateInstance<OfflineProfessionImageCatalog>();
                partImages.Entries = Array.Empty<OfflineProfessionImageCatalog.Entry>();
                var parts = new OfflineProfessionAppearancePartBindings(resources.AppearanceConfig, tables.SpineSkinInfoParser, partImages);
                UnityEngine.Object.Destroy(partImages);
                partsPool = new CharacterPartEntryProvider(new OfflineProfessionScenePartPoolBindings(weapons, weaponMaterials, parts, usePool));
                var appearance = new OfflineProfessionAppearanceBindings(profile.Save.Player.CharacterProperties.LocalActorIdentities.PlayerId,
                    () => growth.Player, id => growth.Catalog.ItemType(id), tables, resources.AppearanceConfig, rules, defaults);
                actors = new OfflinePartnerActorUiRuntime(profile, growth, OfficialPartnerAssetCatalog.LoadDefault(),
                    ui.Images, ui.Text, null, openPlayer, parts);
                currentTextures = new OfflineProfessionBattleSceneTextures(resources.Characters, textures, weapons.Textures, weaponMaterials);
                ProfessionAppearanceTextureBindings.Current = currentTextures;
                portraits = new OfflineProfessionPortraitSession(cacheRoot, resources, appearance, tables, materials, partsPool, parts, lowMemory);
                Application.lowMemory += LowMemory;
            }
            catch { Dispose(); throw; }
        }
        void LowMemory() => lowMemory.Invoke();
        public void Bind(GameObject root)
        {
            actors.BindTree(root);
            foreach (var portrait in root.GetComponentsInChildren<CharacterPortraitBase>(true)) portrait.Bind(portraits.Manager);
        }
        public void Tick() => portraits.Update();
        public void Dispose()
        {
            Application.lowMemory -= LowMemory;
            portraits?.Dispose(); partsPool?.Dispose(); actors?.Dispose();
            if (ReferenceEquals(ProfessionAppearanceTextureBindings.Current, currentTextures))
                ProfessionAppearanceTextureBindings.Current = previousTextures;
            materials?.Dispose(); textures?.Dispose();
        }
    }
}
