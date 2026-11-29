using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using Cysharp.Threading.Tasks;
using TMPro;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.HomeCountControlsUI;
using Zjcs.Official.HomeCurrencyWindowsUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Zjcs.Official.WorldUI;
using Zjcs.Offline.State;
using Zjcs.Offline.World;
using Zjcs.Presentation.Home;
using Object=UnityEngine.Object;

public sealed class CurrentDungeonPurchaseRunner:MonoBehaviour
{
    public Action<string> Completed;int errors;
    void OnEnable()=>Application.logMessageReceived+=Observe;
    void OnDisable()=>Application.logMessageReceived-=Observe;
    void Observe(string message,string stack,LogType type){if(type==LogType.Error||type==LogType.Exception||type==LogType.Assert)errors++;}
    static void Require(bool value,string message){if(!value)throw new InvalidOperationException("Current purchase: "+message);}
    IEnumerator Start()
    {
        var routine=Check();while(true){bool next;try{next=routine.MoveNext();}catch(Exception error){Debug.LogException(error);Completed?.Invoke(error.ToString());yield break;}if(!next)break;yield return routine.Current;}
        Completed?.Invoke(errors==0?null:"Runtime errors: "+errors);
    }
    sealed class Muted:IProfessionSoundHost { public uint PostEvent(uint id,GameObject emitter)=>0; }
    IEnumerator Check()
    {
        string work=Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        var slots=new ProfileSlotCatalog(Path.Combine(work,"dungeon-purchase-profiles-"+Guid.NewGuid().ToString("N")));
        string slot=slots.CreateSlot();var module=DailyDungeonModule.Open(slots,slot);
        var camera=new GameObject("Muted native purchase camera").AddComponent<Camera>();camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=new Color(.08f,.1f,.14f);
        var texture=new RenderTexture(720,1280,24);camera.targetTexture=texture;camera.orthographic=true;camera.orthographicSize=960;
        camera.transform.position=new Vector3(0,0,-2000);camera.nearClipPlane=1;camera.farClipPlane=4000;
        var canvas=new GameObject("Native purchase canvas",typeof(RectTransform),typeof(Canvas)).GetComponent<Canvas>();
        canvas.renderMode=RenderMode.WorldSpace;canvas.worldCamera=camera;((RectTransform)canvas.transform).sizeDelta=new Vector2(1080,1920);
        var staging=new GameObject("Inactive purchase staging");staging.SetActive(false);
        var root=Object.Instantiate(Resources.Load<GameObject>("Dungeons/UI/DailyDungeonBuyCountDialog"),staging.transform,false);
        var font=Resources.Load<TMP_FontAsset>("Combat/FZY4K-Dynamic");
        Type languageType=AppDomain.CurrentDomain.GetAssemblies().Select(a=>a.GetType("Zjcs.Presentation.Home.DailyDungeonUiBindingModule")).Single(t=>t!=null);
        using(var language=(IDisposable)Activator.CreateInstance(languageType,new object[]{font}))
        {
            var textService=(ILocalizationTextService)languageType.GetField("languageTexts",BindingFlags.Instance|BindingFlags.NonPublic).GetValue(language);
            LanguageManager.Initialize(textService);
            foreach(var text in root.GetComponentsInChildren<WorldMultiLanguageText>(true))text.Localizer=key=>key.StartsWith("{")?key:textService.GetText(key,LanguageType.zh_CN);
            languageType.GetMethod("Apply").Invoke(language,new object[]{root,"DailyDungeonBuyCountDialog"});
            var muted=new Muted();foreach(var sound in root.GetComponentsInChildren<ButtonSound>(true))sound.ClickEvent.InstanceHost=muted;
            foreach(var sound in root.GetComponentsInChildren<PopupWindowSound>(true)){sound.ShowSound.InstanceHost=muted;sound.HideSound.InstanceHost=muted;}
            var view=root.GetComponent<OfficialDungeonPurchaseView>();var count=view.mSetCountSlider;
            var currency=new Currency(module.Catalog.settings.DailyDungeonBuyCostItemId,view.mCostMoneyContent.CostItemIcon.sprite);
            int buys=0,closed=0;long price=0;
            Action<long> refresh=value=>{
                price=module.Catalog.settings.DailyDungeonBuyCostCountList.Skip(module.Save.purchasedEntries).Take((int)value).Sum();
                view.mCostMoneyContent.Init(currency.Id,price);
            };
            var bars=new Bars();
            view.Bind(currency,bars,key=>textService.GetText(key,LanguageType.zh_CN),()=>{buys++;Require(module.TryPurchaseEntries("native-count-purchase",(int)count.CurrentCount,currency),"actual local purchase transaction");},()=>closed++);
            count.OnCurrentCountUpdate+=refresh;
            int limit=Math.Min(3,Math.Min(module.EntryAllowance().PurchaseRemaining,module.ClaimCapacity));Require(limit>=2,"current count purchase configuration");
            count.Init(1,limit,1,1);
            view.mTipText.Format("验证货币");view.mLimitText.Format(module.Save.purchasedEntries,module.Catalog.settings.DailyDungeonBuyCostCountList.Length);
            root.transform.SetParent(canvas.transform,false);root.SetActive(true);root.GetComponent<WorldPopupWindow>().Show();
            yield return new WaitForSeconds(.6f);yield return null;
            var barHandler=root.GetComponentInChildren<TopBarHandler>(true);
            var barSlot=(Transform)typeof(TopBarHandler).GetField("mSlot",BindingFlags.Instance|BindingFlags.NonPublic).GetValue(barHandler);
            Require(bars.Borrowed==1&&bars.Requested==1&&bars.Current.transform.parent==barSlot,"original currency bar borrowed into its native slot");
            Require(count.CurrentCount==1&&count.CurrentCountText.Text.Contains("1"),"native initial quantity formatting");
            count.AddBtn.onClick.Invoke();Require(count.CurrentCount==2,"native add button increments once");
            Require(view.mCostMoneyContent.CostItemCount==module.Catalog.settings.DailyDungeonBuyCostCountList.Take(2).Sum(),"native money content displays cumulative current prices");
            count.MinusBtn.onClick.Invoke();Require(count.CurrentCount==1,"native minus button decrements once");
            count.Slider.value=limit+10;Require(count.CurrentCount==limit,"native slider clamps upper bound");
            currency.Balance=0;refresh(count.CurrentCount);Require(view.mCostMoneyContent.CostText.Color==view.mCostMoneyContent.LackColor,"original insufficient currency color");
            currency.Balance=1000000;refresh(count.CurrentCount);Require(view.mCostMoneyContent.CostText.Color==view.mCostMoneyContent.EnoughColor,"original sufficient currency color");
            Canvas.ForceUpdateCanvases();Capture(camera,texture,Path.Combine(work,"current-dungeon-purchase.png"));
            long before=currency.Balance;int purchased=module.Save.purchasedEntries;int remaining=module.RemainEntries;
            view.mBuyBtn.onClick.Invoke();Require(buys==1&&currency.Balance==before-price&&module.Save.purchasedEntries==purchased+limit&&module.RemainEntries==remaining+limit,"actual current native buy control consumes exact cumulative price and grants claims");
            Require(!module.TryPurchaseEntries("native-count-purchase",limit,currency)&&currency.Balance==before-price,"same purchase receipt cannot charge twice");
            var restored=DailyDungeonModule.Open(slots,slot);Require(restored.Save.purchasedEntries==module.Save.purchasedEntries&&restored.RemainEntries==module.RemainEntries,"purchase counts survive actual cold save reload");
            view.mCostMoneyContent.ImageBtn.onClick.Invoke();Require(currency.Details==1,"native cost icon routes its detail action");
            var close=root.GetComponentInChildren<CloseWindowBtn>(true);close.myButton.onClick.Invoke();Require(closed==1,"actual original close component routes one local close");
            count.OnCurrentCountUpdate-=refresh;
            count.Init(0,0,0,1);Require(!count.Slider.interactable,"native zero range has no quantity operations");
            typeof(SetCountSlider).GetField("mZeroCountFormatKey",BindingFlags.Instance|BindingFlags.NonPublic).SetValue(count,"common_format_args1");
            count.Init(1,0,0,1);Require(count.CurrentCountText.Text.Contains("0")&&count.CurrentCountText.Text.Contains("color"),"current source configurable zero-quantity text");
            bool hidden=false;root.GetComponent<WorldPopupWindow>().Hide(()=>hidden=true);yield return new WaitForSeconds(.6f);
            Require(hidden&&!root.activeSelf&&bars.Returned==1,"original native hide clip completes and returns its borrowed currency bar");Object.Destroy(root);yield return null;
        }
        Object.Destroy(staging);Object.Destroy(canvas.gameObject);Object.Destroy(camera.gameObject);Object.Destroy(texture);
        Require(errors==0,"component runtime errors");Debug.Log("Current native purchase flow passed: original quantity controls, native currency/cost component, exact local cumulative purchase and receipt guard, cold save reload, native detail and close callbacks.");
    }
    static void Capture(Camera camera,RenderTexture texture,string path)
    {
        var previous=RenderTexture.active;camera.Render();RenderTexture.active=texture;
        var pixels=new Texture2D(texture.width,texture.height,TextureFormat.RGBA32,false);pixels.ReadPixels(new Rect(0,0,texture.width,texture.height),0,0);pixels.Apply();
        File.WriteAllBytes(path,pixels.EncodeToPNG());RenderTexture.active=previous;Object.Destroy(pixels);
    }
    sealed class Lease:IProfessionAssetOperation<Sprite>
    {public Lease(Sprite value)=>Result=value;public bool IsValid=>true;public int Status=>1;public Sprite Result{get;}public event Action<IProfessionAssetOperation<Sprite>> Completed{add{}remove{}}public void Dispose(){}}
    // External HUD service boundary; the production host supplies its complete
    // existing native currency bar. This fixture checks borrow/slot/return only.
    sealed class Bars:ITopBarManager
    {
        public int Borrowed,Returned,Requested;public TopBarItem Current;
        public TopBarItem BorrowTopBar(List<CurrencyItemData> data){Borrowed++;Requested=data.Count;return Current=new GameObject("External currency bar boundary",typeof(RectTransform),typeof(TopBarItem)).GetComponent<TopBarItem>();}
        public void ReturnTopBar(TopBarItem item){Returned++;Object.Destroy(item.gameObject);}
        public void UpdateTopBar(TopBarItem item,List<CurrencyItemData> data)=>throw new NotSupportedException();
    }
    // Controlled boundary for the component test. The real host binds its
    // existing OfflineHomeCurrencyWindowServices and inventory adapter.
    sealed class Currency:IHomeCurrencyWindowServices,IHomeCurrencyWindowPlayer,IDailyDungeonEconomyAdapter
    {
        public readonly int Id;readonly Sprite icon;public long Balance=1000000;public int Details;
        readonly HashSet<string> receipts=new HashSet<string>();
        public Currency(int id,Sprite sprite){Id=id;icon=sprite;}
        public bool Consume(string receipt,int itemId,long value){Require(itemId==Id,"cost item identity");if(Balance<value||!receipts.Add(receipt))return false;Balance-=value;return true;}
        public IHomeCurrencyWindowPlayer Player=>this;public int MoneyId=>1;public int DiamonId=>2;public int FlareStarId=>109;
        public HomeCurrencyPaySettings Pay=>throw new NotSupportedException();public Color White=>Color.white;public Color LightRed=>Color.red;
        public HomeCurrencyWindowItemInfo GetItemInfo(int id){Require(id==Id,"native cost service item");return new HomeCurrencyWindowItemInfo{Id=id,Name="验证货币",Icon="native-current-cost-icon"};}
        public IProfessionAssetOperation<Sprite> LoadSprite(string path){Require(path=="native-current-cost-icon","native cost icon request");return new Lease(icon);}
        public bool IconServiceAvailable=>true;public ItemIcon GetIcon(HomeCurrencyWindowItemInfo item,Transform slot)=>throw new NotSupportedException();public void RecycleIcon(ItemIcon item)=>throw new NotSupportedException();
        public QuickBuyInfo GetQuickBuyInfo(int id)=>throw new NotSupportedException();public long GetItemCountLimit(int id)=>throw new NotSupportedException();public string GetItemNameKey(int id)=>throw new NotSupportedException();
        public string QuickBuyLimitedCountTextKey(EQuickBuyRefreshType type)=>throw new NotSupportedException();
        public IDisposable SubscribeEnterNewDay(Action<HomeCurrencyEnterNewDay> action)=>throw new NotSupportedException();public IDisposable SubscribeAutoIncrease(Action<HomeCurrencyAutoIncreaseEvent> action)=>throw new NotSupportedException();
        public UniTask<bool> CheckBuyLimitCountItem(int id,long count)=>throw new NotSupportedException();public void PlayerQuickBuy(int id,long count)=>throw new NotSupportedException();public void PlayerDiamonChange(long count,Action success)=>throw new NotSupportedException();
        public void ShowLackOfItem(int id,long count,IWindowOperator owner)=>throw new NotSupportedException();public void ShowError(int error,string item)=>throw new NotSupportedException();public void SystemMessage(string text)=>throw new NotSupportedException();
        public void PopupItemDetail(IWindowOperator owner,int id,long count){Require(id==Id,"native detail item");Details++;}
        public void PopupConfirm(IWindowOperator owner,string key,Action confirm)=>throw new NotSupportedException();public void PopupDirectPay(IWindowOperator owner,Action initialized)=>throw new NotSupportedException();
        public void Close(GameObject window)=>throw new NotSupportedException();public void ClosePayMoneyChangeDialog()=>throw new NotSupportedException();public bool AwardServiceAvailable=>false;
        public void RegisterAwardHandler(Func<HomeCurrencyAwardMessage,bool> callback)=>throw new NotSupportedException();public void RemoveAwardHandler(Func<HomeCurrencyAwardMessage,bool> callback)=>throw new NotSupportedException();public bool IsPayAward(HomeCurrencyAwardMessage message)=>false;public void PopupAward(HomeCurrencyAwardMessage message)=>throw new NotSupportedException();
        public int Level=>1;public int SubRank=>0;public long GetItemAmount(int id){Require(id==Id,"native balance item");return Balance;}public bool HasItem(int id,long count)=>GetItemAmount(id)>=count;public bool IsBanCostItem(int id)=>false;
        public long QuickBuyGetItemBuyCount(int id,EQuickBuyRefreshType refresh)=>throw new NotSupportedException();public event Action<IProfessionItemData,long,object> OnItemCountUpdate{add{}remove{}}
    }
}
