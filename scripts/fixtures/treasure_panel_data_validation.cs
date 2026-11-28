using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEngine;
using Zjcs.Offline.Progression;
using Zjcs.Offline.TreasureUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.TreasureCultivation;
using Zjcs.Official.TreasurePanelUI;
using Zjcs.Official.TreasureUI;
using D=Zjcs.Official.TreasurePanelData;
using Object=UnityEngine.Object;

public static partial class TreasurePanelRowsNativeValidation
{
    private sealed class DataSource:D.ITreasurePanelDataSource
    {
        public readonly Dictionary<int,D.PanelItemInfo> Infos=new Dictionary<int,D.PanelItemInfo>();
        public readonly Dictionary<int,D.PanelItem> Stock=new Dictionary<int,D.PanelItem>();
        public readonly List<D.PanelSuitInfo> Suits=new List<D.PanelSuitInfo>();
        private readonly OfflineTreasureCatalog rules=OfflineTreasureCatalog.Load();
        private readonly OfflineTreasureCostRules costs;
        public DataSource()
        {
            var data=JObject.Parse(Resources.Load<TextAsset>("Treasure/treasure-panel-catalog").text);
            foreach(var row in data["Items"])Infos.Add((int)row["ClassId"],new D.PanelItemInfo{ClassId=(int)row["ClassId"],
                Quality=(D.Quality)(int)row["Quality"],ElementType=(D.ElementType)(int)row["ElementType"],ItemType=(D.ItemType)(int)row["ItemType"]});
            foreach(var row in data["Suits"]){var suit=new D.PanelSuitInfo{ClassId=(int)row["ClassId"],ItemInfo=Infos[(int)row["ClassId"]],
                Treasures=row["Treasures"].Select(value=>(int)value).ToList()};suit.ItemInfo.PartInfo=suit;Suits.Add(suit);}
            costs=new OfflineTreasureCostRules(rules,id=>(int)Infos[id].Quality);
        }
        public void Set(int id,long count,bool active,int star)
            =>Stock[id]=new D.PanelItem{Id=id,Count=count,Info=Infos[id],State=Infos[id].ItemType==D.ItemType.Treasure?new TreasureState{Active=active,Star=star}:null};
        public IEnumerable<D.PanelItemInfo> GetItemsByType(D.ItemType type)=>Infos.Values.Where(row=>row.ItemType==type);
        public IEnumerable<D.PanelItem> FindItemsByType(D.ItemType type)=>Stock.Values.Where(row=>row.Info.ItemType==type);
        public IEnumerable<D.PanelSuitInfo> GetSuits()=>Suits;
        public int GetSuitClassIdByTreasure(int id)=>Suits.LastOrDefault(row=>row.Treasures.Contains(id))?.ClassId??0;
        public D.PanelItem GetItemById(int id)=>Stock.TryGetValue(id,out var item)?item:null;
        public D.PanelItemInfo GetItemInfo(int id)=>Infos[id];
        public long GetItemAmount(int id)=>Stock.TryGetValue(id,out var item)?item.Count:0;
        public long GetTotalPieceRequirement(int id)
        {int treasure=rules.GetTreasureIdByPieceId(id);return costs.GetUpgradeMaterials(treasure,-1,rules.GetTreasure(treasure).StarMax).TryGetValue(id,out long count)?count:0;}
        public string GetItemNameKey(int id)=>"item_"+id+"_name";
    }
    private static string Rows(IEnumerable<TreasureRowData> rows)=>string.Join(";",rows.Select(row=>row.TitleKey+":"+string.Join(",",row.Treasures)));
    private static string Elements(Dictionary<D.ElementType,Dictionary<D.Quality,List<int>>> rows)
        =>string.Join(";",rows.SelectMany(element=>element.Value.Select(quality=>(int)element.Key+":"+(int)quality.Key+":"+string.Join(",",quality.Value))));
    private static void Equal(D.OfficialTreasurePanelData actual,PanelDataReference.Player expected)
    {
        actual.RefreshTreasures();expected.RefreshTreasures();
        Require(Rows(actual.TreasureSummaryDatum)==Rows(expected.TreasureSummaryDatum),"Original suit order, ownership filter, null ties, five-item grouping and title placement.");
        Require(actual.TreasurePiecesDatum.SequenceEqual(expected.TreasurePiecesDatum),"Original fragment inventory order and cumulative-progress comparison.");
        Require(Elements(actual.TreasureElementCatalog)==Elements(expected.TreasureElementCatalog),"Original element/quality enumeration and per-category ordering.");
        Require(actual.TreasureElementCount.SequenceEqual(expected.TreasureElementCount),"Original element counts preserve insertion order.");
    }
    private static void CheckOriginalData()
    {
        var random=new System.Random(911156995);
        for(int trial=0;trial<24;trial++){
            var left=new DataSource();var right=new DataSource();
            int[] ids=left.GetItemsByType(D.ItemType.Treasure).Where(row=>row.ElementType!=D.ElementType.None&&row.ElementType!=D.ElementType.Abyss&&row.Quality!=D.Quality.None).Select(row=>row.ClassId).ToArray();
            int[] pieces=left.GetItemsByType(D.ItemType.TreasurePiece).Select(row=>row.ClassId).ToArray();
            void Set(int id,long count,bool active,int star){left.Set(id,count,active,star);right.Set(id,count,active,star);}
            if(trial>0)for(int i=0;i<55;i++){
                int id=ids[random.Next(ids.Length)];Set(id,i%13==0?0:1,i%3!=0,i%9);
                int piece=pieces[random.Next(pieces.Length)];Set(piece,i%11==0?long.MaxValue/4:random.Next(5000),false,0);
            }
            if(trial==23){
                // Exercise the source's row boundary with real item metadata and an extended test-only suit.
                left.Suits[0].Treasures=ids.Take(21).ToList();right.Suits[0].Treasures=ids.Take(21).ToList();Set(ids[0],1,true,1);
            }
            var actual=new D.OfficialTreasurePanelData(left);var expected=new PanelDataReference.Player(right);
            int added=0,originalAdded=0,pieceEvents=0,originalPieceEvents=0;
            actual.OnTreasureAdd+=_=>added++;expected.OnTreasureAdd+=_=>originalAdded++;
            actual.OnTreasurePiecesRefresh+=(_,isNew)=>pieceEvents+=isNew?2:1;
            expected.OnTreasurePiecesRefresh+=(_,isNew)=>originalPieceEvents+=isNew?2:1;
            Equal(actual,expected);
            var first=actual.TreasureSummaryDatum.ToArray();actual.RefreshTreasures();
            Require(first.SequenceEqual(actual.TreasureSummaryDatum),"Clean refresh retains the original row objects.");
            for(int i=0;i<180;i++){
                int x=ids[random.Next(ids.Length)],y=ids[random.Next(ids.Length)];
                Require(actual.CompareTreasure(x,y)==expected.CompareTreasure(x,y),"Original default treasure score, including two unowned items.");
                x=pieces[random.Next(pieces.Length)];y=pieces[random.Next(pieces.Length)];
                Require(actual.ComparePiece(x,y)==expected.ComparePiece(x,y),"Original single-precision fragment ratio and integer truncation.");
            }
            for(int i=0;i<12;i++){
                int id=ids[random.Next(ids.Length)];Set(id,1,i%2==0,i%7);
                actual.TreasureRefresh(left.GetItemById(id),i%2==0);expected.TreasureRefresh(right.GetItemById(id),i%2==0);
                int fragment=pieces[random.Next(pieces.Length)];long previous=left.GetItemAmount(fragment);Set(fragment,i*23,false,0);
                actual.ItemCountUpdate(left.GetItemById(fragment),previous);expected.ItemCountUpdate(right.GetItemById(fragment),previous);
                Require(added==originalAdded&&pieceEvents==originalPieceEvents,"Original add and piece invalidation callbacks preserve exact newness branches.");
                Equal(actual,expected);
            }
        }
    }

