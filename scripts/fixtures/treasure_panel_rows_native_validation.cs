using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.TreasureUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.TreasurePanelUI;
using Zjcs.Official.TreasureUI;
using Object=UnityEngine.Object;

public static partial class TreasurePanelRowsNativeValidation
{
    private sealed class PanelAttachments : IItemIconAttachmentManager,IDisposable
    {
        private readonly IItemIconAttachmentManager common;
        private readonly ItemIconAttachmentManager pieces;
        public PanelAttachments(IItemIconAttachmentManager common,IProfessionImageResourceLoader images,ItemIconAttachmentConfig config)
        {this.common=common;pieces=new ItemIconAttachmentManager(images,()=>config,new GAction());}
        private IItemIconAttachmentManager Owner(ItemIconAttachmentType type)=>type==ItemIconAttachmentType.PieceTip?pieces:common;
        public GameObject GetAttachment(ItemIconAttachmentType type,Transform slot,bool autoActive)=>Owner(type).GetAttachment(type,slot,autoActive);
        public void RecycleAttachment(ItemIconAttachmentType type,ItemIconAttachmentCell cell)=>Owner(type).RecycleAttachment(type,cell);
        public void Dispose()=>pieces.Dispose();
    }

    private static void Visible(RectTransform target)
    {
        var canvas=target.GetComponentInParent<Canvas>();var camera=canvas.renderMode==RenderMode.ScreenSpaceOverlay?null:canvas.worldCamera;
        var corners=new Vector3[4];target.GetWorldCorners(corners);
        Require(corners.Select(corner=>RectTransformUtility.WorldToScreenPoint(camera,corner)).All(point=>point.x>=0&&point.x<=Screen.width&&point.y>=0&&point.y<=Screen.height),
            "Original row control lies entirely inside the rendered surface: "+target.name);
    }

    private sealed class RowServices : ITreasurePanelServices
    {
        public ITreasureIconServices Icons { get; set; }
        public List<TreasureRowData> TreasureSummaryDatum { get; }=new List<TreasureRowData>();
        public List<int> TreasurePiecesDatum { get; }=new List<int>();
        public Func<GameObject,Transform,GameObject> Factory;
        public int Subscribers,Creates,Refreshes;
        private Action<IProfessionItemData> added;
        public event Action<IProfessionItemData> OnTreasureAdd
        { add {added+=value;Subscribers++;} remove {added-=value;Subscribers--;} }
        public void RefreshTreasures()=>Refreshes++;
        public GameObject InstantiateItem(GameObject prefab,Transform parent)
        {Creates++;return Factory(prefab,parent);}
        public void Added(int id)=>added?.Invoke(Icons.GetItemById(id));
    }

    public static void Import()
    {
        string project=Path.GetFullPath(Path.Combine(Application.dataPath,".."));
        string expected=Path.GetFullPath(Environment.GetEnvironmentVariable("ZJCS_TREASURE_PROMOTE_PROJECT"));
        Require(project.Equals(expected,StringComparison.OrdinalIgnoreCase),"Import uses explicit independent source project.");
        foreach(string name in new[]{"TreasurePanelSuitItem","TreasurePanelTreasurePiece"}){
            var prefab=Resources.Load<GameObject>("Treasure/NativePanelRows/"+name);
            Require(prefab&&prefab.GetComponentsInChildren<Component>(true).All(item=>item!=null),"Original row has no missing scripts: "+name);
        }
        Debug.Log("TREASURE_PANEL_ROWS_IMPORT_PASSED");
    }

    private static Dictionary<string,string> SaveBytes(string root)
    {
        var result=new Dictionary<string,string>();
        using(var hash=System.Security.Cryptography.SHA256.Create())
            foreach(string path in Directory.GetFiles(root,"*.json",SearchOption.AllDirectories))
                result[path]=Convert.ToBase64String(hash.ComputeHash(File.ReadAllBytes(path)));
        return result;
    }

