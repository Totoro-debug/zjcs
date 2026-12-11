using System;
using Zjcs.Offline.HomeUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Official.Partners;

namespace Zjcs.Offline.HomeHudUI
{
    // Construct the actual qualification ports over each transaction candidate.
    // Furniture keeps its existing ledger; the delegate operation only reads it.
    public sealed class OfflineHomeDelegateTaskEligibility
    {
        readonly OfficialCurrentHomeRuleAssetCatalog configuration;
        readonly PartnerConditionRules partners;
        readonly Func<int, bool> ownsFurniture;
        readonly OfflineHomeDelegateTaskWorldData world;
        readonly OfflineHomeDelegateTaskMaterialSources materials;

        public OfflineHomeDelegateTaskEligibility(OfficialCurrentHomeRuleAssetCatalog configuration,
            OfficialPartnerCatalog partners, Func<int, bool> ownsFurniture,
            OfflineHomeDelegateTaskWorldData world, OfflineHomeDelegateTaskMaterialSources materials)
        {
            this.configuration = configuration ? configuration : throw new ArgumentNullException(nameof(configuration));
            if (partners == null) throw new ArgumentNullException(nameof(partners));
            if (string.IsNullOrEmpty(partners.Manifest)) throw new ArgumentException("Bind the fixed original partner rules.");
            this.partners = partners.Conditions;
            this.ownsFurniture = ownsFurniture ?? throw new ArgumentNullException(nameof(ownsFurniture));
            this.world = world ?? throw new ArgumentNullException(nameof(world));
            this.materials = materials ?? throw new ArgumentNullException(nameof(materials));
            if (!configuration.configuration) throw new ArgumentException("Original home rule data is not bound.");
            materials.VerifyHomeRules(configuration.configuration.text);
        }

        public OfflineHomeDelegateTaskConditionContext For(OfflineMainlineSave save)
        {
            if (save == null) throw new ArgumentNullException(nameof(save));
            var player = new OfflineHomeConditionPlayer(configuration, () => save, ownsFurniture);
            var limits = new OfflineHomeFunctionLimits(configuration, partners, () => player, OfflineOpeningPolicy.Evaluate);
            return world.CreateContext(save, _ => player.BaseLevel,
                id => materials.CanGet(id, save, map => limits.IsLimited(materials.MapFunctionType, map)));
        }
    }
}
