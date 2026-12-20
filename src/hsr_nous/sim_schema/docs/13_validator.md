## 13. 输入验证 (Validator)

> **实现说明**：本文档按 Pydantic v2 类型描述目标 schema。当前代码仍使用 `@dataclass`，Pydantic 迁移尚未完成。文档是前瞻性定义，代码会后续对齐。

验证器在加载 DSL 后执行静态检查，防止非法输入导致模拟器异常。

### 13.1 校验层现状（三层）

> **退役公告**：原 `sim_schema/validator.py`（`validate_encounter` 全家）已删除（2026-08-24）——
> 零调用方且校验形状与编译产物脱节。校验职责由以下三层现役闸门承担：

| 层 | 闸门 | 位置 |
|----|------|------|
| 编译期 | 未知键拒绝 / 枚举校验 / effect_type 白名单 / 表达式预编译 / 事件契约对账（§13.2） | `sim/compile/build_compiler.py`、`sim/compile/stage_compiler.py` |
| 表达式 | 白名单 AST 解析（变量/函数/节点三层，§13.5） | `sim_schema/expression.py` |
| 文档↔代码 | lint 闸族（模块边界闸、镜像公式闸、effect_type 闸、§引用闸等十余项） | `tests/docs/test_doc_lint.py`（清单见 `tests/README.md`） |

设计哲学：**"LLM 写模板靠报错自愈"——错拼/未知键/非法枚举必须编译期炸，静默吞 = 幻觉温床**。

### 13.2 编译期校验闸（现役）

