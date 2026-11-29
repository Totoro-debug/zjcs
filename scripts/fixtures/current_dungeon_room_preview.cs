    static void RenderRoomPreview(GameObject actualRoom,Camera camera,RenderTexture texture,string work)
    {
        var preview=new GameObject("Actual current native room close view",typeof(RectTransform),typeof(Canvas)).GetComponent<Canvas>();
        preview.renderMode=RenderMode.ScreenSpaceCamera;preview.worldCamera=camera;preview.planeDistance=10;preview.sortingOrder=100;
        var item=Object.Instantiate(actualRoom,preview.transform,false);item.SetActive(true);
        var rect=(RectTransform)item.transform;rect.anchorMin=rect.anchorMax=new Vector2(.5f,.5f);rect.anchoredPosition=Vector2.zero;
        rect.localRotation=Quaternion.identity;rect.localScale=Vector3.one*2.5f;
        var view=item.GetComponent<Zjcs.Official.WorldUI.WorldDailyDungeonRoomItem>();
        Require(view&&view.IconImage&&view.IconImage.sprite&&view.FrameImage&&view.FrameImage.sprite,"actual current room render bindings");
        Capture(camera,texture,work,"current-dungeon-native-room-selected.png");
        preview.gameObject.SetActive(false);Object.Destroy(preview.gameObject);
        Debug.Log("Current native room actual selected widget rendered for visual inspection.");
    }
