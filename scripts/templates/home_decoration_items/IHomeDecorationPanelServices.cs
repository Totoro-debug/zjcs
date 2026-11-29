using Zjcs.Official.ProfessionUI;
using Zjcs.Official.HomeCamera;
using Zjcs.Official.HomeEntityBindings;
using FunctionType = Zjcs.Official.HomeHudUI.FunctionType;
using UnityEngine;

namespace Zjcs.Official.HomeDecorationUI
{
    public interface IHomeDecorationPanelServices : IHomeDecorationContentServices
    {
        DragControllerBase CurrentDragController { get; }
        HomeViewControlConfig ViewControlConfig { get; }
        bool BloomEnabled { get; }
        void ForceExecuteBehaviour(string behaviour, HomeCharacterType kind, int id = 0, bool isFinish = false);
        void SetHomeSceneUIActive(bool active);
        void SetActiveUIVisible(UIBase owner, bool visible);
        void SetShowTipDot(bool show);
        long BlockGameObjectInput();
        void UnblockInput(long blockId);
        bool IsFunctionLimit(FunctionType type);
        void CloseWindow(GameObject owner);
    }
}
