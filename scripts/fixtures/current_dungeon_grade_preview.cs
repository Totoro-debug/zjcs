    [Serializable] sealed class GradeDocument { public GradeStyles routeStyles; }
    [Serializable] sealed class GradeStyles { public GradeStyle[] grades; public GradeText[] texts; }
    [Serializable] sealed class GradeStyle { public int grade; public string key; public float[] color; }
    [Serializable] sealed class GradeText { public string key,value; }
    static void RenderGradePreview(Transform canvas,Camera camera,RenderTexture texture,string work)
    {
        var document=JsonUtility.FromJson<GradeDocument>(File.ReadAllText(Path.Combine(Application.streamingAssetsPath,"Dungeons/UI/official-bindings.json")));
        var prefab=Resources.Load<GameObject>("Dungeons/UI/DailyDungeonGradeItem");
        Require(prefab&&prefab.GetComponent<Zjcs.Official.WorldUI.WorldDailyDungeonGradeItem>(),"current generic native grade prefab");
        var native=prefab.GetComponent<Zjcs.Official.WorldUI.WorldDailyDungeonGradeItem>();
        Require(native.Image&&native.FillImage&&native.GradeText,"native serialized grade component references");
        var objects=new System.Collections.Generic.List<GameObject>();
        for(int i=0;i<document.routeStyles.grades.Length;i++)
        {
            var style=document.routeStyles.grades[i];
            var item=Object.Instantiate(prefab,canvas,false);objects.Add(item);
            var rect=(RectTransform)item.transform;rect.anchoredPosition=new Vector2((i%4-1.5f)*180,i<4?450:-450);
            var view=item.GetComponent<Zjcs.Official.WorldUI.WorldDailyDungeonGradeItem>();
            view.GradeText.Localizer=key=>document.routeStyles.texts.Single(row=>row.key==key).value;
            var color=new Color(style.color[0],style.color[1],style.color[2],style.color[3]);
            view.Init(color,style.key,style.grade!=0);
            Require(view.Image.color==color&&view.FillImage.color==color,"current native grade colors "+style.grade);
            Require(view.FillImage.gameObject.activeSelf==(style.grade!=0),"original grade fill visibility "+style.grade);
            Require(view.GradeText.Text==document.routeStyles.texts.Single(row=>row.key==style.key).value,"current native grade title "+style.grade);
            view.GradeText.GetComponent<TMPro.TMP_Text>().ForceMeshUpdate(true);
        }
        Capture(camera,texture,work,"current-dungeon-native-grades.png");
        foreach(var item in objects){item.SetActive(false);Object.Destroy(item);}
        Debug.Log("Current native dungeon grades passed: generic prefab, serialized native references, actual route widgets, eight original colors/titles and rendered grade states.");
    }
