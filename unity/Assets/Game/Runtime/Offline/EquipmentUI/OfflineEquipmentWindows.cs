using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeHudUI;
using Zjcs.Offline.Equipment;
using Zjcs.Offline.HomeCurrencyUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.PartnersUI;
using Zjcs.Official.EquipmentUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Object = UnityEngine.Object;

namespace Zjcs.Offline.EquipmentUI
{
    public sealed class OfflineEquipmentWindowContext
    {
        public OfflineEquipmentNativeBindings Native;
        public OfflineCharacterProgressionService Progression;
        public OfflineEquipmentDetailData Data;
        public OfflineEquipmentPlayerState Player;
        public OfflineHomeCurrencyWindows Windows;
        public EquipmentIconAssets IconAssets;
        public IEquipmentNewItemMarks NewItems;
        public IProfessionImageResourceLoader Images;
        public Action Changed;
        public Action<AudioClip, GameObject> PostSound;
    }

    // Uses the formal native popup/blur/animation host. Story observes this
    // same list and comparison hierarchy used by the character equipment UI.
    public sealed class OfflineEquipmentWindows : MonoBehaviour, IOfflineCharacterEquipmentWindows,
        IEquipmentListPresentation, IDisposable
    {
        private OfflineEquipmentWindowContext context;
        private OfflineEquipmentListServices listServices;
        private OfflineEquipmentIconFactory icons;
        private readonly Dictionary<GameObject, IDisposable> scopes = new Dictionary<GameObject, IDisposable>();
        private IDisposable characterScope;
        private GameObject staging, list, comparison, detail;
        private bool disposed;
        public bool HasWindows => list || comparison || detail;
        public event Action Released;

        public void Initialize(OfflineEquipmentWindowContext value)
        {
            if (context != null) throw new InvalidOperationException("An equipment window owner is already initialized.");
            if (value == null) throw new ArgumentNullException(nameof(value));
            if (value.Native == null || value.Progression == null || value.Data == null || value.Player == null
                || value.Windows == null || !value.IconAssets || value.NewItems == null || value.Images == null
                || value.Changed == null || value.PostSound == null) throw new ArgumentException("Bind the formal equipment window context.");
            context = value;
            staging = new GameObject("Inactive original equipment windows", typeof(RectTransform));
            staging.SetActive(false); staging.transform.SetParent(transform, false);
            characterScope = Register(gameObject);
            icons = new OfflineEquipmentIconFactory(value.Native.Items, value.Native.Icons, value.Native.Attachments,
                value.Native.Localize, value.Native.Font, value.Native.Sound);
            listServices = new OfflineEquipmentListServices(value.Progression,
                item => value.Data.Item(checked((ulong)item.InstanceId)),
                item => value.Player.CachedEquipScore((IEquipmentIconItem)item), this, value.NewItems, value.Native.StoryNodes);
            value.Windows.WindowClosed += OnWindowClosed;
        }

        public GameObject CreateEquippedIcon(OfflineEquipmentInstance instance, Transform parent)
        {
            var root = icons.Instantiate(context.IconAssets.Equipment, parent);
            var icon = root.GetComponent<ItemIcon>();
            icon.Init(context.Data.Item(checked((ulong)instance.InstanceId)));
            icon.SetClickListener(_ => OpenDetail(instance.InstanceId));
            return root;
        }
        public void OpenList(int position)
        {
            RequireOpen();
            CloseAll();
            var prefab = Resources.Load<GameObject>("Equipment/UI/CharacterPanelEquipListPanel");
            if (!prefab) throw new InvalidOperationException("Original equipment list prefab is absent.");
            list = context.Windows.Popup(prefab, context.Native.Localize, root => {
                OfflineEquipmentListBinding.Bind(root, listServices, context.Windows, context.Native.Localize,
                    context.Native.Font, context.Native.Sound, BindTree);
            }, root => root.GetComponent<CharacterPanelEquipListPanel>().Init(position), GetComponentInParent<Canvas>());
        }
        public void OpenCompare(IWindowOperator owner, int position, IEquipmentListItem item, Action opened)
        {
            RequireOpen();
            if (comparison) context.Windows.Close(comparison);
            var prefab = Resources.Load<GameObject>("Equipment/UI/CharacterPanelEquipComparePanel");
            if (!prefab) throw new InvalidOperationException("Original equipment comparison prefab is absent.");
            comparison = context.Windows.Popup(prefab, context.Native.Localize, BindTree, root => {
                root.GetComponent<CharacterPanelEquipComparePanel>().Init(position, (IEquipmentIconItem)item);
                opened?.Invoke();
            }, GetComponentInParent<Canvas>());
        }
        public void OpenDetail(long instanceId)
        {
            RequireOpen();
            if (detail) context.Windows.Close(detail);
            var prefab = Resources.Load<GameObject>("Equipment/UI/EquipDetailDialog");
            if (!prefab) throw new InvalidOperationException("Original equipment detail prefab is absent.");
            detail = context.Windows.Popup(prefab, context.Native.Localize, BindTree,
                root => root.GetComponent<EquipDetailDialog>().Init(context.Data.Item(checked((ulong)instanceId)), 0), GetComponentInParent<Canvas>());
        }
        public ItemIcon ReuseIcon(ItemIcon previous, IEquipmentListItem item, Transform slot)
        {
            var icon = previous;
            if (!icon || !(icon is ItemIconEquip))
            {
                RecycleIcon(icon);
                icon = icons.Instantiate(context.IconAssets.Equipment, slot).GetComponent<ItemIcon>();
            }
            else
            {
                icon.Clear(); icon.transform.SetParent(slot, false);
                icon.transform.localPosition = Vector3.zero; icon.transform.localRotation = Quaternion.identity;
                icon.transform.localScale = Vector3.one; icon.gameObject.SetActive(true);
            }
            icon.Init(item);
            return icon;
        }
        public void RecycleIcon(ItemIcon icon)
        { if (icon) { icon.Clear(); icon.gameObject.SetActive(false); Object.Destroy(icon.gameObject); } }
        public void NotifyWear(int position, ulong from, ulong to)
        {
            context.Player.NotifyEquip(position, from, to);
            listServices.NotifyEquipUpdate(position, from, to);
            context.Changed();
        }
        public void Close(GameObject root) => context.Windows.Close(root);
        public void CloseAll()
        {
            if (detail) context.Windows.Close(detail);
            if (comparison) context.Windows.Close(comparison);
            if (list) context.Windows.Close(list);
        }
        public bool HandleEscape()
        {
            var root = detail ? detail : comparison ? comparison : list;
            if (!root) return false;
            context.Windows.Close(root); return true;
        }

        private IDisposable Register(GameObject root) => OfflineUiBindingModule.Register(root.transform,
            new OfflineUiBindings { Localize = context.Native.Localize, Font = context.Native.Font,
                Images = _ => context.Images, Pool = (scope, prefab, parent, world) => InstantiateUi(prefab, parent, world) });

        private void BindTree(GameObject root)
        {
            scopes.Add(root, Register(root));
            root.AddComponent<HomeHudResourceScope>().Loader = context.Images as IHomeHudResourceLoader
                ?? throw new InvalidOperationException("Bind the original equipment state-sprite resource scope.");
            OfflineEquipmentNativeBinding.Bind(root, context.Native);
            foreach (var sound in root.GetComponentsInChildren<WorldButtonSound>(true)) sound.Post = context.PostSound;
            foreach (var sound in root.GetComponentsInChildren<WorldPopupWindowSound>(true)) sound.Post = context.PostSound;
        }
        public GameObject InstantiateUi(GameObject prefab, Transform parent, bool world = false)
        {
            RequireOpen();
            var clone = Object.Instantiate(prefab, staging.transform, false);
            try
            {
                BindTree(clone);
                clone.transform.SetParent(parent, world);
                clone.SetActive(true);
                return clone;
            }
            catch { if (scopes.Remove(clone, out var scope)) scope.Dispose(); Object.Destroy(clone); throw; }
        }
        private void OnWindowClosed(GameObject root)
        {
            if (root == list) list = null;
            if (root == comparison) comparison = null;
            if (root == detail) detail = null;
            if (scopes.Remove(root, out var binding)) binding.Dispose();
            if (disposed && !HasWindows) Release();
        }
        private void RequireOpen()
        { if (disposed || context == null) throw new ObjectDisposedException(nameof(OfflineEquipmentWindows)); }
        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            CloseAll();
            characterScope?.Dispose(); characterScope = null;
            if (!HasWindows) Release();
        }
        private void Release()
        {
            if (context == null) return;
            context.Windows.WindowClosed -= OnWindowClosed;
            foreach (var scope in scopes.Values) scope.Dispose(); scopes.Clear();
            icons?.Dispose(); icons = null;
            if (staging) Object.Destroy(staging); staging = null;
            context = null;
            Released?.Invoke(); Released = null;
        }
        private void OnDestroy() => Dispose();
        private void LateUpdate() => context?.NewItems.Flush();
    }
}
