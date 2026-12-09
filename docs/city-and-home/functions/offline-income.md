# 离线产出、领取与时间结晶

[主城与建筑索引](../city-and-home.md) · [总索引](../../README.md)

状态：部分完成

## 功能简介

维护设施收益的本地时间累计、容量、预览、领取、加成和时间结晶加速。设施页面见[床](../buildings/bed.md)和[小推车](../buildings/cart.md)，果树独立结算见[果树](../buildings/fruit-tree.md)。

既有挂机提示的分档阈值、升级经验提示比例、引导聚焦时长及记录设施映射按[当前提示配置来源](../../../assets/reference/current-home-hangup-configuration-source-manifest.json)维护；保留原条目范围、数据格式、资源路径与 GUID，不额外转换未使用的设施配置。

家园修复窗口与挂机窗口的既有文案按[当前窗口配置来源](../../../assets/reference/current-home-repair-ui-configuration-source-manifest.json)及[当前挂机窗口来源](../../../assets/reference/current-home-hangup-ui-configuration-source-manifest.json)同步，目录读取器使用固定来源版本检查，保留原键、顺序、规则提示结构和已用家具范围；[床铺窗口](../../../assets/reference/current-home-bed-window-prefab-source-manifest.json)和[赐福等级规则窗口](../../../assets/reference/current-home-blessing-rule-window-prefab-source-manifest.json)按当前组件结构更新，未使用窗口资源不随本批扩展。

快速挂机的既有收益、物品和奖励规则按[当前配置来源](../../../assets/reference/home-fast-hangup-current-rules-source-manifest.json)维护；奖励规则以组和条件对应新版行，采用当前字段及顺序，保留原有选择范围和图片绑定，新增未使用的奖励与物品不随配置导入。

快速挂机窗口及[数量条目](../../../assets/reference/current-home-fast-hangup-item-prefab-source-manifest.json)使用[当前原生预制体](../../../assets/reference/current-home-fast-hangup-window-prefab-source-manifest.json)，保留原有数量控件和奖励预览；新版组件与字段已在独立 Unity 工程中验证。

快速挂机[进度窗口](../../../assets/reference/current-home-fast-hangup-progress-prefab-source-manifest.json)按当前组件结构更新，并验证男女角色睡眠演出与奖励图标。其既有气泡骨骼按[当前界面骨骼来源](../../../assets/reference/current-existing-ui-skeleton-packets-source-manifest.json)维护完整骨骼、动画、图集区域及缩放；内容与格式相同时保留原载荷、GUID 和读取兼容标签，实际官方来源单独记录。

奖励队列的既有经验物品、文案和颜色配置按[当前奖励队列来源](../../../assets/reference/current-home-award-queue-data-source-manifest.json)维护；采用新版完整颜色字段，[当前原生面板](../../../assets/reference/current-home-award-queue-panel-prefab-source-manifest.json)、[已有条目](../../../assets/reference/current-home-award-queue-items-source-manifest.json)及[共享图标和提示](../../../assets/reference/current-home-award-queue-shared-prefabs-source-manifest.json)复用奖励合并、额外收益着色和队列生命周期。

奖励队列的[加载目录](../../../assets/reference/current-home-partner-adapter-catalogs-source-manifest.json)与当前载荷来源一致，版本检查同步固定来源；原有条目 GUID、音效事件和本地引用保持对应，历史安装器禁止覆盖当前目录。

产出加成的已有配置行及挂机增量、容量类型映射按[当前加成配置来源](../../../assets/reference/current-home-output-addition-rules-source-manifest.json)维护，保留原有字段、条目顺序及数据格式，不随配置同步扩展未使用条目。

产出加成说明页的已有文案按[当前文本来源](../../../assets/reference/current-existing-fallback-text-catalogs-source-manifest.json)维护，保留现有目录结构及[共用缺省键约定](../../common/shared-ui.md)。

## 当前完成详情