| 检查项 | 说明 | 报错形态 |
|--------|------|---------|
| 未知键拒绝 | `base_stats` / `actions` / `apply_modifiers`（modifier dict）/ `hooks` / `policy` / `termination` / stage 各级 dict 做已知键集合 diff——错拼（如 `atkk` / `toughness_dmgg`）编译期炸 | `含未知键 'x'（合法集合：[...]）` |
| effect_type 白名单 | hook effects 的 `effect_type` 必须命中引擎已实现集合（单一事实源 `sim_schema/effect_types.py`，实现状态对账见 `05_effects.md` §5.2） | `未知 effect_type 'x'（已实现集合：[...]）` |
| target 选择器 | hook effect `target` 必须命中选择器词表（`sim_schema/effect_types.py`）或 `$event.<字段>` 寻址；引擎侧 `_hook_target_states` 同口径炸（不静默退化 enemy_first） | `未知 target 选择器 'x'` |
| 枚举字段 | `ult_timing` / `stage.mode` / `termination.mode` / `action_type` / `target_type` / `stack_mode` / `tick_anchor` / `effect_scope` 拼错编译期炸（历史案例：`ult_timing: "after_actoin"` 曾致终结技永远不开零提示；`mode` 拼错曾静默关闭轮次系统） | `非法值 'x'（合法集合：[...]）` |
| 表达式预编译 | hook `condition` 与 effects 数值槽（`amount`/`ratio`/`scaling_atk`/`scaling_hp`/`delta`/`percent`）的字符串值统一过白名单预编译（非法表达式编译期炸，不进运行时） | `表达式非法：...` |
| 事件契约 | hook `event` 必须命中总线契约表（`sim/bus.py` DEFAULT_CONTRACT；发射点对账表见 `23_event_hook_system.md` §23.4） | `引用了未登记事件 'x'` |
| 糖键拒绝 | `every_n` / `accumulate` / `tally` / `one_shot` / `window` / `active_when` / `scale_by` / `scale_stat`（`04_modifier.md` §4.12-4.14 设计预览，desugar 未接线）按"已知但未落地"拒绝——写了会炸并指路，不是静默吞；`trigger_limit` **已接线**（§4.12①，hook 顶层键挂接，v1 窗口档见该节注） | `使用了糖键 'x'——设计预览，desugar 未接线` |
| duration dict 形态 | modifier `duration` 写 dict（§4.14）时校验：未知键 diff + `tick_on` 词表（现仅 `"$modifier.source"`）；`until` 事件到期形态未落地，写了编译期炸指路 | `含未知键 'x'` / `非法值 'x'` / `until 事件到期形态未落地` |
| termination.mode 实现状态 | 四模式词表外拼错炸（枚举闸）；词表内未实装值编译期炸指路（实现集唯一源 `stage_compiler.TERMINATION_MODES_IMPLEMENTED`——现四模式均已实装：fixed_av AV 截断 / kill_target 对面全灭判停 / survival / wipe 通则双分支+AV 预算外框，2026-10-12） | `已登记但未实现` |
| inline hooks 拒绝 | build.yaml inline 角色不支持 `hooks:` 块——机制 DSL 只走模板文件通道（`data/sim_templates/characters/`） | `inline 角色不支持 hooks: 块` |
| summons 块校验 | 角色模板 `summons:` 块（12_summon v1.2 已落地）：每个召唤物定义做已知键 diff（`name`/`inheritance`/`base_stats`/`capabilities`/`actions`/`hooks`/`max_hp_ratio`/`custom_resources`）、capabilities 键词表 + bool 闸、inheritance 合法值（`"full"`/`"none"`/stat 字段名列表，none 时 base_stats 必填 hp）、`max_hp_ratio` 须正浮点、`custom_resources` 与角色模板同一值块闸、actions/hooks 与角色模板同一编译闸 | `含未知键 'x'` / `inheritance 非法值` / `须为 bool` / `max_hp_ratio 须为正数` |
| 累积模式闸 | hook `accumulated: true` 必须有 `flush_triggers`（队列永不消费=静默吞）；`flush_triggers` 逐事件过契约闸；`target_filter` 写了但未声明 `accumulated` 按指路炸（`23_event_hook_system.md` §23.9，已接线） | `无 flush_triggers` / `引用未登记事件` / `未声明 accumulated` |
| 装备模板闸 | 光锥模板顶层键词表（`light_cone_id`/`name`/`rarity`/`path`/`base_stats`/`lookup_tables`/`variable_bindings`/`notes`/`hooks`/`custom_resources`/`caveats`）；遗器套装模板顶层词表（含 `custom_resources`/`caveats`）+ 套装件词表（`desc`/`stat_effects`/`hooks`）；`variable_bindings` 语句形态（`self.<名> = <表达式>`）+ `lookup_table` 表名/越界炸（装备机制通道 2026-09-06 已接线） | `含未知键 'x'` / `语句形态非法` / `未知表` / `越界` |
| caveats 闸 | 角色/光锥/遗器模板顶层 `caveats:` 机读键（纯元数据不进结算）：列表形态 + 条目键词表（`text`/`level`/`mechanism`）+ `text` 必填非空 + `level` 词表（`approx`=按近似建模方向已知有偏 / `pending`=官方未定待实测）——非列表/缺 text/未知 level/未知键一律编译期炸（`build_compiler._check_caveats`） | `caveats 须为列表` / `缺 text` / `level 非法值 'x'` / `含未知键 'x'` |
| 资源值块闸 | `custom_resources` 值块键词表（`16_custom_resources.md` §16.2）；内建 `energy` 块指路炸（三段式未接）；`scope: team` / `host != self` / `persist_across_battles` / `activation_grant` / `ult_threshold` 多档列表按"已登记未消费"指路炸；`max` 须数值或 `"inf"`；`overflow_mode: "bank"` 必配数值 `bank_max` + 契约事件 `bank_refund` | `含未知键 'x'` / `已登记未消费` / `不是总线契约事件` |

### 13.3 DSL 静态检查

