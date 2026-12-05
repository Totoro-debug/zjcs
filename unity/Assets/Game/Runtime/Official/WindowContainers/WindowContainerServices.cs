// Migrated selected source; see current-window-container-source-manifest.json.
using Object = UnityEngine.Object;
using Zjcs.Official.World.Map13MiniMapWindows;
using Zjcs.Official.WindowOperations;
using WindowLifeType = Zjcs.Official.World.Map13MiniMapWindows.WindowLifeType;
namespace Zjcs.Official.WindowContainers
{
using Object = UnityEngine.Object;
using System;
using Cysharp.Threading.Tasks;
using UnityEngine;
using Zjcs.Official.StoryPlayables;

public interface IWindowContainerManager
{
    void AddContainer(WindowContainer container);
    void RemoveContainer(WindowContainer container);
    void AddWindow(PopupWindow window, string node);
    void RemoveWindow(PopupWindow window);
}
public interface IWindowContainerApplication
{
    GAction OnLowMemory { get; }
}

}