- 已接入收益选择、产量与容量公式、普通领取、免费与道具快速挂机、加成读取和领取回执。加速请求可保存并在中断后恢复处理。
- 普通奖励详情订阅本地存档提交后的实际库存数量变化，并在关闭所属领奖宿主时释放订阅。已核实经家园来源再次领取时，原详情保留并显示新数量，通知中的前值与当前库存一致；完整来源导航与冷读恢复仍按对应流程继续核验。
- 床与小推车领奖道具的名称、描述、数量、品质和原始来源配置已完成[固定来源核验](../../../assets/reference/home-income-item-details-source-manifest.json)，并按官方来源注册与忽略列表移除顺序，核实经验及装备奖励盒的最终空来源列表；随机奖励范围按所有可能输出核验，不能用玩家条件过滤推断无来源。已接入共用原生详情、[官方白色品质背景](../../../assets/reference/home-income-item-detail-images-source-manifest.json)与主城弹窗层级；小推车领奖面板中白、蓝、紫、橙品质装备奖励盒的原文、图标、实际点击、点外关闭、无重复发放及经验／库存冷读恢复已完成隔离编辑器验证。罗拉、普通冻干、粗炼石、时之砂、石块、木材和历战精华的完整来源数据已核实，保留快捷购买、配置来源与地图采集的官方顺序；可重复关卡和元素宝箱的全部可能产物已参与核验。石块与木材必须同时接通家园挂机与委托任务来源；委托原生窗口尚未接入正式主城，因此两者继续保留完整来源门禁，已核实解锁等级前后均不能以旧占位页或当前等级限制视为来源已接通。来源功能未完成，其余道具继续等待全部来源接入。床的浮动经验奖励条保留官方点击穿透行为。
- 已接入家园收益向角色库存转入、床产出、奖励队列和快速挂机进度窗口。床普通领取已核实原生按钮、单次回执、经验转入、展示不重复发放及存档重开，Windows Player 验证与发布尚未完成；完整跨存档事务链仍需结合失败恢复核实。
- 床免费快速挂机已核实原生动画自然结束、HUD 恢复、结束后发放经验，以及每日次数与经验的存档重开；Windows Player 验证与发布尚未完成。
- 快速挂机进度窗口的目录和气泡骨骼绑定沿用既有格式及 GUID，并按固定来源的窗口、文本和骨骼资源核对。[来源凭据](../../../assets/reference/current-home-fast-hangup-actor-bindings-source-manifest.json)
- 加成详情复用同一原生弹窗与本地活动账本，按原分组显示来源、比例和剩余时间，保留单组与多组背景、原生滚动和点击外部关闭；已核实实际界面及存档重开，Windows Player 验证与发布尚未完成，不为展示创建活动记录。
- 共用活动时间分段已接入果树；床、小推车已有活动快照、分段产量投影及活动账本核心，保留普通挂机公式的参数顺序、原始浮点比例和分别取整。账本核心在满容量时停止累计，容量加成到期保留已产收益与小数。
- 普通收益已接入存档事务，已核实预览无写入、领取失败回滚、活动替换、属性变化、道具加速保留原收益和冷读恢复。
- 主城运行入口和原生床窗口已接入同一收益投影，沿用原生数量、容量及进度控件。活动变更与起止边界更新数量、容量和加成说明，并与结算共用防回拨时钟；加成入口重复初始化时保持单个订阅，关闭时释放；床的活动分段领取、冷读恢复、容量到期及详情入口刷新已通过独立 Unity 实际交互和画面验证，Windows Player 验证与发布尚未完成。
- 待核实长时间离线、满容量、加速超容量、加成到期、时钟回拨、领取失败与中断后的冷读恢复，以及 Windows Player 中的完整交互。

## 自定义实现

- 普通领取使用客户端未结算预览结果。时间结晶加速的普通产物留在设施内，可超容量，须手动领取。
- 本地收益按时间累计，负时间差归零，领取失败回滚。活动加成只来自实际活动记录，新档不虚构加成；床、小推车和果树按活动生效与到期边界分段结算，仅生效时段享受加成。
- 日／周额度沿[全模块刷新时刻](../../common/refresh-time.md)，通用存档事务与时间回拨约定见[本地存档](../../settings/settings-and-save.md)。
