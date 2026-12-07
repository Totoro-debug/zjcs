# 家具装潢索引与公共规则

[总索引](../../README.md) · [主城与建筑索引](../city-and-home.md)

## 装潢目录

| 套装 | 装潢数 |
| --- | ---: |
| [星霜盛典](winter.md) | 8 |
| [灯明千霄](qianxiao.md) | 10 |
| [周年庆典](anniversary.md) | 12 |
| [大话西游](chinese-odyssey.md) | 12 |
| [非人哉](nonhuman.md) | 2 |
| [万圣节](halloween.md) | 14 |
| [非套装装潢](standalone.md) | 30 |

## 配置与套装归属

装潢 ID 是官方 `SkinItemId`，名称、品质取自同 ID 的物品配置。位置按家具、主题和环境的装潢槽记录，天气覆写使用同一个装潢 ID。套装归属按原预制体系列与活动来源整理，供文档查找。默认外观、跨主题使用的雪景，以及独立礼包或兑换外观归入非套装页。[装潢配置与获取来源凭据](../../../assets/reference/home-decoration-source-manifest.json)

## 获取与选用

默认外观随对应位置启用。非默认装潢读取角色持有的道具；家具选用还须满足对应建筑所有权。家具、主题、环境的列表顺序、默认项和选用校验共用固定来源配置，选用按角色与装潢位置保存，载入主城时恢复。[建筑管理](../buildings/management.md) · [配置来源](../../../assets/reference/home-rules-current-source-manifest.json)

原生面板区分已持有装潢的选用和指定物品的临时预览：选用成功后保存，预览仅改变显示，页面停用时按各位置当前保存的选用恢复。原始分类、条目、穿戴标记、新物品标记、循环滚动列表和开关动画由同一窗口会话管理，动态创建的对象在激活前绑定实际服务。[控制器来源](../../../assets/reference/home-decoration-source-manifest.json) · [会话服务来源](../../../assets/reference/home-decoration-session-source-manifest.json)

普通入口按背包中的装潢道具开放分类：家具、主题、环境分别要求至少一件类型 428、429、430 的道具；总入口要求其中任一类满足。默认外观可用不等于已持有该类道具。指定物品预览沿原生例外显示对应分类，不授予所有权。[分类开放配置来源](../../../assets/reference/home-rules-current-source-manifest.json)

正式主城入口已接入完整原生窗口，使用实际角色背包、存档、分类开放条件、场景输入令牌、红点与音效服务。编辑期间使用当前原生家园镜头、拖动和缩放调度，关闭后释放订阅并恢复主城镜头；头像等原有界面按窗口令牌隐藏和恢复。[当前镜头来源](../../../assets/reference/home-camera-current-source-manifest.json) · [窗口资源来源](../../../assets/reference/home-decoration-window-assets-source-manifest.json)

窗口沿用当前官方中文、原生图标、品质框和附件；缺省文字沿官方语言服务返回原键。图标保持原始 Sprite 几何、枢轴、UV 和采样参数，复用本地图像加载器。[图标资源来源](../../../assets/reference/home-decoration-icons-source-manifest.json) · [共用图标配置来源](../../../assets/reference/home-decoration-shared-icon-source-manifest.json)

角色复位与已有剧情共用原始动作图执行器、动画覆盖、地面锚点、方向及等待规则；装潢复位所需的循环站姿已绑定。宠物编辑动作已恢复原始配置，实际主城宠物实体仍待接入。[动作来源](../../../assets/reference/home-decoration-actor-actions-source-manifest.json) · [原生角色来源](../../../assets/reference/character-creation/home-native-player-source-manifest.json)

独立 Unity 已贯通实际主城中的床铺选用保存、未拥有皮肤的原生预览与退出恢复、角色复位、界面显隐、输入释放、重复进入和冷读恢复，并检查实际渲染。房屋本体、外观及外观的天气覆写已接入正式主城的原生模型切换，并核对隔离 Unity 中的预览、选用、恢复和实际画面。三类窗口的分类、选用与预览规则也已通过隔离整页验证。地面、远景及尚未接入的设施仍含提取图层，完整原生场景挂点、场景提示显隐、宠物、所有装潢与天气组合及 Windows Player 验证尚未完成；上述窗口接线不代表逐件装潢已完成。

天气按当前天气与所选装潢查找原始覆写，没有对应覆写时沿用通常造型。生产树与结缘树共用命运之树外观，修复资格和玩法分别核验。[主城场景](../city/scene.md) · [生产果树](../buildings/fruit-tree.md) · [结缘果树](../buildings/pet-tree.md)

家园外观共用配置已按固定来源完整迁移，保留拍照尺寸、编辑动作、天气月相、永夜设置及落叶外观映射，并复用原有资源标识、序列化字典和家园时间类型。落叶按果树外观、天气与序号查找；天气未匹配时取该组首个天气，果树外观未匹配时取首组首个天气，保留原始顺序。配置已通过 Unity 的完整字段导入、原始引用和查找边界检查；原生落叶模型与正式场景接线仍待完成。[共用外观配置来源](../../../assets/reference/home-skin-configuration-source-manifest.json)

官方阶梯礼包每档有独立次数上限，领完或购完前一档才开放下一档。各装潢页标明免费档、签到累计天数、战令等级或兑换条件；获取入口沿各自已确认的单机规则处理。[活动索引](../../activities/README.md) · [主题签到](../../settings/sign-ins.md) · [赛季商店](../../character/seasons.md#season-shop) · [商城与礼包](../../settings/commerce/commerce.md) · [离线开放条件](../../common/offline-access.md)

## 完成口径

每件装潢的“已完成”要求在 Windows Player 验证可用获取途径、选用、原生场景表现、原有设施交互与冷读恢复，并覆盖相关天气覆写。逐件状态依据现有实现和验证记录维护，已恢复资源、图层表现或独立 Unity 验证的范围写在实现要点中。[建筑完成口径](../buildings/management.md#原始描述与完成口径)