    private static IEnumerator CheckData(OfflineTreasurePromoteWindowView view,OfflineTreasurePanelServices rows,ItemContext items,
        OfflineMainlineProgressSession profile,OfflineTreasureCatalog rules,OfflineTreasureIconServices icons,int ordinary,int peer,int task,string saveRoot)
    {
        int adds=0;rows.OnTreasureAdd+=_=>adds++;
        var source=(D.ITreasurePanelDataSource)rows;
        var suit=rules.Suits.First(row=>row.Treasures.Length>=3&&row.Treasures.All(id=>icons.GetItemById(id)==null&&source.GetItemInfo(id).ElementType!=D.ElementType.None&&source.GetItemInfo(id).ElementType!=D.ElementType.Abyss));
        void Grant(int id,string key){Require(profile.ApplyInventoryTransaction(key,next=>{
            next.Player.Inventory.Add(new OfflineItemStack{ItemId=id,Count=1});next.Player.CharacterProperties.Treasures.Add(new OfflineCharacterTreasure{ClassId=id,Active=false,Star=0});
        }).IsApplied,"Commit a real newly obtained treasure to the isolated durable role.");rows.Synchronize();}
        Grant(suit.Treasures[0],"panel-data-first");rows.RefreshTreasures();
        Require(adds==1,"First actual refresh appends one element member and sends one row notification.");
        var datum=rows.TreasureSummaryDatum.First(row=>row.TitleKey==source.GetItemNameKey(suit.ClassId));
        Require(datum.Treasures.Count<=TreasureRowData.kCountPerRow&&datum.Treasures.Contains(suit.Treasures[0]),"Actual saved ownership exposes the complete source suit.");
        var before=SaveBytes(saveRoot);
        var root=rows.InstantiateItem(Resources.Load<GameObject>("Treasure/NativePanelRows/TreasurePanelSuitItem"),view.Content.transform);
        ((RectTransform)root.transform).anchoredPosition=new Vector2(0,-900);
        var row=root.GetComponent<TreasureRow>();row.Init(datum);for(int i=0;i<4;i++)yield return null;
        var rowIcons=Field<List<ItemIconTreasurePanel>>(row,"mTreasurePanelItems");
        foreach(var icon in rowIcons)Visible((RectTransform)icon.Button.transform);
        var title=Field<Zjcs.Official.WorldUI.WorldMultiLanguageText>(row,"mTitle").GetComponent<TMPro.TMP_Text>();
        Require(title.text.Length>0&&title.text!=datum.TitleKey,"Actual suit name resolves the selected original language table.");
        string inactive=Resources.Load<OfflineTreasureSlotsAssets>("Treasure/NativePanelRows/OfflineTreasurePanelAssets").Text("treasure_common_unactivate");
        Require(inactive!="treasure_common_unactivate"&&rowIcons[0].GetComponentsInChildren<TMPro.TMP_Text>().Any(text=>text.text==inactive),
            "Actual newly obtained inactive treasure displays its original localized center hint.");
        yield return Capture("01-durable-player-suit-row");
        Require(before.All(pair=>SaveBytes(saveRoot).TryGetValue(pair.Key,out var value)&&value==pair.Value),"Reading and rendering a real grouped suit does not save.");
        int incoming=datum.Treasures.First(id=>icons.GetItemById(id)==null);
        int index=datum.Treasures.IndexOf(incoming);
        var clicks=new List<int>();items.Popup=(id,owner,required,callback)=>clicks.Add(id);
        Click(rowIcons[0].Button);Click(rowIcons[index].Button);
        Require(clicks.SequenceEqual(new[]{datum.Treasures[0],incoming}),"Actual saved-player row dispatches owned and unowned detail requests through native button raycasts.");
        Grant(incoming,"panel-data-second");for(int i=0;i<3;i++)yield return null;
        Require(adds==2&&rowIcons[index].myItemData!=null&&rowIcons[index].myInfo.ClassId==incoming,
            "Actual durable addition refreshes the already rendered original unowned icon.");
        Require(rowIcons[index].GetComponentsInChildren<TMPro.TMP_Text>().Any(text=>text.text==inactive),
            "The real add event updates the source inactive hint using the same language owner.");
        rows.Synchronize();Require(adds==2,"Unchanged save synchronization never repeats original add events.");
        yield return Capture("02-durable-player-row-added");
        Object.Destroy(root);yield return null;
        rows.RefreshTreasures();int piece=rules.GetTreasure(ordinary).TreasurePieceId;
        Require(rows.TreasurePiecesDatum.Contains(piece),"Real player fragments enter the original sorted piece list.");
        long total=source.GetTotalPieceRequirement(piece);
        Require(total==new OfflineTreasureCostRules(rules,id=>(int)source.GetItemInfo(id).Quality).GetUpgradeMaterials(ordinary,-1,rules.GetTreasure(ordinary).StarMax)[piece],
            "Fragment ordering uses the whole source upgrade interval, independently of current star.");
        var pieceRoot=rows.InstantiateItem(Resources.Load<GameObject>("Treasure/NativePanelRows/TreasurePanelTreasurePiece"),view.Content.transform);
        ((RectTransform)pieceRoot.transform).anchoredPosition=new Vector2(0,-150);pieceRoot.GetComponent<TreasurePieceTabItem>().Init(piece);
        for(int i=0;i<4;i++)yield return null;yield return Capture("03-durable-player-piece-row");
        before=SaveBytes(saveRoot);Object.Destroy(pieceRoot);yield return null;
        string savedRows=Rows(rows.TreasureSummaryDatum);int[] savedPieces=rows.TreasurePiecesDatum.ToArray();
        int refreshListeners=Field<Delegate>(icons,"OnTreasureRefresh")?.GetInvocationList().Length??0;
        rows.Dispose();
        Require((Field<Delegate>(icons,"OnTreasureRefresh")?.GetInvocationList().Length??0)==refreshListeners-1,"Panel owner releases its saved-player refresh subscription.");
        profile.Reload();using(var reopened=new OfflineTreasurePanelServices(profile,rules,icons,(prefab,parent)=>throw new Exception("Read-only reopen must not instantiate UI."))){
            reopened.RefreshTreasures();Require(Rows(reopened.TreasureSummaryDatum)==savedRows&&reopened.TreasurePiecesDatum.SequenceEqual(savedPieces),"Cold saved-player projection restores source grouping and fragment order.");
        }
        var after=SaveBytes(saveRoot);Require(before.Count==after.Count&&before.All(pair=>after.TryGetValue(pair.Key,out var value)&&value==pair.Value),"Read-only reopen and owner cleanup do not write the isolated durable save.");
    }
}
