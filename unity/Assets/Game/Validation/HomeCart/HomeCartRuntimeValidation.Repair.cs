using System;
using System.Collections;
using System.Linq;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.HomeCartWindowsUI;
using Zjcs.Official.HomeFurniture;
using Zjcs.Official.HomeUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Object = UnityEngine.Object;

public static partial class HomeCartRuntimeValidation
{
    private static IEnumerator EnsureCartRepaired()
    {
        FocusCart(home);
        yield return WaitFrames(3);
        if (!home.HasFurnitureForSkin((int)EFurniture.Cart))
        {
            var record = home.Rules.FurnitureOf((int)EFurniture.Cart);
            Require(home.Rules.IsMet(record.unlock) && record.repairCost.Length == 0,
                "The original Cart repair qualification is met and its repair has no material cost");
            uiPointer.ClickWorldPoint(home, FindTouchCollider(CartController(home)).bounds.center);
            FurnitureRepairDialog repair = null;
            yield return WaitForDialogReady<FurnitureRepairDialog>(value => repair = value);
            Require(repair && repair.Furniture == EFurniture.Cart, "Clicking the unowned Cart opens its original repair dialog");
            yield return Capture("00-cart-repair-dialog.png");
            yield return Zjcs.Validation.HomeCommon.HomeValidationInput.WaitUntilClickable(repair.RepairBtn, Require);
            ClickUiButton(repair.RepairBtn);
            Require(home.HasFurnitureForSkin((int)EFurniture.Cart), "The original repair button commits Cart ownership");
            var effect = Field<GameObject>(CartController(home), "mRepairEffect");
            Require(effect && effect.activeInHierarchy, "The committed Cart repair starts its original scene effect");
            yield return Capture("00-cart-repair-animation.png");
            FurnitureRepairedNotifyDialog notify = null;
            yield return WaitForDialogReady<FurnitureRepairedNotifyDialog>(value => notify = value);
            Require(notify, "Successful Cart repair opens the original repaired notification");
            Debug.Log("Cart repaired icon graphics: " + string.Join("; ", notify.IconSlot.GetComponentsInChildren<Graphic>(true)
                .Select(graphic => graphic.name + " active=" + graphic.isActiveAndEnabled + " scale=" + graphic.transform.lossyScale
                    + " rect=" + graphic.rectTransform.rect + " cull=" + graphic.canvasRenderer.cull + " alpha=" + graphic.canvasRenderer.GetAlpha()
                    + " inheritedAlpha=" + graphic.canvasRenderer.GetInheritedAlpha() + " color=" + graphic.color
                    + " screen=" + RectTransformUtility.WorldToScreenPoint(graphic.canvas ? graphic.canvas.rootCanvas.worldCamera : null, graphic.transform.position)
                    + " sprite=" + (graphic is Image image && image.sprite ? image.sprite.name : "none"))));
            Debug.Log("Cart repaired icon groups: " + string.Join("; ", notify.IconSlot.GetComponentsInParent<CanvasGroup>(true)
                .Select(group => group.name + " alpha=" + group.alpha)));
            yield return Capture("00-cart-repaired-notify.png");
            var icon = notify.IconSlot.GetComponentsInChildren<Image>(false).FirstOrDefault();
            Require(icon && icon.sprite && icon.canvasRenderer.GetInheritedAlpha() > 0f && icon.color.a > 0f,
                "The repaired notification keeps its original furniture sprite visible through its parent canvas groups");
            yield return CloseSourceWindow(notify.gameObject);
        }
        var controller = CartController(home);
        var repairEffect = Field<GameObject>(controller, "mRepairEffect");
        float deadline = Time.realtimeSinceStartup + 120;
        while ((Field<FurnitureBase.EFurnitureState>(controller, "mFurnitureState") != FurnitureBase.EFurnitureState.Functional
                || repairEffect && repairEffect.activeInHierarchy) && Time.realtimeSinceStartup < deadline)
            yield return null;
        Require(Field<FurnitureBase.EFurnitureState>(controller, "mFurnitureState") == FurnitureBase.EFurnitureState.Functional
            && (!repairEffect || !repairEffect.activeInHierarchy),
            "The original Cart repair animation finishes before functional interaction");
        yield return Capture("00-cart-ready.png");
    }

    private static IEnumerator CloseSourceWindow(GameObject window, bool outside = false)
    {
        Button button;
        var awards = window.GetComponent<AwardPanel>();
        if (awards) {
            float closeDeadline = Time.realtimeSinceStartup + 120;
            while (!Field<bool>(awards, "mCanClose") && Time.realtimeSinceStartup < closeDeadline) yield return null;
            Require(Field<bool>(awards, "mCanClose"), "The original award panel finishes its close-button delay");
            button = Field<Button>(awards, "mCloseBtn");
        }
        else if (outside) button = Object.FindObjectsOfType<WorldWindowMask>()
            .Single(mask => mask.AttachWindow == window.GetComponent<WorldPopupWindow>()).Button;
        else button = window.GetComponentsInChildren<CloseWindowBtn>(false)
            .Select(close => close.GetComponent<Button>()).FirstOrDefault(value => value && value.IsInteractable());
        Require(button, "The source window exposes its actual close control");
        yield return Zjcs.Validation.HomeCommon.HomeValidationInput.WaitUntilClickable(button, Require);
        Zjcs.Validation.HomeCommon.HomeValidationInput.ClickVisible(button, Require);
        float deadline = Time.realtimeSinceStartup + 120;
        while (window && Time.realtimeSinceStartup < deadline) yield return null;
        Require(!window, "The source window finishes its original close animation");
    }

}
