# 日常副本公共规则

[日常副本索引](../dungeons.md) · [游记索引](../README.md) · [总索引](../../README.md)

## 入口与路线

日常副本和竞技场的部分既有控件已核对当前原生对象及引用，内容一致的控件保留现有资源身份。[来源凭据](../../../assets/reference/dungeon-ui/current-identical-prefab-graphs-source-manifest.json)

已有当前来源的副本原生依赖使用稳定的 `Dungeons/Native` 目录，旧版本目录名已移除，载荷、导入设置与 GUID 保持一致；当前输入及安装输出见[原生目录来源](../../../assets/reference/dungeon-ui/current-native-resource-directory-source-manifest.json)。旧载荷清理后的其他资源继续从当前来源接入，不由目录迁移视为完成。

既有副本页签的动画覆盖控制器按[当前覆盖来源](../../../assets/reference/current-tab-override-controllers-source-manifest.json)维护，片段键的对象身份沿[素材共用约定](../../asset-management.md#目录与版本管理)。

日常副本入口条目的既有布局和无匹配状态绑定按当前来源维护；游记主页面的入口布局、状态与文本按[当前来源](../../../assets/reference/dungeon-ui/current-travel-entry-layout-source-manifest.json)维护。同一目录中的其他界面分别核对来源。

- 公开副本入口跟随世界地图区域的公开状态。难度页签显示、解锁和进入使用各自的条件。各副本页保留官方条件，服务器阶位和开放天数按单机约定处理。[离线开放条件](../../common/offline-access.md)
- 难度编号为普通（0）、困难（1）、噩梦（2）、炼狱（3）、深渊（4）和私有路线（50）。目前单机接入的私有路线为[机神山（121）](entries/121.md)。
- 路线表的行列从 1 开始，“后续房间”保留原配置顺序。同一地图组的难度共用路线和怪物配置。怪物数量按关卡波次与阵型分组对应的出生单位计，等级偏移相对该房间基础等级。房间表标出怪物列表中缺少对应阵型分组的项，这些项的实机出场情况待核验。
- 保留选路倒计时，玩家可立即手动前进。超时按原房间优先级及配置顺序选择。单机由玩家决定路线。
- 公开副本和地图私有副本共用路线窗口。若原生开场动画结束时路线尚未生成房间，公共窗口按当前路线状态重新填充。

## 评级与结算

- 评级取最深一行达到的最高档。公开副本的最深行从 1 开始，第 1–2 行为 D，第 3 行为 C，第 4–5 行为 B，第 6–7 行为 A，第 8 行为 S。单机取已清理的房间，清理终点后计完整通关。
- 公开副本中途退出按已清理房间结算。取得评级时进入正常领奖流程，无评级时发放已清房间掉落。未到终点时保留所得评级，完整通关次数及排行维持原记录。
- 公开副本成功领取最终奖励时扣次。跨日余额取前日剩余与每日免费次数的较大值，购买档位及记录每日重置。批量领奖次数由已生效福利决定。旧奖励只有入库标记时沿用该标记去重。
- 排行按评级降序、通关时长升序，完全并列保留原顺序。首通队伍独立保存。排行榜馈赠按指定难度及评级的真实累计通关数判断，领奖成就按原始分段和循环展开，保留既有存档的领奖编号。
- 公开副本的官方找回评级配置为 C。私有路线配置评级 D–B，本地机神山私有路线通过终点写入剧情完成状态。
- 战前保留“正常挑战／直接胜利”选择。完整官方备战页仍待迁移，NPC 资格与站位见[助战规则](../../combat/npc-assistance.md)。

## 奖励概率

- 评级奖使用难度及所得评级对应的规则。房间掉落按经过且已清理的房间累计。当前副本关卡的普通关卡奖励列表为空，怪物独立掉落组为 0，逐页列出房间奖励配置。
- 表内基础概率按规则的触发系数 × 候选权重 ÷ 权重总和计算。当前副本表的触发系数为 100%。奖励行选择按 Order 从小到大取首个符合条件的条目，默认条目最后判断。职业及职业派系可以改变随机装备包，同名包内的装备候选及权重见[运行配置](../../../unity/Assets/Game/Resources/Dungeons/dungeons-runtime.json)。
- 逐页概率对应奖励项或随机装备包。抽中随机装备包后，再按池内有效权重选装备，装备等级和赐福等级范围见各副本页。物品使用、合成及来源交互见[行囊与物品](../../character/inventory.md)。
- “保底配置”依奖励候选顺序抄录官方字段 IndexMininum。带此字段的规则使用共享记录标识 23021，服务端累计和触发方式待核实。概率表列基础值，本地结算目前按各候选的基础概率独立判定。
- 单机评级奖励基础翻倍率为 5%，叠加星象契约、幸运神像及装备词条的生效加成后限制在 0%–100%。翻倍作用于抽中的评级奖励数量。

## 装潢来源

已核对副本评级奖励、房间奖励、战斗关卡奖励、随机装备包及副本领奖与排行榜成就，未发现家具、主题或环境装潢的发放条目。已核实的装潢获取条件见[家园装潢目录](../../city-and-home/decoration/README.md)。

## 界面与来源

入口与详情按固定来源的外观配置使用原生 Sprite、图集和完整纹理，共享图像按目录生命周期释放。路线主窗、评级、房间、小地图房间条目、离开确认窗及购买次数窗使用同来源原生预制体、动画及组件绑定。通用按钮和页签保留原生布局约束、选择行为及动画；难度页签的成就、解锁和剩余次数节点保留当前客户端判断，实例数据与事件由所属窗口绑定，独立模板的占位文本不代替实际窗口内容。离开确认窗沿用单机的“保存并返回”和“离开并结算”，不启动在线队伍倒计时。伙伴旅行的刷新、召回共用该原生确认窗，各自绑定提示与操作。购买次数窗复用原生数量控件和货币费用组件，接入本地库存和累计价格。领取控件的余额、资格和跨日判断由结算服务统一提供；公开副本确认时重算次数，请求期间抑制重复确认，失败后允许重试。原生控件与本地结算共用领取回执，已预留的领取次数在重试和重新打开时保持一致，重复请求不再次扣次或入库。[本地领取来源](../../../assets/reference/dungeon-ui/current-local-claim-source-manifest.json)结算奖励条目保留同来源的原生图标槽、特效槽和展示动画，图标内容及开箱特效由结算窗口管理。普通奖励条目与羁绊冒险共用当前控制器的展示、隐藏及复用行为。新版图标入口保留首次创建、后续重初始化的参数和停用清理顺序，所属窗口须在显示前绑定图标服务。[奖励条目控制器来源](../../../assets/reference/dungeon-ui/current-award-item-controller-source-manifest.json)奖励容器保留同来源完整控制器及序列化挂点，奖励列表沿用合并、过滤、布局、分批展示和清理顺序，本地服务提供玩家状态和条目初始化。结算主窗采用同来源完整层级、序列化挂点和动画，文字及音效接入本地服务；公开领奖使用原生领取控件与公共确认窗，关闭未领奖窗口后保留待领奖记录。[结算主窗来源](../../../assets/reference/dungeon-ui/current-result-window-source-manifest.json)[奖励列表来源](../../../assets/reference/dungeon-ui/current-result-window-controller-source-manifest.json)奖励目录按当前副本、装备池及成就配置选取，逐项绑定当前物品元数据、原生 Sprite 和完整纹理。[奖励资源来源](../../../assets/reference/dungeon-ui/current-reward-catalog-source-manifest.json)副本结算、宝箱、成就、入口预览及羁绊冒险共用当前原生物品图标，保留数量进度、附件和文本绑定；本地展示沿用单件及不可叠加物品不显示数量、预览不显示数量的规则。奖励预览的概率标记使用同来源原生层级、图像及语言布局，所属窗口须在激活前绑定语言服务。[概率标记来源](../../../assets/reference/dungeon-ui/current-probability-source-manifest.json)结算宝箱采用固定来源的骨骼、完整纹理和渲染材质，沿用原生评级映射及关闭、开启、开启后的动画顺序。结算玩家条目保留同来源完整层级、姓名颜色、血量、宝箱及奖励槽绑定；本地角色服务在条目激活前绑定，奖励展示间隔、滚动阈值及缩放取原生字段。结算评级图标按同来源的原生 Sprite 与映射加载，保留几何、图集及完整纹理。结算、开箱、奖励品质及品质变化的特效采用同来源原生序列与完整材质、纹理和音效，本地结算调用通用资源目录，保留挂载、延迟播放、停止与释放顺序。弹窗音乐与战斗共用同一个原生引擎、专用发声对象和音乐栈，按原始窗口名管理显示、隐藏和销毁的暂停、停止与恢复；结算音乐使用固定来源的音频包和事件配置。[原生结算音乐来源](../../../assets/reference/dungeon-ui/current-native-music-source-manifest.json)保留窗口的直接 Sprite 引用与内嵌入口图像配置共用固定来源的通用资源目录；被替换的旧 Sprite 和不再被引用的纹理直接删除，共享纹理保留到其使用方完成迁移。[原生图像绑定来源](../../../assets/reference/dungeon-ui/current-native-image-bindings-source-manifest.json)其他副本窗口按各自布局来源核验。NPC 骨骼按官方 High 加载器映射绑定完整 UI 纹理，分段动画按原始 GUID、字符串池及二进制载荷解析。清单与骨骼实际内容有差异时保留该差异，安全区按根画布宽高分别换算。

副本、奖励和场景采用固定来源 911_156995。逐页状态反映当前单机接入范围，已有配置的私有路线仍按确认范围开放。[副本来源凭据](../../../assets/reference/dungeons-runtime-source-manifest.json) · [怪物来源凭据](../../../assets/reference/monsters/documentation-source-manifest.json) · [装潢来源凭据](../../../assets/reference/home-decoration-source-manifest.json)

副本已有导出 PNG 按历史原始资源路径连接固定来源目录中的实际纹理；尺寸、通道格式及单层结构一致时直接替换完整像素，保留本地 GUID 和导入设置。尺寸变化及来源未定位的文件另行迁移。[导出 PNG 来源](../../../assets/reference/current-exported-dungeon-pngs-source-manifest.json)

已有 NPC 占位纹理另按[当前占位图来源](../../../assets/reference/dungeon-ui/current-existing-npc-placeholders-source-manifest.json)维护：保留原有 PNG 通道、单层纹理格式、采样与导入设置，采用当前原生尺寸；既有独立纹理导入不作裁剪或重缩放。

旧导出资源的引用清理按[图集来源清单](../../../assets/reference/dungeon-ui/current-unused-atlas-carrier-retirement-source-manifest.json)、[原生着色器来源清单](../../../assets/reference/dungeon-ui/current-unused-native-shaders-retirement-source-manifest.json)和[旧结算依赖闭包来源](../../../assets/reference/dungeon-ui/current-legacy-884-closure-retirement-source-manifest.json)维护；当前结算、玩家条目和宝箱模块接替后，仅移除没有外部使用方的载荷及其元数据，保留共享依赖。

旧目录中仍被使用的 Common 图像保留 Sprite 路径、GUID 和本地对象编号，使用固定来源的完整几何与图集区域，复用已安装的 Common／Common2 原生纹理；来源见[共用图像绑定](../../../assets/reference/dungeon-ui/current-legacy-common-sprites-source-manifest.json)。旧 PNG 在所有使用方完成改绑并确认无引用后移除。

旧目录中的 MPLUS 字体保留原 GUID 和材质绑定，采用固定来源的完整初始字体字段，并复用材质已有的原生空图集；旧 PNG 在确认无引用后移除。中文显示沿用所属窗口的语言字体服务。[字体来源](../../../assets/reference/dungeon-ui/current-legacy-sdf-font-source-manifest.json)

旧目录中的 FZY 字体采用固定来源的完整初始字体字段，保留原 GUID，沿用已经核实一致的 PNG 图集和原生材质；相同序列化格式直接替换。[FZY 字体来源](../../../assets/reference/dungeon-ui/current-legacy-fzy-font-source-manifest.json)

旧目录公共按钮沿用当前原生控制器的完整状态、触发条件和过渡，动画按实际片段指针绑定；普通态保留当前完整缩放曲线及循环设置，加载标识保持稳定。[按钮动画来源](../../../assets/reference/dungeon-ui/current-legacy-common-button-source-manifest.json)旧目录中保留的结算、页签、房间选择、匹配和通用控件动画按[当前片段来源](../../../assets/reference/dungeon-ui/current-884-ui-motion-clips-source-manifest.json)同步，保留原有格式、加载标识和元数据。

中型 NPC 的已有原始骨骼、图集及按需动画索引采用固定来源，保留原有 GUID 和数据格式；原生图集及现有适配器按实际顺序复用已安装材质，保留各界面已有材质实例。未使用的分段动画按所属内容接入，不随索引扩展预先转换。[共享资料来源](../../../assets/reference/dungeon-ui/current-middle-source-carriers-source-manifest.json)

旧目录中与固定来源原生导出完整内容一致的载荷保留原字节、GUID 与导入设置，并逐文件记录当前来源；仅导出 GUID 不同的资源须核对引用映射后确认全部序列化字段一致。该绑定不覆盖内容有差异或来源尚未定位的资源。[相同导出载荷来源](../../../assets/reference/dungeon-ui/current-identical-exported-payloads-source-manifest.json) · [相同引用载荷来源](../../../assets/reference/dungeon-ui/current-identical-exported-reference-payloads-source-manifest.json)下拉条目、使用结果图标和状态条目的字体、材质、音效及图像别名按实际原生指针关联现有当前资源，保留相同的完整预制体载荷。[既有预制体别名来源](../../../assets/reference/dungeon-ui/current-legacy-prefab-aliases-source-manifest.json)

既有序列化来源 DLL 使用固定来源的原生导出，保留文件名、GUID、PE／CLI 格式及禁用导入设置；共用音频引用的脚本编号和字段绑定配套维护，见[来源程序集](../../../assets/reference/dungeon-ui/current-source-assemblies-source-manifest.json)。这些载荷仅供原生序列化来源绑定，游戏逻辑仍由各功能的本地实现提供。
