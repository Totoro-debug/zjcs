# 素材管理约定

[返回文档索引](README.md)

本页维护素材、来源及临时产物的共用约定；模块专属方案归所属功能或地图页。

## 目录与版本管理

- 工程代码与独立素材载荷分开保存，官方迁移代码与单机适配分开管理；素材目录不放手写代码。运行所需资源必须随 Windows Player 交付。
- 原始输入和工具缓存放在 `.tools/`；可复用缓存优先使用，只重新导入受影响素材。保留稳定元数据和引用身份，清理前核对动态加载、生成器及存档影响。
- 已完成的一次性历史转换脚本及其调用入口可以退役；仍被其他工具使用的解析、校验函数独立保留。已退役版本的记录、载荷和转换目录从工作区清理，历史生成器及原始内容通过 Git 查询，不改写既有哈希以冒充当前输入，不另存旧载荷或代码副本。
- 新增的退役来源与其他旧来源一样已从来源配置和已用资源记录中清理；已有资源标签统一归入当前 `911_156995` 来源清单，本次迁移由[标签迁移清单](../assets/reference/current-resource-label-migration-source-manifest.json)记录。
- 新版运行资源沿用不含版本名的通用目录，替换时保留已有 GUID 和加载入口。原始输入目录见[官方来源](../assets/reference/SOURCES.md)。
- 已安装的地下城 UI、旅行笔记和相关 shader 使用 `Current` 稳定目录及文件名；`assets/reference/dungeon-ui/current-runtime-resource-layout-source-manifest.json` 记录本次仅移动路径、保留 GUID 和格式不变的 911_156995 来源凭据。
- 副本已有当前来源的原生素材使用 `Official/Dungeons/Native` 稳定目录，目录替换保留完整载荷、导入设置和 GUID；来源见[当前原生目录](../assets/reference/dungeon-ui/current-native-resource-directory-source-manifest.json)，共用引用通过资源身份关联。
- 资源配置同步来源时，运行时加载器按资源结构、内容摘要和实际引用检查，不以版本号或代表某版资源的常量限定加载。导入工具从仓库来源配置解析输入目录，不按版本号拼接路径；当前来源凭据只记录实际当前输入和已接入输出。
- 共用转换链工具只保留已接入输出及路径专属转换链的检查，不保留依赖退役暂存清单的表扩展命令。双模式动画绑定核对所选来源、原生导出和已安装图的来源一致性，不额外限定版本常量。
- 动画覆盖控制器的原片段键必须指向基础控制器实际使用的同一个 Unity 对象。基础控制器改用共享片段时，同步覆盖键；同名、同内容但 GUID 不同的副本不能充当该键。既有页签的替换范围见[当前覆盖控制器来源](../assets/reference/current-tab-override-controllers-source-manifest.json)。
- 同一来源的代码、数据和模块缓存只保留一个完整目录，调用方直接引用该目录，不在外层另存副本或建立目录别名。原始输入与转换结果保持各自身份，去重前逐文件核实内容并同步引用，不能仅按目录名合并。
- Git 忽略规则只排除明确的缓存和产物，不屏蔽应交付的代码、素材、配置或来源清单。大文件沿用现有 LFS 机制。
- 换行符沿用 Git 默认设置，不为普通文件另设换行规则；保留 LFS 与其他资源处理约定，不做全库重新规范化。
- 构建导出的文本若受 Git 换行转换影响，只能按既有来源清单恢复完全匹配的字节；内容变化或无法匹配时中止，不改写来源哈希或放宽运行时校验。
- 必要来源凭据以机器可核验的清单为准，参见[官方来源约定](../assets/reference/SOURCES.md)。文档不重复输入输出哈希、对象编号、资源数量或转换程序清单。
- 当前清单清理旧记录时，移除退役来源段、已删除文件引用及失效的元数据快照摘要；不得把清理后的清单伪装为旧转换过程的输入，也不为此重写实际资源哈希。资源重新接入须提供实际当前输入及输出凭据。
- 替换固定来源资源时先清理指定退役版本的记录和旧载荷，再从当前 APK 与资源接入原有资源范围及其实际依赖，不预先转换尚未使用的资源。清理前核对当前来源覆盖及其他会话修改；当前覆盖不能由兼容标签推断，未完成接入的资源不标为完成。不创建或保留旧素材备份；新旧格式一致时直接替换，无需额外运行验证，格式不一致时完成转换、Unity 导入和受影响流程验证。每个模块同步配置与文档后及时提交。
- 既有 JSON 资源中的来源标签统一由[当前标签清单](../assets/reference/current-resource-manifest-labels-source-manifest.json)记录；标签清理不改对象图、载荷字节或加载键，旧来源凭据不留在运行资源中。
- 已有二进制资源中的等长来源标签由[二进制标签清单](../assets/reference/current-binary-version-labels-source-manifest.json)记录；替换保持文件长度和容器格式不变，不扩展未使用资源。
- Unity 可空对象引用由空值变为本地或外部引用、同类引用数组长度变化，属于配置内容变化，不因引用元数据的省略写法认定格式改变。格式比较仍保留对象图、脚本／托管引用类型和序列化版本，并核对网格通道、索引格式及纹理格式、mip 层结构等实际二进制布局。
- 完整快照仅在素材交付或用户明确要求备份时生成；锁定记录须与实际快照一致，未入快照的素材不能声称已备份。

