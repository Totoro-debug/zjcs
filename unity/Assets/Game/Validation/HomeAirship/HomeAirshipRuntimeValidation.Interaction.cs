using System;
using System.Linq;
using UnityEngine;

public static partial class HomeAirshipRuntimeValidation
{
 private static void ClickAirshipHull()
 {
  Physics.SyncTransforms();
  var colliders=Actor.TouchObjects.Select(value=>value.GetComponent<Collider>())
   .Where(value=>value&&value.enabled&&value.gameObject.activeInHierarchy).ToArray();
  foreach(var collider in colliders) foreach(float x in new[]{0f,-.3f,.3f}) foreach(float y in new[]{0f,-.3f,.3f})
  {
   var point=collider.bounds.center+Vector3.Scale(collider.bounds.size,new Vector3(x,y,0));
   var viewport=home.Scene.Camera.WorldToViewportPoint(point);
   if(viewport.x<=0||viewport.x>=1||viewport.y<=0||viewport.y>=1||viewport.z<=0)continue;
   var ray=home.Scene.Camera.ViewportPointToRay(viewport);
   if(Physics.Raycast(ray,out var hit,1000f)&&colliders.Contains(hit.collider))
   {Require(true,"The visible hull point hits its own original collider independently of the billboard");pointer.Click(point);return;}
  }
  throw new InvalidOperationException("The original Airship hull has no visible native input target.");
 }
}