| 检查项 | 说明 | 严重程度 | 状态 |
|--------|------|---------|------|
| 变量引用 | `$self.xxx` 必须对应 Actor 已声明字段（如 `base_stats.max_hp`）或本模板 `variable_bindings` 中绑定的变量 | error | **已落地**（2026-09-07：`_SELF_NS_FIELDS` 白名单 + `dmg_<元素>` 前缀 + owner 绑定参数放行；hook condition / effects 数值槽 / stat_effects 字符串值三道过闸） |
| 资源平铺键引用 | `res_<rid>` 引用的资源须可静态证真：同 actor `custom_resources` 已声明 ∪ 同 hooks 块有写账（内部 `_` 闩免声明惯例）∪ 引擎/糖内部件（`_state_actions_*`/`_tl_*`） | error | **已落地**（2026-09-12：hook condition / effects 表达式槽 / 秘技双通道对账——万敌 `res__charge` 错拼实证，错拼进白名单求值纪律运行期按不触发=静默死钩；`build_compiler._check_res_refs`） |
| 事件载荷字段引用 | `$event.<字段>` 必须 ∈ 该事件注册载荷（`sim/bus.py` `DEFAULT_PAYLOAD_FIELDS`）∪ ctx 默认键（`insert`/`cancel`/`targets`） | error | **已落地**（2026-09-12：hook condition / effects 表达式槽 / `target_filter` / 字符串 target 选择器对账——丹恒 `$event.crit` 错拼实证；发射侧 `bus.emit`/`waterfall` 入口同表校验；注册表与 AST 收割闸双向同步，`tests/sim/test_event_payload_registry.py`） |
| 资源 ID | 引用的 `resource_id` 必须存在 | error | **已落地**（2026-09-07：编译期收尾交叉校验——actions/hooks 引用资源 ∈ 全队 decl 并集（bank 派生已注册；内部 `_` 前缀放行），见 `build_compiler._final_cross_checks`） |
| 表达式语法 | 受限表达式 DSL 的 parser 检查 | error | 现役（= §13.2 表达式预编译闸，`sim_schema/expression.py`） |
| 非法函数 | 表达式中只允许白名单函数 | error | 现役（同上——白名单三层校验，非白名单函数编译期炸） |
| 模板引用 | `build.yaml` 中的 `character_template` 必须存在于模板索引 | error | 现役（`_load_template`：不存在 FileNotFoundError / 同 ID 撞名炸；`legacy=True` 改查 `<ref>_*_legacy.yaml`、`enhanced` 命中排除 `_legacy` 后缀——加强双轨同根共存不撞名） |
| 版本选边 | `member.version` ∈ {`enhanced`（默认=加强后）/ `legacy`（加强前）}；3.4 加强双轨角色编译期选模板文件，inline 角色写 version 无意义 | error | **已落地**（2026-09-14：`_TEMPLATE_VERSIONS` 词表闸 + `_load_template(legacy=)` 分流——错拼/inline 滥用/缺 legacy 文件三态都炸不静默吞；镜流 1212 双文件试点，`tests/templates/test_jingliu_template_e2e.py`） |
| 重复 ID | `actor_id`、`modifier_id`、`zone_id` 等不能重复 | error | **部分落地**（2026-09-07：`actor_id`（队伍成员 + 召唤物 + 跨模板召唤物撞名）编译期炸；`modifier_id`（singleton 替换语义允许刷新，不判）/ `zone_id`（zone 体系未实装）未接闸） |
| override 冲突 | 同一属性多个 `override` modifier 可能同时生效（静态可判的叠加场景） | error | **已落地**（2026-09-07：初始 modifier 集同 stat 多 override 来源编译期炸） |
| override 互斥 | 同一 modifier 同时携带 `override` 与 `flat_bonus`/`scaling_from_source` | error | **已落地**（2026-09-07：`_validate_modifier_spec`——同 stat 同现 override 与 flat/scaling 编译期炸） |
| 事件可改性 | `modify_event` 用于 `emit`（只读）事件，或 `event_updates` 键超出可改白名单（`amount` / `target` / `targets` / `cancel` / `source` / `action_type`） | error | 部分现役（bus 层运行期闸：emit 事件禁 waterfall、改写键白名单 v0.1 仅 `amount`/`cancel`；`modify_event` effect_type 未收编——写了编译期炸，见 `23_event_hook_system.md` §23.6） |
| 发射点对账（引擎侧） | 引擎每个状态变更操作必须在 `23_event_hook_system.md` §23.4 对账表有对应发射点登记（生成式发射原则） | error | **设计原则，未接闸**（见下注） |

