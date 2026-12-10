# 伙伴索引、好感与餐桌通话

[主城与建筑索引](../city-and-home.md) · [总索引](../../README.md)

状态为部分完成。

名册涵盖普通伙伴、可结识的商人与导师、星神及联动伙伴，并保留两条关闭培养的角色记录。地图探索首领的助战入口见 [NPC 助战](../../combat/npc-assistance.md)。

[逐位伙伴索引](#逐位伙伴索引) · [结识与名册](#结识与名册) · [好感送礼与加成](#好感送礼与加成) · [餐桌通话](#餐桌通话) · [战斗属性与技能](#战斗属性与技能)

## 结识与名册

名册既有列表沿[当前完整子树](../../../assets/reference/current-reindexed-control-subtrees-source-manifest.json)维护；[适配目录](../../../assets/reference/current-partner-roster-adapter-source-manifest.json)关联当前列表、规则和文案。完整字段与实际引用一致时保留本地载荷及加载身份。

[完整详情窗口](../../../assets/reference/current-partner-detail-window-prefab-source-manifest.json)已同步当前原生组件、字体绑定、文字及布局，保留既有资源身份；四个页签、立绘、赠礼和奖励保存、全屏查看及关闭重开经过隔离原生流程验证。外部次级弹窗与 Windows Player 的完整入口流程仍独立验证。

完整详情窗口的[加载目录](../../../assets/reference/current-partner-detail-window-adapter-source-manifest.json)沿当前窗口和官方简中文案维护，保留已有字段、文本键及资源身份。

卡片、详情属性条目组、通话回放条目及星神卡片组按[当前完整原生内容](../../../assets/reference/current-partner-secondary-prefabs-source-manifest.json)维护；字段与实际引用目标一致时沿用已有载荷和加载身份，配套素材与规则分别核对。

完整详情窗口中已安装的赠礼图标沿[当前完整字段对应](../../../assets/reference/current-reindexed-recovered-prefabs-source-manifest.json)维护，保留原载荷、字段和资源身份。

星神的[既有加载目录](../../../assets/reference/current-partner-star-god-catalog-source-manifest.json)按当前伙伴与地区配置、官方文案及图片来源维护，保留原角色选择、引用字段和加载身份。

伙伴主窗口使用[当前原生层级](../../../assets/reference/current-partner-panel-prefab-source-manifest.json)，移除官方已取消的泛光组并保留其余绑定；名册、空通话页和星神页切换、关闭重开、受限页签回退及红点显示已经实际验证。角色预览与通话播放分别核对。

主窗口的[加载目录](../../../assets/reference/current-partner-panel-adapter-source-manifest.json)关联当前窗口、官方文案及音效，保留原有字段和加载身份。

- 详情页分别记录名册显示、等待结识与实际结识条件。创角和读档后按原条件补查未结识的自动伙伴。星神从独立入口展示。伙伴卡片、档案和称谓已接入本地流程，称谓通过原字符与长度校验后保存。
- 「部分完成」表示已有本地接入，单个伙伴从结识到展示、送礼、通话分支、回看、跨日与冷读恢复的 Windows Player 流程待验证。「暂停开放」沿用已确认的联动范围。见[离线政策](../../common/offline-access.md#暂不开放的联动活动及伙伴)。
- 伙伴界面中的玩家模型复用经核验的场景占位贴图，High 贴图、染色图及加载映射按固定来源更新。NPC 与职业图像共用原生资源。见[贴图来源](../../../assets/reference/partner-ui-high-textures-source-manifest.json)与[战斗表现约定](../../combat/battle-execution.md#表现与恢复)。
- NPC 模型初始动画已按[当前官方配置](../../../assets/reference/current-npc-initial-animations-source-manifest.json)接入共用查询与播放模块，正式详情与[委托详情](../../maps/tasks.md)复用同一模型服务；受影响模型的原生动画及资源释放已通过运行检查。
- 原生 UI 动画的轨道、序列、完成事件及恢复逻辑已提取为共用模块，伙伴接口继续复用，角色和武器预览分别保留正式模块的零混合边界与物理解算。已通过真实骨骼的逐帧姿态、混合打断、事件及物理时钟对照；各建筑的完整界面与功能仍按所属页面验收。
- 既有伙伴名册条目的入场片段按[当前曲线来源](../../../assets/reference/current-existing-ui-clip-weights-source-manifest.json)维护完整原生权重，保持既有动画格式、轨道与资源身份。
- 伙伴详情与好感界面的既有属性条目按[当前原生引用来源](../../../assets/reference/current-884-index-shifted-ui-prefabs-source-manifest.json)维护；完整字段与引用对象一致，保留已有资源标识。
- 详情属性面板按[当前组件结构](../../../assets/reference/current-partner-property-prefab-source-manifest.json)移除官方已取消的泛光组件，沿用布局和加载身份；属性显示、古遗物增量、收藏／取消收藏与存档恢复及按钮路由已在隔离原生流程中验证。
- 详情的[区域立绘配置](../../../assets/reference/current-partner-region-images-source-manifest.json)与伙伴表统一使用固定来源，保留原资源引用与区域选择顺序，避免配置来源版本不一致导致初始化失败。
- 既有名册、档案、通话、好感及送礼界面使用[当前官方中文目录](../../../assets/reference/current-partner-text-catalogs-source-manifest.json)，保留已有文本键与读取格式；通话读取器的来源检查与目录版本同步。
- 既有名册、成就、档案、好感、送礼和通话奖励的[图片加载目录](../../../assets/reference/current-image-resource-catalogs-source-manifest.json)按当前官方路径、地址及载荷来源维护；保留原条目、本地 GUID 和已有名称别名，不扩展未使用图片。
- 通话规则、好感预览及送礼配置的[本地引用目录](../../../assets/reference/current-reference-only-catalogs-source-manifest.json)已关联各自当前载荷凭据，保留既有字段及资源身份；其他仍含旧预制体的目录继续独立维护来源。
- 赠礼和详情属性的[加载目录](../../../assets/reference/current-partner-property-gift-adapters-source-manifest.json)已关联当前子树和配套文案、图片、字体及物品配置，沿用原有字段和加载身份。
- 通话奖励使用的[灰色标记附件](../../../assets/reference/current-partner-got-gray-prefab-source-manifest.json)完整原生层级和字段与当前来源一致，外部依赖变化已排除实际引用，保留本地载荷、图片引用与 GUID。
- 好感预览窗口的[既有适配目录](../../../assets/reference/current-home-partner-adapter-catalogs-source-manifest.json)关联当前窗口、遮罩、材质及点击音效，保留原有对象引用和事件绑定。
- 伙伴界面已使用的共用红点图按[当前原生配置](../../../assets/reference/current-partner-tipdot-graphs-source-manifest.json)维护；完整节点内容与图内引用均一致时保留本地载荷、类型映射和资源身份，节点的运行规则仍归相应功能模块。 [目录定义](../../../assets/reference/current-partner-tipdot-catalog-source-manifest.json)沿当前配置维护，保留原条目顺序及空引用，不接入新增未使用定义。
- 既有送礼、好感及输入弹窗图片按固定来源替换，保留序列化格式与引用身份。见[送礼图片](../../../assets/reference/current-partner-gift-controller-source-manifest.json)、[好感图片](../../../assets/reference/current-partner-friendship-dialog-source-manifest.json)、[输入弹窗图片](../../../assets/reference/current-partner-input-dialog-source-manifest.json)及[主题 NPC 图片](../../../assets/reference/battle-animation/current-theme-npc-images-source-manifest.json)。图片来源不代表对应控制逻辑和完整交互已迁移。
- 既有伙伴原生战斗动画片段与当前来源一致，保留原有 GUID、路径及消费方式；见[动画来源](../../../assets/reference/current-partner-animations-source-manifest.json)和[同名片段的对象绑定](../../../assets/reference/current-partner-shared-animations-source-manifest.json)。此范围不包含骨骼和控制器的整体替换。
- 既有原生战斗控制器已按当前来源绑定完整片段引用，保留原 GUID、加载入口及序列化布局；见[控制器来源](../../../assets/reference/current-partner-controllers-source-manifest.json)。保留的共用底模控制器与片段复用正式 NPC 模块的当前载荷，沿既有伙伴 GUID 绑定，见[共用动画来源](../../../assets/reference/current-partner-shared-battle-animators-source-manifest.json)。骨骼与其他表现资源仍沿各自清单维护。
- 既有立绘材质按当前官方配置更新着色器、关键词及参数，保留原有材质格式和引用身份，见[立绘材质来源](../../../assets/reference/current-partner-portrait-materials-source-manifest.json)；对应原生着色器使用[当前 Windows 载荷](../../../assets/reference/current-installed-native-shaders-source-manifest.json)。
- 官方重新分配共享包的既有材质和纹理，沿原生对象引用核对来源，保持本地格式与 GUID；见[共享包重排来源](../../../assets/reference/current-relocated-partner-materials-source-manifest.json)。
- 伙伴界面已安装的同格式图集副本按[当前图集副本来源](../../../assets/reference/current-partner-atlas-duplicates-source-manifest.json)同步实际纹理载荷；尺寸变化的图集保留待验证，不按同格式直接替换。

既有战斗外观的图集、低清纹理加载器及本地纹理目录按[当前绑定来源](../../../assets/reference/battle-animation/current-partner-appearance-bindings-source-manifest.json)逐项核对完整官方字段及实际原生对象／本地 GUID，保留现有绑定格式；纹理、材质、骨骼及共享管理配置分别维护来源。

既有独立动态立绘数据包按[当前资源来源](../../../assets/reference/current-partner-portrait-resources-source-manifest.json)同步骨骼、图集、材质配置及加载身份，继续使用原生纹理和已有延迟加载入口；只处理已安装的伙伴选择。

玩家立绘摄影棚的完整官方输入与当前来源一致，按[当前绑定](../../../assets/reference/current-additional-identical-prefab-inputs-source-manifest.json)保留原预制体和资源身份；[摄影参数与层级目录](../../../assets/reference/current-portrait-studio-data-source-manifest.json)完整对应当前字段和实际精灵引用，沿用已有格式，层级来源版本配套同步。角色载荷单独维护来源。

详情模型的[骨骼与图集绑定](../../../assets/reference/current-partner-detail-wrappers-source-manifest.json)按当前原生混合时长、拆分动画配置、实际图集页及有序材质引用维护，保留既有绑定格式、资源 GUID 和查询别名。动画与图集页限定为已有载荷实际使用的范围；所引用的图片、材质和载荷分别维护来源。

新版图集分离出的[必要纹理与材质](../../../assets/reference/current-partner-detail-required-dependencies-source-manifest.json)沿原生资源格式补齐，并对[对应骨骼和图集重绑](../../../assets/reference/current-partner-detail-required-bindings-source-manifest.json)。共享纹理通过既有规范资源引用，保留其他消费者的文件与绑定。

通用 NPC 模型的[高清加载器](../../../assets/reference/current-partner-detail-high-loader-source-manifest.json)沿当前占位纹理、图集及按需加载 GUID 绑定；保持延迟请求，不预先转换未使用的高清图片。

## 好感送礼与加成

好感预览的[原生窗口](../../../assets/reference/current-partner-friendship-window-prefab-source-manifest.json)及[面板副本](../../../assets/reference/current-partner-friendship-dialog-prefab-source-manifest.json)保留各自资源标识和动画绑定；新版组件结构已通过显示、滚动与关闭流程验证。

详情送礼区域使用[当前原生子树](../../../assets/reference/current-partner-gift-prefab-source-manifest.json)，沿用布局和加载身份；赠礼选择、物品扣除与好感变化、隔离存档恢复和失败回滚、等级限制及溢出确认已通过实际流程验证。完整窗口及外部弹窗分别验证。

档案独立区域使用[当前原生子树](../../../assets/reference/current-partner-profile-prefab-source-manifest.json)，保留布局与加载身份；章节切换、滚动、奖励领取及失败回滚与重试、隔离读档恢复已经实际验证。

档案区域的[加载目录](../../../assets/reference/current-partner-profile-adapter-source-manifest.json)关联当前子树与配套素材，保留原引用字段和加载身份。

成就独立区域按[当前原生子树](../../../assets/reference/current-partner-achievement-prefab-source-manifest.json)同步组件与字体、文字，保留加载身份；五行排序、状态颜色、奖励点击与存档失败回滚、重试、恢复以及普通／星神奖励独立性已经实际验证。

成就区域的[加载目录](../../../assets/reference/current-partner-achievement-adapter-source-manifest.json)关联当前子树与配套素材，保留原引用字段和加载身份。

伙伴及共用属性窗口实际读取的属性字段和未变化的词条图标按[当前属性来源](../../../assets/reference/current-partner-property-ui-projections-source-manifest.json)维护；格式变化的词条单独迁移。

- 送礼经验使用礼物基础经验与伙伴偏好倍率，默认倍率为 1。超过全局最高好感时，经原确认后保留溢出经验。
- 送礼界面既有文案取[当前官方中文](../../../assets/reference/current-partner-gift-texts-source-manifest.json)，保持已有文本键、JSON 格式和资源身份。
- 好感等级 1–10 需存档阶位 1，11–40 需阶位 4，之后每 10 级提高一个阶位，91–100 级需阶位 10。星神所需累计经验为普通曲线的三倍。完整阈值见[好感配置](../../../unity/Assets/Official/Partners/partner-rules.json)。
- 详情列出各项好感属性首次生效的等级与满级数值。中间等级按原属性组读取。激活绑定古遗物后，按其品质倍率增加对应的好感属性，每项增量取整。见[好感及天赋属性](../../../unity/Assets/Official/Partners/partner-properties.json)与[古遗物](relics.md)。

## 餐桌通话

通话窗口使用[当前原生面板](../../../assets/reference/current-partner-dialogue-panel-prefab-source-manifest.json)，保留资源标识及动画绑定；新版组件结构已通过选项输入和隔离存档流程验证。

- 打开伙伴页时依原顺序检查未开始且可解锁的通话。通话日界固定 UTC+8，每位伙伴每日可开启 1 段标记为限次的通话。奖励与历史同笔保存，回看不重复发奖。见[餐桌](../buildings/dining-table.md)与[刷新约定](../../common/refresh-time.md)。
- 详情按官方配置顺序记录解锁条件、前置通话、剧情台词节选、选项及各节点奖励。配置以固定来源为准，与本地播放载荷存在差异的通话在对应详情标明。现有对话播放已接音频，静态超链接交互待实现。

伙伴对话条件使用的既有地图进度及女神信息按[当前地图来源](../../../assets/reference/partner-conversation-world-source-manifest.json)维护。

## 战斗属性与技能

战斗表首列采用官方战斗阶位编号与等级区间。伙伴以所处区间的属性组、职业系数、额外属性和技能计算战斗属性。未列出的系数沿用该组基础值。技能栏中的 R 是装备技能时采用的阶级，技能等级由伙伴等级加配置修正得到。剧情模板单列。单机助战资格、等级与阶位投影见 [NPC 助战](../../combat/npc-assistance.md)，委派见[伙伴旅行](../../travel-notes/partner-travel.md)。

配置、等级属性、通话、战斗和角色简中名称均按固定来源 `911_156995` 核对。见[伙伴配置来源](../../../assets/reference/partner-rules-source-manifest.json)、[属性来源](../../../assets/reference/partner-properties-source-manifest.json)与[详情来源](../../../assets/reference/partner-details-source-manifest.json)。

## 逐位伙伴索引

### 序章与联动伙伴

| 伙伴 ID | 伙伴名称 | 是否完成 |
| ---: | --- | --- |
| 8401 | [薇兰](partners/8401.md) | 部分完成 |
| 8402 | [绯乐](partners/8402.md) | 部分完成 |
| 8416 | [神秘商人](partners/8416.md) | 部分完成 |
| 10112 | [绮梦巡礼·绯乐](partners/10112.md) | 部分完成 |
| 10113 | [苍辉幻乐·薇兰](partners/10113.md) | 部分完成 |
| 11001 | [和真](partners/11001.md) | 部分完成 |
| 11002 | [阿克娅](partners/11002.md) | 部分完成 |
| 11003 | [达克妮斯](partners/11003.md) | 部分完成 |
| 11004 | [惠惠](partners/11004.md) | 部分完成 |
| 11005 | [洛天依](partners/11005.md) | 部分完成 |
| 11006 | [言和](partners/11006.md) | 部分完成 |
| 11007 | [小黑](partners/11007.md) | 部分完成 |
| 11008 | [无限](partners/11008.md) | 部分完成 |
| 11009 | [鹿野](partners/11009.md) | 部分完成 |
| 11010 | [哪吒](partners/11010.md) | 部分完成 |
| 11011 | [伍六七](partners/11011.md) | 部分完成 |
| 11012 | [梅花十三](partners/11012.md) | 部分完成 |
| 11013 | [鸡大保](partners/11013.md) | 部分完成 |
| 11014 | [何大春](partners/11014.md) | 部分完成 |
| 11015 | [利姆鲁](partners/11015.md) | 暂停开放 |
| 11016 | [米莉姆](partners/11016.md) | 暂停开放 |
| 11017 | [朱菜](partners/11017.md) | 暂停开放 |
| 11018 | [红丸](partners/11018.md) | 暂停开放 |
| 11019 | [后藤独](partners/11019.md) | 暂停开放 |
| 11020 | [伊地知虹夏](partners/11020.md) | 暂停开放 |
| 11021 | [山田凉](partners/11021.md) | 暂停开放 |
| 11022 | [喜多郁代](partners/11022.md) | 暂停开放 |
| 11024 | [至尊宝](partners/11024.md) | 部分完成 |
| 11025 | [紫霞仙子](partners/11025.md) | 部分完成 |
| 11026 | [孙悟空](partners/11026.md) | 部分完成 |
| 11027 | [唐三藏](partners/11027.md) | 部分完成 |
| 11033 | [信号员·洛天依](partners/11033.md) | 部分完成 |
| 11038 | [九月](partners/11038.md) | 部分完成 |
| 11039 | [敖烈](partners/11039.md) | 部分完成 |
| 11040 | [小玉](partners/11040.md) | 部分完成 |
| 11041 | [哪吒](partners/11041.md) | 部分完成 |
| 11042 | [宙斯](partners/11042.md) | 部分完成 |

### 森之国

| 伙伴 ID | 伙伴名称 | 是否完成 |
| ---: | --- | --- |
| 8404 | [村长](partners/8404.md) | 部分完成 |
| 8406 | [赫密斯](partners/8406.md) | 部分完成 |
| 8407 | [克萝尔](partners/8407.md) | 部分完成 |
| 8408 | [秦](partners/8408.md) | 部分完成 |
| 8409 | [基利安](partners/8409.md) | 部分完成 |
| 8411 | [森森](partners/8411.md) | 部分完成 |
| 10109 | [幻梦魔女·克萝尔](partners/10109.md) | 部分完成 |
| 10110 | [星霜老人·村长](partners/10110.md) | 部分完成 |
| 10111 | [星霜之愿·森森](partners/10111.md) | 部分完成 |
| 10114 | [佩萝](partners/10114.md) | 部分完成 |
| 10412 | [跃动·秦](partners/10412.md) | 部分完成 |

### 山之国

| 伙伴 ID | 伙伴名称 | 是否完成 |
| ---: | --- | --- |
| 8421 | [卡尔](partners/8421.md) | 部分完成 |
| 8422 | [梅克娜](partners/8422.md) | 部分完成 |
| 8423 | [妮娜](partners/8423.md) | 部分完成 |
| 8424 | [米特](partners/8424.md) | 部分完成 |
| 8427 | [帕鲁](partners/8427.md) | 部分完成 |
| 10206 | [制胜·卡尔](partners/10206.md) | 部分完成 |

### 泽之国

| 伙伴 ID | 伙伴名称 | 是否完成 |
| ---: | --- | --- |
| 8438 | [大泽荣一](partners/8438.md) | 部分完成 |
| 8439 | [花山铃](partners/8439.md) | 部分完成 |
| 8440 | [十兵卫](partners/8440.md) | 部分完成 |
| 8441 | [未央](partners/8441.md) | 部分完成 |
| 8442 | [终末](partners/8442.md) | 部分完成 |
| 10306 | [落樱·花山铃](partners/10306.md) | 部分完成 |

### 龙之国

| 伙伴 ID | 伙伴名称 | 是否完成 |
| ---: | --- | --- |
| 8451 | [惠](partners/8451.md) | 部分完成 |
| 8452 | [茗](partners/8452.md) | 部分完成 |
| 8453 | [岁末](partners/8453.md) | 部分完成 |
| 8454 | [无忌](partners/8454.md) | 部分完成 |
| 8455 | [姜旺](partners/8455.md) | 部分完成 |
| 10408 | [裁红贺新·茗](partners/10408.md) | 部分完成 |
| 10409 | [燃灯福使·岁末](partners/10409.md) | 部分完成 |
| 10410 | [千灯福愿·姜旺](partners/10410.md) | 部分完成 |
| 10411 | [桃夭](partners/10411.md) | 部分完成 |

### 羽之国

| 伙伴 ID | 伙伴名称 | 是否完成 |
| ---: | --- | --- |
| 10501 | [格鲁德](partners/10501.md) | 部分完成 |
| 10502 | [阿斯特丽德](partners/10502.md) | 部分完成 |
| 10503 | [西尔维娅](partners/10503.md) | 部分完成 |
| 10504 | [伊丝娜](partners/10504.md) | 部分完成 |
| 10505 | [芙蕾雅](partners/10505.md) | 部分完成 |
| 10506 | [奥菲莉娅](partners/10506.md) | 部分完成 |
| 10507 | [维迦尔](partners/10507.md) | 部分完成 |

### 哈帕迪

| 伙伴 ID | 伙伴名称 | 是否完成 |
| ---: | --- | --- |
| 10601 | [莉莉](partners/10601.md) | 部分完成 |
| 10602 | [迷因](partners/10602.md) | 部分完成 |
| 10603 | [比尔](partners/10603.md) | 部分完成 |
| 10604 | [卢瑟](partners/10604.md) | 部分完成 |
| 10605 | [爱丽丝](partners/10605.md) | 部分完成 |
| 10606 | [德雷克](partners/10606.md) | 部分完成 |
| 10607 | [瑞文](partners/10607.md) | 部分完成 |
| 10608 | [朵菈](partners/10608.md) | 部分完成 |
| 10611 | [名称待核对（10611）](partners/10611.md) | 部分完成 |

### 伊格尼斯

| 伙伴 ID | 伙伴名称 | 是否完成 |
| ---: | --- | --- |
| 10701 | [伊米尔](partners/10701.md) | 部分完成 |
| 10702 | [斯卡蒂](partners/10702.md) | 部分完成 |
| 10703 | [苏尔特](partners/10703.md) | 部分完成 |
| 10704 | [夏尔](partners/10704.md) | 部分完成 |
| 10705 | [卡珊德拉](partners/10705.md) | 部分完成 |
| 10706 | [莱克斯](partners/10706.md) | 部分完成 |
| 10707 | [狼焰](partners/10707.md) | 部分完成 |
| 10708 | [伊米尔](partners/10708.md) | 部分完成 |
| 10709 | [铁疙瘩](partners/10709.md) | 部分完成 |

### 艾珀希

| 伙伴 ID | 伙伴名称 | 是否完成 |
| ---: | --- | --- |
| 10801 | [天成](partners/10801.md) | 部分完成 |
| 10802 | [红玉](partners/10802.md) | 部分完成 |
| 10803 | [汐汐](partners/10803.md) | 部分完成 |
| 10804 | [凉](partners/10804.md) | 部分完成 |
| 10805 | [千夏](partners/10805.md) | 部分完成 |

### 诺瓦

| 伙伴 ID | 伙伴名称 | 是否完成 |
| ---: | --- | --- |
| 10806 | [露希尔](partners/10806.md) | 部分完成 |
| 10902 | [塔克](partners/10902.md) | 部分完成 |
| 10903 | [莱伊](partners/10903.md) | 部分完成 |
| 10904 | [U-273](partners/10904.md) | 部分完成 |
| 10905 | [海伦娜](partners/10905.md) | 部分完成 |
| 10906 | [黛西&格雷姆](partners/10906.md) | 部分完成 |
| 10914 | [露希尔](partners/10914.md) | 部分完成 |

既有伙伴战斗骨骼包及其原始骨骼、图集文本、骨骼 JSON 和区域 JSON 按[当前完整内容来源](../../../assets/reference/battle-animation/current-partner-skeleton-packets-source-manifest.json)逐项核对。内容相同时保留载荷、GUID 与消费者兼容标签，当前输入来源单独记录；目录的其他字段和渲染依赖分别维护。

伙伴技能中嵌入的角色骨骼按[当前技能资源来源](../../../assets/reference/battle-animation/current-partner-skill-skeleton-source-manifest.json)绑定，保留现有层级和材质，按原始资源引用调整序列化索引。

既有伙伴生成及死亡视图按[当前角色视图来源](../../../assets/reference/battle-animation/current-partner-role-views-source-manifest.json)维护，沿用原生演出和延迟配置；生成预制体按[当前资源来源](../../../assets/reference/battle-animation/current-partner-generation-prefab-source-manifest.json)保留相同对象和本地标识。

详情页既有未分段模型包按[当前完整骨骼来源](../../../assets/reference/current-partner-detail-skeleton-packets-source-manifest.json)核对原始骨骼、图集区域及缩放，并确认本地数据资产到包文件的 GUID 绑定。内容相同时保留载荷与消费者兼容标签；分段动画及其他资源目录中的绑定分别核对，其他数据资产字段及渲染依赖继续按各自来源维护。

[其他目录中的骨骼包绑定](../../../assets/reference/current-partner-detail-additional-skeleton-packets-source-manifest.json)沿相同完整内容约定处理。已有分段骨骼包按[实际共用分段表来源](../../../assets/reference/current-partner-detail-split-skeleton-packets-source-manifest.json)定位历史及当前原始对象，完整解析现有包已使用的动画与当前字符串池；新增未使用的片段不转换，完整骨骼或图集内容有变化的包另行替换。

骨骼包内容变化时，按[当前载荷替换来源](../../../assets/reference/current-partner-detail-selected-packets-source-manifest.json)区分格式与内容：包版本、Spine 版本、完整字段及类型结构、附件类型、图集页面和混合参数绑定一致时直接替换，保留本地 GUID、包头身份与消费者兼容标签。新字段、附件类型或页面绑定变化沿所属格式验证与依赖迁移路径处理，仍只转换已有包已用的分段动画。

分段动画沿原始提取选择，只合并既有包已用且属于所选 NPC 前缀的片段；基础动画取当前原始骨骼，共用表中的同名基础片段不覆盖个体骨骼的动画。

变更格式的共用模型骨骼包按[当前格式迁移来源](../../../assets/reference/current-partner-detail-format-changes-source-manifest.json)替换，沿既有模型及原图集绑定验证实际加载、动画、约束、渲染和纹理释放；新增未使用的分段动画与图集纹理不转换。共用物理通道保留混合、阻尼、惯性及质量的原始参数替换；质量按原值混合后取倒数，不对质量倒数直接插值。

详情模型的既有预制体按[当前完整相同输入](../../../assets/reference/current-identical-partner-detail-prefabs-source-manifest.json)保留相同的节点投影、渲染初始化和资源身份，处理约定见[官方来源](../../../assets/reference/SOURCES.md)。输入变化的预制体与其他外观依赖分别迁移。

原生材质引用发生移包的既有详情预制体，按[当前材质引用来源](../../../assets/reference/current-relocated-partner-prefab-materials-source-manifest.json)核对完整层级、字段及既有本地材质 GUID；已有材质已迁移且绑定正确时保留原预制体，处理约定见[官方来源](../../../assets/reference/SOURCES.md)。

详情预制体按[当前组件层级来源](../../../assets/reference/current-partner-detail-prefab-components-source-manifest.json)移除官方已删除的旧 Bloom 组件，保留其余原生节点、字段、引用与渲染初始化绑定；格式变化沿实际模型渲染、动画、立绘交互和纹理释放验证后迁移，处理约定见[官方来源](../../../assets/reference/SOURCES.md)。

伙伴的既有输入对话框沿[当前原生布局来源](../../../assets/reference/current-partner-input-dialog-prefab-source-manifest.json)迁移，保留输入、重置、提交、取消和关闭回调以及加载身份；层级与布局变化须完成原生交互和实际文字渲染验证后安装，其他界面和业务规则分别维护来源。

伙伴详情页已有原生角色资源目录按[当前目录来源](../../../assets/reference/current-partner-detail-actor-catalog-source-manifest.json)核对全部已接入的配置、加载器、预制体与贴图地址，Resources 动态加载同样对应实际当前原生对象和完整输出凭据。图集提取别名逐个关联现有当前副本，保留别名顺序、独立资源引用及既有角色范围；目录内容和格式相同时保留载荷。