    private static IEnumerator CheckRows(OfflineTreasurePromoteWindowView view,RowServices rows,ItemContext itemContext,
        int ordinary,int peer,int missing,int piece,string saveRoot,OfflineTreasurePromoteServices promote)
    {
        var before=SaveBytes(saveRoot);
        rows.Factory=(prefab,parent)=>view.Instantiate(prefab,parent);
        var rowPrefab=Resources.Load<GameObject>("Treasure/NativePanelRows/TreasurePanelSuitItem");
        var piecePrefab=Resources.Load<GameObject>("Treasure/NativePanelRows/TreasurePanelTreasurePiece");
        var rowRoot=view.Instantiate(rowPrefab,view.Content.transform);
        var row=rowRoot.GetComponent<TreasureRow>();
        Require(row&&rows.Subscribers==1,"Native summary row binds and subscribes once before initialization.");
        ((RectTransform)rowRoot.transform).anchoredPosition=new Vector2(0,-900);
        var data=new TreasureRowData{TitleKey="item_"+ordinary+"_name",Treasures=new List<int>{ordinary,peer,missing}};
        row.Init(data);
        for(int i=0;i<4;i++)yield return null;
        var icons=Field<List<ItemIconTreasurePanel>>(row,"mTreasurePanelItems");
        Require(icons.Count==3&&rows.Creates==3,"Original row creates exactly one icon per supplied entry.");
        Require(icons.Select(icon=>icon.myInfo.ClassId).SequenceEqual(data.Treasures),"Original row preserves source ordering.");
        Require(icons[0].myItemData!=null&&icons[2].myItemData==null,"Owned and not-owned paths use the actual isolated player's inventory.");
        foreach(var icon in icons)Visible((RectTransform)icon.Button.transform);
        Visible((RectTransform)Field<Zjcs.Official.WorldUI.WorldMultiLanguageText>(row,"mTitle").transform);
        Require(icons[2].GetComponentsInChildren<TMPro.TMP_Text>().Any(text=>text.text==Resources.Load<OfflineTreasureSlotsAssets>("Treasure/NativePanelRows/OfflineTreasurePanelAssets").Text("ui_ItemIcon_not_got")),
            "Original not-owned attachment uses the selected-source localized text.");
        Require(Field<Transform>(row,"mItemSlot").childCount==3,"Actual native slot owns all dynamic icons.");
        foreach(var component in rowRoot.GetComponentsInChildren<Component>(true))Require(component!=null,"Native summary closure has no missing script.");
        yield return Capture("01-original-summary-row");
        int creates=rows.Creates;
        rows.Added(ordinary);
        Require(rows.Creates==creates&&icons.Count==3,"Original add event refreshes an existing icon without growing its pool.");
        int requests=0,lastId=0;IWindowOperator lastOwner=null;long lastRequired=-1;
        itemContext.Popup=(id,owner,required,callback)=>{
            requests++;lastId=id;lastOwner=owner;lastRequired=required;
            Require(callback!=null,"Summary row preserves the operation-enabling detail callback.");
        };
        Click(icons[0].Button);
        Require(requests==1&&lastId==ordinary&&ReferenceEquals(lastOwner,icons[0])&&lastRequired==0,
            "Actual rendered icon raycast dispatches the original owned detail request exactly once.");
        Click(icons[2].Button);
        Require(requests==2&&lastId==missing&&ReferenceEquals(lastOwner,icons[2]),
            "Original not-owned icon dispatches the item-info detail request without manufacturing ownership.");
        rowRoot.SetActive(false);
        Require(rows.Subscribers==0&&icons.All(icon=>!icon.gameObject.activeSelf),"Original disable unsubscribes and hides every cached icon.");
        rows.Added(ordinary);Require(rows.Creates==creates,"Released summary row receives no player add callback.");
        rowRoot.SetActive(true);
        row.Init(new TreasureRowData{TitleKey="",Treasures=new List<int>{peer}});
        for(int i=0;i<3;i++)yield return null;
        Require(rows.Subscribers==1&&rows.Creates==creates&&icons[0].myInfo.ClassId==peer,
            "Original pool reuses its first icon after disable/reopen.");
        Require(!icons[1].gameObject.activeSelf&&!icons[2].gameObject.activeSelf,
            "Shorter data after pool reuse leaves unused original icons hidden.");
        Require(!Field<Zjcs.Official.WorldUI.WorldMultiLanguageText>(row,"mTitle").gameObject.activeSelf,
            "Original empty title branch hides the native title.");
        yield return Capture("02-original-summary-reused");
        rowRoot.SetActive(false);
        var pieceRoot=view.Instantiate(piecePrefab,view.Content.transform);
        ((RectTransform)pieceRoot.transform).anchoredPosition=new Vector2(0,-150);
        var pieceRow=pieceRoot.GetComponent<TreasurePieceTabItem>();
        Require(pieceRow,"Original piece row component is present.");
        pieceRow.Init(piece);
        for(int i=0;i<4;i++)yield return null;
        var pieceIcon=Field<ItemIconTreasurePiecePanel>(pieceRow,"mItemIcon");
        Require(pieceIcon.myItemData!=null&&pieceIcon.myInfo.ClassId==piece,
            "Original piece row binds the actual fragment item before progress and click setup.");
        long owned=itemContext.Player.GetItemAmount(piece),required=promote.GetUpgradePieceCount(piece);
        var progress=Field<Zjcs.Official.WorldUI.WorldItemProgress>(pieceIcon,"mProgress");
        Require(pieceIcon.ProgressTextType==ItemIcon.ItemIconProgressTextType.Require&&pieceIcon.RequireCountBlackBoard==required,
            "Piece row uses the actual player's next upgrade requirement.");
        Require(progress.gameObject.activeInHierarchy&&Field<long>(progress,"mLeftCount")==owned&&Field<long>(progress,"mRightCount")==required,
            "Native progress binds the real inventory amount and the next upgrade cost.");
        Require(progress.mLeftCountText.GetComponent<TMPro.TMP_Text>().text==(progress.mIsHasLeftTextUnit?progress.Compact(owned):owned.ToString())&&
            progress.mRightCountText.GetComponent<TMPro.TMP_Text>().text==(progress.mIsHasRightTextUnit?progress.Compact(required):required.ToString()),
            "Actual rendered progress text contains the bound counts with the original unit formatting.");
        foreach(Quality quality in Enum.GetValues(typeof(Quality))){
            if((int)quality<0||(int)quality>=pieceIcon.QualityBgImages.Count)continue;
            pieceIcon.UpdateQualityImage(quality);
            Require(pieceIcon.QualityImg.sprite==pieceIcon.QualityBgImages[(int)quality],"Piece icon uses exact original quality sprite: "+quality);
        }
        var previous=pieceIcon.QualityImg.sprite;
        pieceIcon.UpdateQualityImage((Quality)10000);
        Require(pieceIcon.QualityImg.sprite==previous,"Out-of-range quality keeps the previous source sprite.");
        pieceIcon.UpdateQualityImage(pieceIcon.myInfo.Quality);
        yield return Capture("03-original-piece-row");
        itemContext.Popup=(id,owner,required,callback)=>{requests++;lastId=id;lastOwner=owner;};
        int beforeClick=requests;Click(pieceIcon.Button);
        Require(requests==beforeClick+1&&lastId==piece&&ReferenceEquals(lastOwner,pieceIcon),
            "Actual original fragment icon dispatches the process-local info request once.");
        pieceRoot.SetActive(false);rowRoot.SetActive(true);
        row.Init(data);yield return null;
        Require(rows.Creates==creates&&rows.Subscribers==1,"Second reopen still uses the original pool and a single listener.");
        Object.Destroy(rowRoot);Object.Destroy(pieceRoot);yield return null;
        Require(rows.Subscribers==0,"Destroy releases the original summary listener.");
        var after=SaveBytes(saveRoot);
        Require(before.Count==after.Count&&before.All(pair=>after.TryGetValue(pair.Key,out string value)&&value==pair.Value),
            "Read-only native rows and info dispatch do not write the actual isolated save.");
    }
}