## 验证临时产物

验证工程、缓存、Player、编译输出、日志、截图和隔离存档统一放在 `output/validation/<模块>-<GUID>/`，使用现有验证工作区工具创建和清理。

验证工作区使用绝对路径。清理前确认该会话的相关子进程已退出，截图已实际查看。持久发布工作区独立维护，不纳入临时验证清理；目录及缓存复用约定统一见[构建约定](common/unity-project.md#windows-构建与发布)。

窗口、输入与静音要求见[工程运行约定](common/unity-project.md#验证约定)。

## 官方提取与转换

按[官方还原原则](../AGENTS.md#官方还原原则)核实 APK 与云端资源。目录索引只用于定位，输入身份和哈希以[来源清单](../assets/reference/SOURCES.md)为准。

缺少反编译结果时继续恢复相关程序集和依赖。官方输入按[固定来源约定](../assets/reference/SOURCES.md)选取，游戏运行时按资源结构和引用加载。

APK 内置资源与在线更新资源分别使用对应的程序集解析；在线清单未覆盖的包内资源保留包内代码身份，不能仅凭来源配置名套用更新后的字段结构。配置提取覆盖清单中的全部配置 bundle，按原始资源路径保留子目录。共用 Luban 解码器和命令入口默认从当前来源配置选择已准备的代码与数据目录；显式代码目录仍用于与数据匹配的解析，不在代码中指定资源版本。

原生类型恢复须核对实际解包边界、重定位和元数据类型覆盖；恢复出的类型桩仅用于资源转换。按模块转换时，依赖范围由序列化资源中的实际引用展开。

## Android 资源迁移到 Windows

先确认模块完整依赖，再恢复 Unity 原生资产、脚本、shader 和插件，建立显式本地绑定；复制 Android bundle 不等于 Windows 可用。

编辑器与资源兼容性必须实际验证。依赖缺失、解码失败、脚本重绑定、shader 编译或渲染异常应逐项定位，不能以替代美术或修改来源凭据规避。

原生片段同时被 `Animation` 与 `Animator` 使用时，按[当前双模式动画绑定](../assets/reference/battle-animation/current-legacy-animation-bindings-source-manifest.json)为 `Animation` 保留仅改变 Legacy 标记的副本，`Animator` 继续引用原片段；曲线、事件和其余设置保持一致，整组资源更新后须重新应用并核对该绑定。

官方仅保留部分关键词组合的 shader，Windows 构建按实际保留的程序组合编译和过滤；新增原生 shader 时同步接入公共过滤器，同名 shader 的独立载荷也须分别登记。替换或删除载荷时同步移除失效绑定并重核程序域总数，不生成官方未提供的程序。

官方对象完整字节相同且无外部引用时，可按[独立对象来源绑定](../assets/reference/current-inline-native-objects-source-manifest.json)沿用已有原生转换结果，保留文件与元数据。网格的外部流数据、对象引用及内容变化另行处理，不能只比较主对象就认定依赖也已迁移。

已有材质按[完整字段与依赖绑定](../assets/reference/current-existing-material-payloads-source-manifest.json)核对当前对象、Float32 数值、关键字及实际引用编号，同值同格式时沿用原文件。同名在线对象发生变化时继续迁移当前对象，不能回退绑定仍保留旧值的 APK 副本。

[生成的默认材质](../assets/reference/current-generated-default-materials-source-manifest.json)没有属性、关键字、渲染队列、标签或通道覆盖时，完整核对空实例载荷及当前官方着色器绑定，保留原文件并继承当前着色器默认值；这类实例不对应独立的官方原生 Material 对象。

字体材质按[字体对象的实际引用](../assets/reference/current-font-owned-material-identities-source-manifest.json)定位，同名静态与动态材质分别处理。动态字体的本地图集实例关系须保留；当前原始输入一致时，冷启动缓存等派生状态仍按原生成与绑定凭据核对。官方空图集须按实际原生对象恢复；由缺失 PNG 引用恢复为原生纹理时，按[字体容器验证](../assets/reference/current-genjyuu-font-validation-source-manifest.json)检查导入、公共字体服务的字形生成、渲染及缓存清空重建。

已有 TTF 文件按[当前原始字体绑定](../assets/reference/current-existing-ttf-fonts-source-manifest.json)维护，核对官方字体配置与完整 Font 数据；沿用相同文件格式及加载标识，不额外导入未使用字体。同名字体在其他模块的既有副本须逐路径绑定，不能用一份字体的来源凭据认证全部副本。SDF 数据与本地字形缓存继续分别处理。

既有独立 SDF 字体按[当前完整字体与图集载荷](../assets/reference/current-existing-sdf-fonts-source-manifest.json)迁移初始字段及字形表，沿用经当前完整 TTF 字节核实的本地引用。字体与材质须继续指向同一本地图集实例；对象引用沿用 Unity 可识别的序列化形式，并核对实际导入类型及依赖绑定；相同序列化布局和纹理格式直接替换，含嵌入对象及已有扩展字形缓存的字体分别处理。

技能与地图组队界面已有动态字体按[当前字体对象来源](../assets/reference/current-reinstalled-dynamic-font-assets-source-manifest.json)重新接入官方字段、初始字形和度量值，保留本地 GUID 及已有当前材质、图集与完整 TTF 引用；同格式直接替换，不预生成额外字形。其他字体副本按各自范围维护。

空动态字体图集按[字体所有者的实际原生指针](../assets/reference/current-empty-font-atlas-source-manifest.json)定位，保留官方空缓存状态、Alpha8 格式和已有字体引用，不预生成项目未使用的字形。定位用的字体记录归入来源证据，字体整体迁移仍按其所属凭据单独维护。

材质参数与关键字按[当前属性表替换](../assets/reference/current-material-property-maps-source-manifest.json)维护。格式比较保留 Material 版本、顶层字段、属性表版本及字典／数组容器；动态参数名、标签名和数组长度属于内容。替换后仍须完整对应当前字段及实际依赖，不能只追加新参数而保留已失效内容。

材质依赖重排时按[实际引用与完整纹理内容](../assets/reference/current-material-dependency-aliases-source-manifest.json)恢复本地别名，复用已安装的当前着色器。依赖对象编号相同不足以证明引用正确；保留的纹理须匹配完整 mip 数据或完整 PNG 单层像素及采样设置，嵌入对象另行绑定。

材质的 PNG 依赖改用原生纹理保留官方多层 mip 时，按[容器变化验证](../assets/reference/current-material-mip-validation-source-manifest.json)检查完整 GPU mip 数据、采样参数、当前材质渲染和实际原生粒子生命周期；验证用发射时点须来自原生延迟、寿命及实际观测，捕获期间暂停模拟。该验证范围不代表完整界面流程。

已有独立网格的完整原生字段与当前官方对象一致时，可按[网格载荷绑定](../assets/reference/current-existing-mesh-payloads-source-manifest.json)沿用原文件；完整字段比较包含二进制缓冲与浮点精度，并排除非空引用及外部流。界面控件引用的网格也沿用原生对象及导入身份。载荷一致不等于消费者预制体或生成网格也已迁移。

网格格式比较包含顶点属性、通道偏移和步长；YAML 字段布局相同仍可能存在顶点格式变化。此类替换按[陷阱网格来源与验证](../assets/reference/battle-animation/current-grid-trap-mesh-source-manifest.json)核对实际 Unity 导入及受影响的演出、渲染与回收。

历史网格中的空缓冲 `null` 可按[补充来源](../assets/reference/current-empty-buffer-meshes-source-manifest.json)与当前零长度缓冲对应，保留原文件；非空载荷不适用该归一。

区域光照等派生网格按[原生输入与历史生成凭据](../assets/reference/official-map/current-region-light-meshes-source-manifest.json)绑定当前来源；生成输入完全相同时沿用原输出，保留加载名称及元数据，不因资源包重排重新生成相同网格。

界面、伙伴与家园等既有原生纹理按[补充纹理来源](../assets/reference/current-existing-native-textures-source-manifest.json)维护历史安装身份与当前完整 mip 载荷，保留相同格式下的 GUID 和本地对象编号；精灵、材质及派生字形图集分别维护来源。非自动命名的纹理在[所有同名当前对象的完整内容一致](../assets/reference/current-unanimous-texture-contents-source-manifest.json)时可沿用原载荷，分组记录实际来源；图集别名仍须核对真实引用。

生成图集名称中的打包后缀变化时，按[既有纹理对象与完整 mip 来源](../assets/reference/current-remaining-native-textures-source-manifest.json)核对原始数据包、Path ID 及图集页归属；沿用既有加载别名和资源身份，像素、全部 mip 与采样字段取当前完整转换。官方新名另行记录，图集页消失或重新分配时继续沿实际消费者恢复对应关系。

早期纹理清单未直接记录输出路径时，按[补充纹理来源](../assets/reference/current-native-texture-projections-source-manifest.json)结合已核实的安装载荷、完整历史像素哈希、纹理复用记录或所属导出器的对象命名规则恢复原生对象；APK 内置纹理还须核对最新 APK 中的实际对象，不能只凭同名判定来源。

精灵更新后已无引用的旧图集页按[清理凭据](../assets/reference/current-unused-home-atlas-retirement-source-manifest.json)删除载荷及元数据，只保留来源身份和内容哈希；仍被引用的共享页由剩余消费者所属模块继续迁移。

主题图集按[现有精灵与当前图集的绑定](../assets/reference/current-unused-theme-atlas-retirement-source-manifest.json)清理旧页；位于 Resources 内的载荷还须检查加载地址引用，继续保留仍被引用的图集。

战斗状态、格子实体与角色特效等目录的既有纹理另见[转换载荷绑定](../assets/reference/current-additional-native-textures-source-manifest.json)，沿历史转换与安装输出的同一内容身份恢复来源。

历史来源嵌套在转换记录中的纹理按[原生对象身份恢复凭据](../assets/reference/current-recovered-native-textures-source-manifest.json)关联当前完整载荷；保留既有格式、元数据和加载标识。历史输出与安装内容不一致时继续追溯，不直接覆盖未知变更。

角色部件等已重定位纹理按[原生 GUID 与隔离映射](../assets/reference/current-actor-native-textures-source-manifest.json)关联当前来源，不能仅凭历史转换路径认定资源尚未安装或已缺失。

已有 Sprite 按[原生渲染标识与当前图集引用](../assets/reference/current-existing-sprites-source-manifest.json)替换完整载荷，保留原 GUID、路径和对象编号。相同格式直接替换；当前图集与其他消费者仍需的旧图集分别绑定，只补齐已有 Sprite 的实际依赖。

独立 Sprite 引用由 `TextureImporter` 导入的 PNG 时，按[实际导入类型](../assets/reference/current-png-texture-references-source-manifest.json)及[副本既有精灵绑定](../assets/reference/current-dungeon-png-texture-references-source-manifest.json)使用类型 3 的纹理指针；原生纹理仍保留类型 2。该绑定仅修正类型字节，完整图片、几何、UV、边框、轴心和元数据保持原样，并通过 Unity 导入、Windows 资源包重载及实际渲染验证。原始来源凭据保留，通过可逆字节记录关联。

PNG 依赖改用完整原生纹理时，按[容器变化来源及验证](../assets/reference/current-changed-sprite-containers-source-manifest.json)检查实际导入、完整 mip 数据、几何、UV、物理轮廓和渲染后安装；共享图集拆分时保留其他消费者仍需的原 PNG。

Unity 生成的 Sprite 载体按[历史生成身份与当前对象](../assets/reference/official-map/current-map12-target-sprite-carriers-source-manifest.json)恢复来源；当前原生对象及完整逻辑图片均相同时沿用原载荷，不能以载体的空渲染标识或名称替代来源匹配。

带生成别名的 Sprite 按[原始对象绑定及布局验证](../assets/reference/current-aliased-sprites-source-manifest.json)替换；保留历史载体身份，核对实际当前对象和图集引用。相同顶点通道不代表整个 Sprite 序列化布局相同，布局变化仍须验证。

既有原生着色器与[当前完整 Windows 转换](../assets/reference/current-cached-shader-payloads-source-manifest.json)一致时，可沿用现有文件；须比较完整程序及 ShaderLab 声明，并核对转换所用的源对象引用。依赖素材仍按各自来源清单维护。

带本地加载别名的着色器按[显式对象绑定](../assets/reference/current-mapped-shaders-source-manifest.json)关联官方对象，保留历史输出及生成器名称映射作为凭据；不能仅按文件名猜测来源或重建整个模块。

历史手工适配的 [ColorShift](../assets/reference/current-ui-color-shift-shader-source-manifest.json)使用当前完整程序替换；本地加载名称、元数据和已有关键字域保持绑定，程序容器相同时直接替换。

程序容器格式变化的既有着色器按[相应来源凭据](../assets/reference/current-changed-shader-formats-source-manifest.json)单独维护验证结果；使用项目材质与实际管线核对 Windows 程序编译及渲染，覆盖范围以凭据为准。

已确认与官方引擎程序等价的 Windows HLSL，可在[当前所选程序、属性及渲染状态均相同](../assets/reference/current-pipeline-shader-programs-source-manifest.json)时继续沿用；新增的未用子着色器不自动纳入转换范围。

既有原生界面音效按[当前音频来源](../assets/reference/current-existing-native-audio-source-manifest.json)维护转换载荷与模块隔离后的加载身份，共用绑定约定见[官方来源](../assets/reference/SOURCES.md)。

既有战斗 PCM 样本按[当前战斗音频来源](../assets/reference/battle-animation/current-existing-battle-audio-source-manifest.json)维护媒体与事件身份；战斗声音包及混音规则继续使用各自来源凭据。

既有 Wwise 事件、开关和分组引用按[当前完整引用字段](../assets/reference/current-wwise-reference-assets-source-manifest.json)维护身份，核对官方内在 GUID、数值、分组指针及脚本类型；相同内容和格式保留原文件，音频与运行代码继续各自迁移。

既有原生动画按[当前动画来源](../assets/reference/current-native-animation-assets-source-manifest.json)保留格式、GUID 和加载键。相同原始内容须核对实际对象引用；场景内编号变化时，须证明差异仅为已解析的对象引用编号，并核对当前脚本类型与本地 GUID。变化片段可按已用对象独立导出。既有旧目录界面动画按[当前片段与脚本绑定来源](../assets/reference/dungeon-ui/current-884-ui-motion-clips-source-manifest.json)同步完整载荷；SDK 脚本按原生类型与程序集身份映射到现有包内脚本。战报和副本已有下拉框的显示、隐藏片段按[当前下拉动画来源](../assets/reference/current-dropdown-motion-clips-source-manifest.json)同步，沿用已有空闲片段和加载标识。页签与星级控件的既有片段按[当前页签动画来源](../assets/reference/current-existing-tab-motion-clips-source-manifest.json)同步完整动画和 SDK 引用。既有怪物预览的控制器与片段按[当前完整动画输入](../assets/reference/current-rt-monster-animators-source-manifest.json)绑定；原始载荷和实际依赖身份一致时保留已有转换结果。既有平面界面控制器按[恢复后的当前图来源](../assets/reference/current-recovered-flat-ui-controllers-source-manifest.json)绑定实际动画指针；完整状态、参数、过渡及条件沿当前原生图核对，动画复用项目内已有当前载荷。编译后仅留哈希的曲线路径，须由当前控制器及其 Animator 所属层级恢复实际名称，不把转换器占位名称当作官方层级。

独立的原生 MonoBehaviour 与 AnimationClip 可按[完整对象与外部引用表](../assets/reference/current-unchanged-native-objects-source-manifest.json)绑定当前来源：原始字节、引用表和历史安装输出均一致时保留现有文件；嵌入对象、外部素材内容和运行代码继续单独迁移。

既有区域标签预制体按[完整层级与实际引用](../assets/reference/official-map/current-region-label-native-graphs-source-manifest.json)补充绑定：完整原生对象字节相同，且变化的外部表条目均未被实际 PPtr 使用时，可保留既有文件与格式。整数、名称和数组长度中的相同字节不能当成对象引用；无法从完整字节排除的条目须按完整原生字段解码判定。依赖素材的内容仍分别维护来源。

已用引用仅因原生表编号重排而变化时，按[区域标签引用重排](../assets/reference/official-map/current-reindexed-region-labels-source-manifest.json)恢复历史完整字节并核对实际目标。移入共享包的材质须有当前安装凭据，且预制体实际使用其本地 GUID；原生表编号不直接写入本地 GUID 引用，既有预制体可沿用相同格式。

## Spine 角色动画迁移决策

角色动画沿用[角色创建中的免费原生迁移方案](character/character-creation.md#spine-迁移决策)，共享调用方引用同一决定。

## Windows 发布

发布与保护存档要求见[全局协作约定](../AGENTS.md)，构建与发布缓存约定见[工程页](common/unity-project.md#windows-构建与发布)。
