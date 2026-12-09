# 主城界面与功能入口

[主城与建筑索引](../city-and-home.md) · [总索引](../../README.md)

状态：部分完成

## 功能简介

维护主城顶栏、玩家信息、底栏、功能菜单、任务追踪和入口分发。

玩家信息、状态、顶栏父节点及部分菜单、任务控件的既有预制体按[当前原生对象来源](../../../assets/reference/current-884-additional-ui-prefabs-source-manifest.json)维护，玩家信息的父级布局按[当前布局来源](../../../assets/reference/current-home-player-parent-context-source-manifest.json)维护；活动入口、首充入口及底栏按[当前引用来源](../../../assets/reference/current-884-index-shifted-ui-prefabs-source-manifest.json)核对实际原生对象，保留资源标识和原生绑定。

玩家信息与状态面板的[既有资源目录](../../../assets/reference/current-home-player-catalogs-source-manifest.json)按当前依赖维护；默认字体及各地区字体元数据沿当前完整字体配置核对，保留原有引用与资源身份。

主城框架沿用[当前主画布来源](../../../assets/reference/current-home-hud-frame-source-manifest.json)中已使用的原生层级及既有图像依赖，保留游戏内引用标识。

既有下载入口与固定任务槽按[当前完整字段与引用来源](../../../assets/reference/current-reindexed-home-subtrees-source-manifest.json)维护；原生差异仅为引用编号重排时，保留现有投影、父级适配和加载标识，不扩展未安装的主画布子树。

底栏角色和家园提示的既有图地址与节点按[当前来源](../../../assets/reference/current-home-bottom-tip-addresses-source-manifest.json)绑定已验证的提示图快照；底栏目录按[当前来源](../../../assets/reference/current-home-bottom-catalog-source-manifest.json)绑定窗口、文案、图标及音频。

既有数量按钮子树按[当前完整字段与引用](../../../assets/reference/current-reindexed-control-subtrees-source-manifest.json)维护，沿用原载荷和加载身份。[数量滑条](../../../assets/reference/current-home-count-slider-source-manifest.json)同步当前原生文本格式字段并复用共用控制器；加减、拖动、边界、长按加速与取消以及释放已经实际验证，完整购买窗口与事务分别核验。

货币窗口沿用[当前官方购买配置](../../../assets/reference/home-currency-current-rules-source-manifest.json)中的既有物品范围；新版复合条件由共用家园条件模块求值，罗拉及既有部分材料快捷购买同时检查地图 11 解锁与等级 10。新增购买条目只沿既有窗口当前实际引用的依赖补入。 [货币兑换窗口](../../../assets/reference/current-currency-exchange-prefab-source-manifest.json)同步当前原生组件和数量文本格式。

[快捷购买窗口](../../../assets/reference/current-home-quick-buy-window-source-manifest.json)同步当前普通／强化选项及原生层级，复用共用数量控制器，只补齐选项实际依赖的物品与图像。CN 购买组中，星之愿与星愿之瓶共用日计数：当日购买星之愿 500 次后解锁强化选项，两者合计每日限购 900 次；解锁状态跨日保留，计数按[共用刷新约定](../../common/refresh-time.md)更新。费用、奖励、计数及解锁状态原子保存，祈愿入口复用同一购买事务。

[顶栏与货币窗口的既有资源目录](../../../assets/reference/current-home-currency-catalogs-source-manifest.json)沿当前完整依赖凭据核对货币类型、物品编号及音效事件，保持原有加载标识、字段和引用。

货币及任务奖励的[既有图片目录](../../../assets/reference/current-home-reward-currency-image-catalogs-source-manifest.json)已关联当前官方路径、地址及载荷来源，保留原条目、资源引用和序列化格式。

活动、首充入口及菜单配置的[本地引用目录](../../../assets/reference/current-reference-only-catalogs-source-manifest.json)已关联各自当前预制体、文案、提示图和配置载荷，保持原字段与 GUID；目录来源不代表入口完整交互完成。

头像与功能菜单的[既有适配目录](../../../assets/reference/current-home-partner-adapter-catalogs-source-manifest.json)关联当前预制体、文本、提示配置及音效，事件编号对应实际加载音频；保留原有引用与格式。

既有主城文案取[当前官方中文目录](../../../assets/reference/current-home-text-catalogs-source-manifest.json)，按各自原有的列表或字典格式同步，保留文本键、顺序、资源 GUID 与预制体绑定；底栏目录读取器的版本检查与文案来源一致。

