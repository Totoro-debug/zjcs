using System;
using System.Linq;
using UnityEngine;
using Zjcs.Official.HomeUI;

namespace Zjcs.Presentation.Home
{
    public sealed partial class HomeFeatureRuntime
    {
        private float nextAutomaticFurnitureAttempt;

        private void RefreshAutomaticFurniture(EFurniture furniture)
        {
            if (storage == null || !storage.IsFurnitureStarted(furniture) || hud == null
                || Time.unscaledTime < nextAutomaticFurnitureAttempt) return;
            try
            {
                int type = (int)furniture;
                if (homeProgression.TryAutoRepairFurniture(session, type, context, "home:auto-repair:" + slotId + ":" + type))
                    CompleteFurnitureRepair(type);
                if (session.Furniture.Any(value => value.Type == type && value.Owned && value.UnlockNoticePending)
                    && !hud.AnyModalOpen && !IsFurnitureStoryRunning)
                    hud.ShowAutomaticFurnitureUnlocked(type);
            }
            catch (Exception error)
            {
                nextAutomaticFurnitureAttempt = Time.unscaledTime + 2f;
                Debug.LogWarning("Automatic furniture unlock could not be committed or presented: " + error.Message);
            }
        }

        internal void OnAutomaticFurnitureUnlockClosed(int type)
        {
            try
            {
                homeProgression.AcknowledgeFurnitureUnlock(session, type, "home:unlock-notice:" + slotId + ":" + type);
            }
            catch (Exception error)
            {
                nextAutomaticFurnitureAttempt = Time.unscaledTime + 2f;
                Debug.LogWarning("Furniture unlock acknowledgement could not be committed: " + error.Message);
            }
        }

    }
}
