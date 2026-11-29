using System;
using System.IO;
using System.Linq;
using Spine;
using UnityEditor;
using UnityEngine;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Presentation.Home;

public static class CurrentDungeonChestsAssetsValidation
{
    sealed class ReferenceTextures:TextureLoader
    {
        readonly Texture texture;
        public ReferenceTextures(Texture value){texture=value;}
        public void Load(AtlasPage page,string path){page.width=texture.width;page.height=texture.height;}
        public void Unload(object texture){}
    }
    static void Require(bool value,string message){if(!value)throw new InvalidOperationException("Current chest: "+message);}
    public static void Check()
    {
        var fixture=CurrentDungeonChestsRunner.LoadFixture();
        var catalog=DailyDungeonChestCatalog.Load();
        Require(catalog.manifest==fixture.manifest,"actual generic catalog source");
        Require(catalog.chests.Length==fixture.chests.Length&&catalog.chests.Select(c=>c.chestId).Distinct().Count()==catalog.chests.Length,"complete unique current chest membership");
        Require(catalog.grades.All(g=>catalog.chests.Any(c=>c.chestId==g.chestId)),"all current grades select a current chest");
        var material=Resources.Load<Material>(DailyDungeonChestCatalog.DefaultMaterialPath);
        Require(material&&material.shader&&material.shader.isSupported&&material.shader.name=="Spine/SkeletonGraphic","current Windows chest shader and material");
        float worstBasis=0,worstPosition=0;int checks=0;
        foreach(var row in fixture.chests)
        {
            Require(catalog.chests.Single(c=>c.chestId==row.chestId).resource==row.resource,"actual catalog resource binding");
            var asset=Resources.Load<PartnerNativeUiSkeletonAsset>(row.resource);
            var texture=AssetDatabase.LoadAssetAtPath<Texture2D>(row.texture);
            Require(asset&&texture&&texture.width==row.width&&texture.height==row.height&&texture.mipmapCount==row.mips,"complete original texture dimensions and mip chain");
            Require(asset.Data.BoneCount==row.bones&&asset.Data.SlotCount==row.slots&&Mathf.Abs(asset.DefaultMix-row.defaultMix)<.000001f,"current skeleton membership and mix");
            Require(asset.Data.AnimationNames.OrderBy(n=>n).SequenceEqual(row.animations.OrderBy(n=>n)),"all current base animations retained");
            var atlas=new Atlas(new StringReader(File.ReadAllText(Path.Combine(Application.dataPath,row.reference_atlas.Substring("Assets/".Length)))),"",new ReferenceTextures(texture));
            {
                var reader=new SkeletonBinary(new AtlasAttachmentLoader(atlas)){Scale=row.scale};
                SkeletonData data;
                using(var binary=File.OpenRead(Path.Combine(Application.dataPath,row.reference_binary.Substring("Assets/".Length))))data=reader.ReadSkeletonData(binary);
                Require(data.Bones.Count==row.bones&&data.Slots.Count==row.slots,"verified original SDK reads the complete current binary");
                foreach(string name in row.animations)
                {
                    var source=data.FindAnimation(name);Require(source!=null,"original animation "+name);
                    var go=new GameObject("Original current chest pose comparison",typeof(RectTransform),typeof(CanvasRenderer),typeof(ProfessionNativeUiGraphic));
                    var graphic=go.GetComponent<ProfessionNativeUiGraphic>();
                    using(var pose=new PartnerNativeUiPose(asset,graphic,(page,blend)=>null,page=>null))
                    {
                        var local=pose.CreateSkeleton("default");pose.Play(local,name,false);
                        var expected=new Skeleton(data);expected.SetToSetupPose();expected.UpdateCache();float time=0;
                        for(int frame=0;frame<=120;frame++)
                        {
                            float delta=frame==0?0:1f/60;time+=delta;pose.Apply(local,delta);
                            source.Apply(expected,Mathf.Max(0,time-delta),time,false,null,1,MixBlend.Setup,MixDirection.In);
                            expected.Update(delta);expected.UpdateWorldTransform(Skeleton.Physics.Update);
                            for(int i=0;i<data.Bones.Count;i++)
                            {
                                var bone=expected.Bones.Items[i];Require(local.Pose.IsActive(i)==bone.Active,"original bone activation");if(!bone.Active)continue;
                                var matrix=local.Pose.World(i);
                                float basis=Mathf.Max(Mathf.Abs(matrix.m00-bone.A),Mathf.Abs(matrix.m01-bone.B),Mathf.Abs(matrix.m10-bone.C),Mathf.Abs(matrix.m11-bone.D));
                                float position=Mathf.Max(Mathf.Abs(matrix.m03*asset.Data.DataScale-bone.WorldX),Mathf.Abs(matrix.m13*asset.Data.DataScale-bone.WorldY));
                                worstBasis=Mathf.Max(worstBasis,basis);worstPosition=Mathf.Max(worstPosition,position);
                                Require(float.IsFinite(basis)&&float.IsFinite(position)&&basis<.0001f&&position<.003f,"original SDK pose "+row.chestId+"/"+name+"/"+frame+"/"+bone.Data.Name+" basis="+basis+" position="+position);checks++;
                            }
                        }
                    }
                    UnityEngine.Object.DestroyImmediate(go);
                }
            }
        }
        Debug.Log("Current chest original SDK comparison passed: "+checks+" active bone checks; basis="+worstBasis+" position="+worstPosition);
    }
}
