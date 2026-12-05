using System;
using UnityEngine;
using Zjcs.Official.EntityClientComponents;
using Zjcs.Official.MapCharacterViews;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.World.NativeTerrain.Common;
namespace Zjcs.Official.MapCharacterExtenders
{
    public interface IMapCharacterExtendScene
    { GameObject Instantiate(GameObject prefab, Transform parent, bool worldPositionStays); }
    public interface IMapCharacterExtendPlayer
    { IMyMapController MyMeUiCharacter { get; } }
    public interface IMapCharacterExtendMovement
    {
        GAction<IMapCharacterExtendMovement> OnMoveStatusUpdate { get; set; }
        bool IsMoving { get; }
    }
    // UIUtils.Instantiate: scene injection precedes ResetUI and activation.
    public static class MapCharacterExtendInstantiation
    {
        public static GameObject Instantiate(IMapCharacterExtendScene scene,GameObject prefab,Transform parent)
        {
            var value=scene.Instantiate(prefab,parent,false);
            ProfessionUiInstantiation.ResetUI(value);
            return value;
        }
    }
    public static class MapCharacterExtendMovementFacts
    {
        // Execute the unchanged owning Console component, including its default whitelist.
        public static bool CanStand(GridMoverComponentData mover,Pos2d position)
        {
            var original=mover.Original;
            var method=original.GetType().GetMethod("CanStand");
            var point=Activator.CreateInstance(method.GetParameters()[0].ParameterType,position.X,position.Y);
            return (bool)method.Invoke(original,new object[]{point,null});
        }
    }
}
