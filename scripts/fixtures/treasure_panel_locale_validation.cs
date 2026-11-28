private static IEnumerator Steps()
    {
        float deadline=Time.realtimeSinceStartup+15;
        while((Screen.width!=675||Screen.height!=1463)&&Time.realtimeSinceStartup<deadline)yield return null;
        Require(Screen.width==675&&Screen.height==1463,"Independent portrait render surface.");
        var language=Resources.Load<OfflineTreasureSlotsAssets>("Treasure/NativePanelRows/OfflineTreasurePanelAssets");
        Require(language&&language.Text("treasure_common_unactivate")=="点击激活","Selected source inactive text is packaged.");
        var canvas=new GameObject("Original hint component verification",typeof(RectTransform),typeof(Canvas));
        canvas.GetComponent<Canvas>().renderMode=RenderMode.ScreenSpaceOverlay;
        var slot=new GameObject("Icon attachment slot",typeof(RectTransform));slot.transform.SetParent(canvas.transform,false);
        var rect=(RectTransform)slot.transform;rect.sizeDelta=new Vector2(150,150);rect.anchoredPosition=Vector2.zero;
        var prefab=AssetDatabase.LoadAssetAtPath<GameObject>("Assets/Official/ProfessionUI/Native/Prefabs/UI/Item/Attachments/CenterHintContent.prefab");
        Require(prefab,"Actual original center-hint prefab is available.");
        var hint=Object.Instantiate(prefab,slot.transform,false);hint.SetActive(true);
        var label=hint.GetComponentInChildren<WorldMultiLanguageText>(true);
        Require(label,"Original hint references its original language control.");
        var font=AssetDatabase.LoadAssetAtPath<TMP_FontAsset>("Assets/Official/ProfessionUI/Native/TextMesh Pro/Assets/Fonts & Materials/FZY4K SDF - dynamic.asset");
        var face=AssetDatabase.LoadAssetAtPath<Font>("Assets/Official/ProfessionUI/Fonts/FZY4K.TTF");
        Require(font&&face,"Original font and source face are available without loading city catalogs.");
        typeof(TMP_FontAsset).GetField("m_SourceFontFile",BindingFlags.Instance|BindingFlags.NonPublic).SetValue(font,face);
        label.Localizer=language.Text;label.FontProvider=()=>font;
        var control=hint.GetComponent<ItemIconAttachmentHint>();
        Require(control,"Actual attachment controller is bound.");
        control.SetCenterHintObjActive(true);control.SetKey("treasure_common_unactivate");
        yield return null;Canvas.ForceUpdateCanvases();
        var text=label.GetComponent<TMP_Text>();text.ForceMeshUpdate();
        Require(label.Text=="点击激活"&&text.textInfo.characterCount==4,"Original attachment renders the selected Chinese text.");
        Require(text.textInfo.characterInfo.Take(4).All(character=>character.isVisible),"All four original Chinese glyphs generate visible geometry.");
        yield return Capture("01-original-inactive-hint-localized");
        control.SetCenterHintObjActive(false);Require(!label.gameObject.activeInHierarchy,"Original attachment hides its hint.");
        Object.Destroy(canvas);yield return null;
    }