生命提示的既有阈值、料理分类及物品类型映射按[当前生命界面配置来源](../../../assets/reference/current-home-health-configuration-source-manifest.json)维护，只替换原有条目，保留数据格式、顺序、资源路径及 GUID；不随配置同步扩展未使用的料理或物品。

玩家状态的已有状态、作用范围及图标条目按[当前状态配置来源](../../../assets/reference/current-home-player-status-source-manifest.json)维护；保留原行选择与字段，原生字符串池中的空值按实际值保留，共用状态生命周期及存档规则。

主城右侧入口的既有字段投影按[当前入口配置来源](../../../assets/reference/current-home-entry-configuration-source-manifest.json)维护，排序键取当前官方编号顺序，保留原条目、路径和可空活动标记；下载条件与加载器的资源版本标记同步，完整活动控制器继续按功能范围迁移。

[功能菜单窗口](../../../assets/reference/current-home-function-menu-window-prefab-source-manifest.json)及其 SafeArea 绑定版本按当前组件结构更新，保留既有资源标识。

功能菜单的既有攻略、活动推荐、活动入口及显示区域字段按[当前菜单配置来源](../../../assets/reference/current-home-function-menu-rules-source-manifest.json)维护，保留原条目范围、顺序和字段格式；入口路径的原生空字符串池值按实际空值保留，菜单控制器及跳转接线继续分别迁移。

## 当前完成详情

- 已接入原生主城框架、货币栏与购买窗口、玩家信息及状态、功能菜单、建筑悬浮入口和任务追踪，并转接本地角色条件与变更通知。
- 主城家具外观的资源维护已完成当前共用模块验证：独立源码工程持续运行主城，检查普通角色重载时的缓存复用、真实低内存通知、订阅释放及前后实际渲染。资源生命周期约定见[共用界面](../../common/shared-ui.md#原生纹理共用)。
- 窗口可按生命周期补充官方货币配置与数量监听，复用同一本地库存和原始点击分支。古遗物培养已验证时之沙显示、扣费刷新及关闭释放；其余窗口按各自功能范围接入。
- 底栏仍使用提取界面；建筑剧情等待读取实际显示的底栏与家园页签状态及事件。完整原生底栏控制器与层级仍待主城接入验证。
- 共用奖励队列保留官方奖励条、图标、品质、合并与动画配置，只呈现已提交的本地奖励。床铺与果树复用该拥有者，果树领奖已完成独立主城实景验证；窗口缩放及 Windows Player 表现仍待核实。
- 独立主城验收共用竖屏视图初始化，保持场景相机、原生 Canvas、测试输入与截图的渲染尺寸一致。默认果树的拖动、点击和原生领奖画面已在一致的竖屏表面中验证；其他宽高比和 Windows Player 仍待验证。
- 货币详情、玩家说明和状态详情当前只显示未迁移提示。成就、图鉴、本地战报列表、商城活动入口、界域合并和拍照的菜单跳转也仍停留在提示。
- 功能菜单的完整新功能通知和活动记录接线仍缺。主线追踪仅可跳转已接入地图，具体缺口见[主线任务](../../maps/tasks.md)。待核实各入口的模拟点击、弹窗遮挡、返回、缩放与存档恢复，以及 Windows Player 表现。

## 关联范围

原生预制体中的红点链接按图归属绑定：宿主只接管自身实际提供的图，其他模块保留各自的原生资源和待接线状态；已声明的图仍须通过原有资源与配置校验。

既有红点依赖快照按[相同原生输入来源](../../../assets/reference/current-home-tip-source-objects-source-manifest.json)及[当前依赖图来源](../../../assets/reference/current-home-tip-graph-snapshots-source-manifest.json)维护；从已安装的选择器地址追踪当前原生闭包，保留完整节点和托管字段，原本为空的目录保持原有范围。新增载荷类型已通过 Unity 导入、托管引用及实际选择器绑定验证；选择器继续提供原图名、类型、作用范围和节点编号，条件求值归各自功能模块。

真人社交、公会与联动内容见[离线范围](../../common/offline-access.md)。设置与拍照见[设置与存档](../../settings/settings-and-save.md)，跨玩法文字、窗口与资源规则见[共用界面](../../common/shared-ui.md)。

活动、首充、功能菜单与挂机窗口的既有红点地址按[当前选择器绑定](../../../assets/reference/current-home-entry-tip-addresses-source-manifest.json)对应当前完整原生字段及依赖快照；名称、作用范围、节点编号、父图和本地资源标识保持一致，沿用相同序列化格式。
