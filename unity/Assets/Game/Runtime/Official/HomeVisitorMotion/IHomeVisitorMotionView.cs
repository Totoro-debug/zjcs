using System;
using UnityEngine;

namespace Zjcs.Official.HomeVisitorMotion
{
    // Motion operations consumed by the original HomeVisitorController and states.
    public interface IHomeVisitorMotionView
    {
        float MoveSpeed { get; }
        Vector3 Pos { get; }
        float AppearDuration { get; }
        float DisappearDuration { get; }
        void CallWhenLoadComplete(Action callback);
        void SetPos(Vector3 pos);
        void LookAt(Vector3 pos);
        void SetSortingOrder(int order);
        void ResetSortingOrder();
        void SetAnimTrigger(string trigger);
        void SetWalkAnim();
        void SetIdleAnim();
        void PlayAppearEffect();
        void PlayDisappearEffect();
    }
}
