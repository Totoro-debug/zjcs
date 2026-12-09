using System;
using TMPro;
using UnityEngine;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Official.CookingDetailUI;
using Zjcs.Official.ItemDetailUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;

namespace Zjcs.Offline.CookingUI
{
    public sealed class OfflineCookingDetailViewContext
    {
        public ICookingDetailServices Services;
        public IItemDetailBindings Details;
        public IItemUseContentServices Use;
        public IProfessionImageResourceLoader Images;
        public TMP_FontAsset Font;
        public Func<string, string> Localize;
        public Action<GameObject> BindNativeTree;
    }
    // The window owner retains services and show/hide/layer management. This
    // scope injects the original detail controllers and every pooled child.
    public sealed class OfflineCookingDetailView : IDisposable
    {
        private GameObject root;
        private OfflineCookingDetailViewContext context;
        private OfflineInactiveUiFactory factory;
        private IDisposable windowBinding, stagingBinding;
        public void Bind(GameObject window, OfflineCookingDetailViewContext value)
        {
            if (context != null) throw new InvalidOperationException("Original cooking detail is already bound.");
            if (!window || window.activeInHierarchy || value == null || value.Services == null || value.Images == null
                || !value.Font || value.Localize == null || value.BindNativeTree == null)
                throw new ArgumentException("Bind complete original cooking details before activation.");
            root = window; context = value;
            try {
                factory = new OfflineInactiveUiFactory(window.transform, "Inactive original cooking detail injection", BindTree);
                windowBinding = Register(window); stagingBinding = Register(factory.Staging);
                BindTree(window);
            }
            catch { Release(); throw; }
        }
        private IDisposable Register(GameObject owner) => OfflineUiBindingModule.Register(owner.transform, new OfflineUiBindings {
            Localize = context.Localize, Font = () => context.Font, Images = _ => context.Images,
            Pool = (scope, prefab, parent, world) => factory.Create(prefab, parent, world)
        });
        private void BindTree(GameObject node)
        {
            if (node.activeInHierarchy) throw new InvalidOperationException("Inject original cooking detail controls while inactive.");
            context.BindNativeTree(node);
            foreach (var text in node.GetComponentsInChildren<TMP_Text>(true)) text.font = context.Font;
            foreach (var text in node.GetComponentsInChildren<WorldMultiLanguageText>(true)) {
                text.Localizer = context.Localize; text.FontProvider = () => context.Font;
            }
            foreach (var detail in node.GetComponentsInChildren<CookingUseDetailDialog>(true)) detail.Configure(context.Services);
            foreach (var detail in node.GetComponentsInChildren<CookingFormulaUseDetailDialog>(true)) detail.Configure(context.Services);
            foreach (var content in node.GetComponentsInChildren<CookingEffectInfoContentUI>(true)) content.Configure(context.Services);
            foreach (var effect in node.GetComponentsInChildren<CookingEffectInfoUIBase>(true)) effect.Configure(context.Services);
            foreach (var scope in node.GetComponentsInChildren<CookingBuffActivateForStageItem>(true)) scope.Configure(context.Services);
            foreach (var dialog in node.GetComponentsInChildren<CookingPropEffectFullDialog>(true)) dialog.Configure(context.Services);
            foreach (var item in node.GetComponentsInChildren<CookingPropEffectFullItem>(true)) item.Configure(context.Services);
            foreach (var detail in node.GetComponentsInChildren<ItemDetailDialog>(true))
                detail.Bind(context.Details ?? throw new InvalidOperationException("Bind the actual original cooking item detail owner."));
            foreach (var use in node.GetComponentsInChildren<ItemDetailDialogUseContent>(true))
                use.Bind(context.Use ?? throw new InvalidOperationException("Bind actual original formula/cooking use transactions."));
        }
        public void Dispose()
        {
            if (context == null) return;
            if (root && root.activeInHierarchy) throw new InvalidOperationException("Close original cooking details before releasing their binding scope.");
            Release();
        }
        private void Release()
        {
            windowBinding?.Dispose(); stagingBinding?.Dispose(); windowBinding = stagingBinding = null;
            factory?.Dispose(); factory = null; context = null; root = null;
        }
    }
}
