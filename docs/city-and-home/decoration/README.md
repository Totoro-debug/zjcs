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

- 默认外观随对应位置启用。非默认装潢按角色持有道具，家具换装还要满足建筑所有权条件。已选外观按角色和装潢位置保存，载入主城时恢复。[建筑管理](../buildings/management.md)
- 官方装潢面板区分已持有装潢的选用与指定物品的临时预览：选用成功后保存；预览不保存，页面停用时按各预览位置当前保存的装潢恢复。[控制器来源](../../../assets/reference/home-decoration-source-manifest.json)
- 主城当前按提取数据生成装潢控件，已有已持有装潢的选用和保存流程；完整原生面板及控制器、指定物品预览、分类切换和退出恢复、镜头聚焦与返回、输入屏蔽及红点显隐仍待迁移和连贯验证。现有逐套选用与冷读检查不能证明上述原生链路完成。
- 固定来源的完整原生装潢面板、三类内容及共用条目层级已恢复并逐项核对原始字段；条目图标控制器已保留官方选中、穿戴标记及回收清理方法。[图标控制器来源](../../../assets/reference/home-decoration-item-icon-source-manifest.json) 其余运行脚本、完整资源绑定和主城接入仍待完成，图标的原生显示与回收仍需运行验证。
- 装潢条目已保留官方选择资格、选中回调、穿戴状态及新获得标记的刷新和停用清理分支；家具、主题、环境子页签共用开关选择回调、分类红点汇总和停用注销，并保留各自物品类型、装潢位置、可穿戴资格判断及官方名称键，玩家查询与标记管理由所属窗口绑定。[条目与分类页签控制器来源](../../../assets/reference/home-decoration-items-source-manifest.json) 已核实规则分支及编译，角色会话接线和完整原生页面仍待运行验证。
- 装潢镜头控制已保留官方聚焦时序、滑条换算、缩放输入监听，以及停用时恢复位置、视野大小、拖动边界和方向的顺序，复用主城相机与输入接口。[镜头控制器来源](../../../assets/reference/home-decoration-view-source-manifest.json) 原生镜头配置已逐字段核对并绑定本地脚本；页面接入和连贯运行验证仍待完成。[配置来源](../../../assets/reference/home-decoration-view-config-source-manifest.json)
- 官方阶梯礼包每档有独立次数上限，领完或购完前一档才开放下一档。各装潢页标明免费档、签到累计天数、战令等级或兑换条件。单机活动、签到、赛季与兑换入口沿各自已确认的规则处理。[活动索引](../../activities/README.md) · [主题签到](../../settings/sign-ins.md) · [赛季商店](../../character/seasons.md#season-shop) · [商城与礼包](../../settings/commerce/commerce.md) · [离线开放条件](../../common/offline-access.md)
- 天气覆写按当前天气和所选装潢匹配预制体。没有对应覆写时，沿用所选装潢的通常造型。生产树和结缘树共用命运之树外观，修复资格和玩法分别核验。[主城场景](../city/scene.md) · [生产果树](../buildings/fruit-tree.md) · [结缘果树](../buildings/pet-tree.md)

## 完成口径

每件装潢的“已完成”要求在 Windows Player 验证可用获取途径、选用、原生场景表现、原有设施交互与冷读恢复，并覆盖相关天气覆写。逐件状态依据现有实现和验证记录维护，已恢复资源、图层表现或独立 Unity 验证的范围写在实现要点中。[建筑完成口径](../buildings/management.md#原始描述与完成口径)