> 末行"发射点对账"是**设计原则**（生成式发射——引擎每个状态变更操作应强制自动发射），**未接机器闸**：不存在"引擎变更操作清单 ↔ §23.4 表"的双向校验。现役对账 = §13.2 事件契约闸（模板 hook `event` 必须 ∈ `sim/bus.py` DEFAULT_CONTRACT，写了编译期炸）+ lint 事件契约闸（§23.4 表"状态"列 ↔ DEFAULT_CONTRACT，`tests/docs/test_doc_lint.py`）——两个都是"模板/文档 ↔ 契约"方向，不罩引擎发射点全集。
>
> 2026-08-15 落地

### 13.4 传统校验规则

| 类别 | 规则 | 严重程度 | 状态 |
|------|------|---------|------|
| 角色数量 | 上限 4 个 | error | **已落地**（2026-09-07，`build_compiler` 队伍人数闸） |
| 敌人数量 | 每波次上限 10 个 | error | **已落地**（2026-09-07，`stage_compiler` 首波/波次闸） |
| 波次数 | 上限 10 个 | error | **已落地**（2026-09-07，同上） |
| 轮次 AV | 首轮/后续 AV >= 1 | error | 现役（`Cycle.__post_init__` 绑定期炸，见 `sim_schema/encounter.py`） |
| 最大轮次数 | 上限 99 | error | **未落地**（轮次配置无 max_cycles 静态闸——`Cycle.max_cycles` 为运行期截断配置，溢出语义属运行期） |
| 等级 | 角色 1-80；敌人/召唤物 1-120（深渊 95、异相仲裁 120）；光锥 1-80；遗器强化 ≤ 稀有度上限（5★15 / 4★12 / 3★9 / 2★6） | error | **部分落地**（2026-09-07：角色 1-80 / 敌人 1-120 编译期炸；光锥等级（build 声明不校验，模板自带等级列）/ 遗器强化档（无强化等级字段进编译通道）未接闸） |
| 速度 | 必须 > 0 | error | **已落地**（2026-09-07，角色/敌人 spd ≤ 0 编译期炸） |
| 能量 | 当前 <= 上限 | error | **未落地**（运行期状态非编译期可判——布场能量由 `initial_energy_ratio` 驱动，钳制在引擎；无静态实例） |
| 韧性 | 当前 <= 上限 | error | **未落地**（同上——运行期韧性由引擎按条模型维护，无静态实例） |
| 暴击率 | 建议 0-1 | warning | **已落地**（2026-09-07：越界 `warnings.warn`（warning 通道 = Python warnings；不炸）） |
| 战技点 | current <= max | error | **未落地**（运行期 clamp 已保证（`_adjust_skill_points`），静态输入无 SP 初值通道——无静态实例） |
| policy 结构 | `mode: rule_based\|scripted\|hybrid`；`script` 的 actor/action 可解析校验（turn ≥1 整数、条目键词表）；rule_based 写 `script` 指路炸 | error | **已落地**（2026-09-06，回放变体）；`state_resources` / `state_hooks` 仍未接线（`_POLICY_KEYS` 无此二键——写了编译期炸） |

### 13.5 表达式白名单

#### 13.5.1 通用变量

| 变量 | 说明 | 可用位置 | 状态 |
|------|------|---------|------|
| `$self.xxx` | 当前 actor 字段 | 任意表达式 | 已接线（hook ctx：hp/energy/state 急切 + 面板键惰性，见 `sim/hooks.py` `_HookSelfNS`；公式层面板喂入） |
| `$resource.xxx` | 资源当前值 | 任意表达式 | **无注入点**——hook ctx 实际**平铺** `res_<id>`（如 `res_fire_seed`）；写 `$resource.xxx` 运行期"未定义变量"炸 |
| `$event.xxx` | 事件上下文 | 事件响应全域（hook / modifier trigger / summon trigger / hit_condition） | 已接线（hook ctx / hit_condition ctx 注入；字段见 `23_event_hook_system.md` §23.4 payload 列） |
| `$target.xxx` | 目标 actor 字段 | 逐目标求值槽（`deal_damage` 的 `amount` / `heal` 的 `ratio`/`amount` / `gain_energy` 数值槽） | **已接线**（per-target 注入，详见 `22_syntax_reference.md` §22.4；其余槽无注入点——写了运行期"未定义变量"炸） |
| `$build.xxx` | build 配置 | `variable_bindings` 求值表达式 | **已接线**（光锥通道：`$build.light_cone.superimposition`——见 `22_syntax_reference.md` §22.3 注；其余键未注入） |
| `$prev.xxx` | 同一 hook effects 链前一个 effect 的主数值结果（`actual_amount`） | 仅 hook effect 数值槽 | **已接线**（2026-09-06，与 `$last` 同值——合并命名） |
| `$last.xxx` | hook effects 链中上一个 effect 的主数值结果（`deal_damage`/`heal` 记 `actual_amount` 合计） | 仅 hook effect 数值槽 | **已接线**（2026-09-06——`23_event_hook_system.md` §23.7；链首引用字段按求值失败口径） |
| `$modifier.xxx` | modifier 相关事件的 payload 件（`modifier_id` / `source` 施加者） | hook condition / effect 表达式（modifier 事件语境） | **已接线**（2026-09-06——发射点供给/实例反查兜底；`after_remove_modifier` payload 已带 `source`） |
| `$team.xxx` | 队伍级聚合字段 | hook condition / policy 表达式 | **已接线**（2026-09-07——`engine.team_namespace()` 注入 hook ctx 与 policy ctx；字段与聚合口径见 `22_syntax_reference.md` §22.4 / `14_policy.md` 变量表） |
| `$mod` | `filter` 中绑定的待审 modifier 实例 | 带 `filter` 的 effect 通用（`remove_modifier` / `adjust_duration` 等） | **已接线**（2026-09-07——`remove_modifier.filter` 首通道（命名空间已入 `_NS_PATTERN` 词表），长夜月 141304 天赋净化控制族；其余带 filter 的 effect 写了仍炸） |

#### 13.5.2 effect 表达式白名单（`amount` / `condition` / `target_filter` 等）

> **唯一事实来源**：`sim_schema/expression.py` 的 `EFFECT_FUNCTIONS`（`parse(layer="effect")` 校验，
> 非白名单函数编译期炸）。函数语义与逐函数实现状态表见 `22_syntax_reference.md` §22.4——
> 该表"状态"列与白名单的一致由 lint 词表闸（闸 14）保证；本节不再另列副本（防腐——闸 14 罩 §22.4，不罩本节）。
> 标"未实现"的函数写了编译期炸。

#### 13.5.3 全局公式白名单（`sim_schema/rulebook.yaml`）

在 effect 表达式白名单基础上，额外允许：

| 函数 | 说明 |
|------|------|
| `random()` | 均匀随机数 `[0, 1)`，仅用于公式层随机判定 |
| `lookup_table(name, index)` | 查本模板内嵌表（`variable_bindings` 主通道） |

> 与 `22_syntax_reference.md` §22.10 互为镜像，唯一事实来源为 `sim_schema/expression.py` 白名单常量。

### 13.6 目标态：Pydantic 字段约束

迁移到 Pydantic v2 后，以下校验由字段约束自动完成：

| 字段 | 约束 |
|------|------|
| `actor_type` | `Literal["character", "monster", "summon"]` |
| `modifier_type` | `Literal["buff", "debuff", "shield", "heal"]`（dot/control 并入 `debuff_kind`，见 04_modifier.md §4.1） |
| `level` | 按 `actor_type` 区分：character `Field(ge=1, le=80)`；monster/summon `Field(ge=1)`（敌人可达 95/120 级） |
| `spd` | `Field(gt=0)` |
| `energy` | `Field(le=max_energy)` |
| `toughness` | `Field(le=max_toughness)` |
| `actor_state` | `Literal[...]`（见 `17_actor_state.md`） |
| `resource_id` | 字符串，非空 |

复杂跨字段规则用 `@model_validator` 实现。

---
