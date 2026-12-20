## 22. DSL 语法参考 (Syntax Reference)

> **实现说明**：本文档按 Pydantic v2 类型描述目标 schema。当前代码仍使用 `@dataclass`，Pydantic 迁移尚未完成。文档是前瞻性定义，代码会后续对齐。

### 22.1 总览

`sim_schema` DSL 是基于 YAML/JSON 语法的声明式配置语言，用于描述角色/光锥/遗器/敌人/关卡的战斗机制。

它由三部分组成：

1. **数据声明语法**：YAML/JSON 本身（字段、列表、字典、字符串）
2. **变量绑定语法**：`variable_bindings` 字段中的 `lookup_table()` 和 `if` 语句
3. **表达式 DSL**：`amount`、`condition`、`target`、`in_zone_filter` 等字段中的受限表达式

### 22.2 文件格式

模板文件使用 `.yaml` 或 `.json`：

```yaml
# 示例（语法形态示意——对应真实文件 data/sim_templates/characters/1001_三月七.yaml；
#  但 lookup_tables/variable_bindings 未接线，写了编译期炸，见 §22.3 注）
actor_id: "1001"
name: "march_7th"
path: "preservation"
damage_type: "ice"

lookup_tables:
  base_hp_by_level: [1200, 1300, 1400]
  basic_scaling: [0.50, 0.55, 0.60]

variable_bindings:
  - self.base_hp      = lookup_table("base_hp_by_level", index=$build.level - 1)
  - self.basic_scaling = lookup_table("basic_scaling",  index=$build.skill_levels.basic - 1)

actions:
  - action_id: "100101"
    action_type: "basic"
    effects:
      - effect_type: "deal_damage"
        amount: "$self.atk * $self.basic_scaling"
```

### 22.3 `variable_bindings` 语法

> **实现状态**：**光锥通道已接线**（2026-09-06，见 `15_data_separation.md` §15.6——求值产物经
> `$self.<param>` 命名空间供 hook 表达式消费，`$build.light_cone.superimposition` 已注入）；
> **角色模板仍未接线**（`_CHAR_TEMPLATE_KEYS` 无 `lookup_tables` / `variable_bindings` 键，写了编译期炸——
> 等级表已内联在 actions.scaling，边际价值低缓议）。本章示例的角色级绑定（`$build.level` 等）不可编译。

每个模板通过 `variable_bindings` 字段把 build 配置转换成具体数值。

#### 查表绑定

```yaml
self.<var_name> = lookup_table("<table_name>", index=<expression>)
```

`lookup_table` 查找本模板内嵌的 `lookup_tables[<table_name>][<index>]`。

> `lookup_table` 用于 `variable_bindings` 与全局公式层；**effect 表达式层未实现**（写了编译期炸）——effect 中先通过 `variable_bindings` 绑定到 `$self.xxx`，再读取该变量，以保持 effect 简洁。

#### 条件覆盖

```yaml
if <condition>:
    self.<var_name> = <value>
```

常用于星魂/行迹 patch：

```yaml
variable_bindings:
  - self.clear_ratio = lookup_table("skill_clear_ratio", index=$build.skill_levels.skill - 1)
  - if $build.eidolon >= 6:
      self.clear_ratio = 0.12
```

#### 命名空间

- `self.xxx`：本模板变量（角色/光锥/遗器/敌人实例）
- `$self.xxx`：运行时表达式中对当前实例的引用
- `$self.memosprite.xxx`：忆灵属性（仅角色模板）

> **战前 / 大世界输入（开放命名空间）**：大世界判定结果不进 schema 关键字——
>
> - **计数类**（飞霄秘技牵引敌人数 `pulled_count` 等）由战前策略层注入，经 `variable_bindings` 绑定为模板变量，effect 表达式以 `$self.xxx` 读取（数值用变量）。
>
> 2026-08-15 落地。注：秘技"未命中敌人不消耗秘技点"（黄泉/姬子•启行）属大世界现象，**不建模**（2026-08-15 裁决，见 `../../../../docs/mechanics/12_technique_system.md` §12.4 末注）

### 22.4 表达式 DSL

表达式用于 `amount`、`condition`、`target`、`in_zone_filter` 等字段。

#### 白名单变量

| 变量 | 含义 | 可用位置 | 状态 |
|------|------|---------|------|
| `$self.xxx` | 当前 actor 字段/变量 | 任意表达式 | 已接线（hook ctx：hp/energy/state 急切 + 面板键惰性；公式层面板喂入） |
| `$resource.xxx` | 自定义资源当前值 | 任意表达式 | **无注入点**——hook ctx 实际**平铺** `res_<id>`；写 `$resource.xxx` 运行期"未定义变量"炸 |
| `$event.xxx` | 事件上下文 | 事件响应全域（hook / modifier trigger / summon trigger / hit_condition；完整字段见 `23_event_hook_system.md`） | 已接线（hook ctx / hit_condition ctx 注入） |
| `$target.xxx` | 主目标字段 | 逐目标求值槽（`deal_damage` 的 `amount` / `gain_energy` 数值槽 / `heal` 的 `ratio`/`amount`） | **已接线**（2026-09-12——per-target 注入；2026-09-24 `deal_damage.amount` 补口——宿主函数读 `$target` 同槽拆包，桑博 1108 E4 首实例；其余槽无注入点，求值失败按不生效处理） |
| `$build.xxx` | build 配置 | `variable_bindings` condition / effect `condition` | **无注入点**（绑定层未接线，见 §22.3 注） |
| `$prev.xxx` | 同一 hook effects 链前一个 effect 的主数值结果（`actual_amount`） | 仅 hook effect 数值槽 | **已接线**（2026-09-06，与 `$last` 同值） |
| `$last.xxx` | hook effects 链中上一个 effect 的主数值结果（`deal_damage`/`heal` 记 `actual_amount` 合计；`remove_modifier` 记 `removed_count` 实际摘除总数，含 0） | 仅 hook effect 数值槽与 effect `condition` | **已接线**（2026-09-06——`23_event_hook_system.md` §23.7；链首引用字段按求值失败口径） |
| `$team.xxx` | 跨 actor 聚合：我方全员逐值列表（`atk` / `hp` / `max_hp` / `spd` / `energy` / `broken` / `actor_id`，all_allies 同口径）——外套白名单聚合函数（`max($team.atk)` / `sum($team.broken)` / `count($team.atk)`） | hook condition / policy 表达式 | **已接线**（2026-09-07，`engine.team_namespace()` 注入 hook ctx 与 policy ctx） |
| `$modifier.xxx`（`modifier_id` / `source` / `stacks` / `duration` / `max_stacks`） | modifier 相关事件的 payload 件（`source`=施加者——挂在他人身上的 modifier 引用施加者；`stacks`/`duration`/`max_stacks` 读目标持有的 modifier 实例，查无按 0；**注意 `max_stacks` 复数**，映射 `modifier.max_stack` 字段——区别于 dot 跳伤语境 `$modifier.max_stack` 单数） | hook condition / effect 表达式（modifier 事件语境） | **已接线**（2026-09-06——命名空间已注册；`after_remove_modifier` payload 已带 `source`，实例反查兜底） |
| `$snapshot.xxx` | 施加者攻击侧快照包（`atk`=施加者攻击快照、`max_hp`=施加者有效生命上限快照 + `ability_multiplier`/`dmg_boost_multi`/`ehr_multi` 等 dot_snapshot_ctx 键）——施加时刻存件，跳伤时只读 | **仅 dot_ratio 跳伤时求值表达式**（`04_modifier.md` dot 字段节） | **已接线**（2026-09-22——DoT 双通道合并，`pipeline._dot_tick_expr_ctx` 注入；其余语境无注入点，编译闸 `_check_dot_tick_expr` 拦截语境外引用） |
| `$mod` | `remove_modifier` 的 `filter` 中绑定的待审 modifier 实例（字段：`modifier_id` / `modifier_type` / `debuff_kind` / `control_kind` / `dispellable` / `behavior_flags` + 合成 `kind`——免疫判定同口径 `debuff_kind or (control if control_kind else modifier_type)`；单旗标摘除写 `'<flag>' in $mod.behavior_flags`） | 仅 `remove_modifier.filter` | **已接线**（2026-09-07——长夜月 141304 天赋"驱散控制类 debuff"族，见 `05_effects.md` §移除 modifier） |

> **dot_ratio 跳伤时求值语境**（2026-09-22，闭合三命名空间 + 内建数学函数）：
> `$self`=持有者现值（挂 modifier 的敌方——有效面板，同 `_SELF_NS_FIELDS` 白名单）、
> `$snapshot`=施加者攻击侧快照包（上行）、`$modifier`=modifier 自身实例（`stacks` /
> `duration` / `max_stack` / `modifier_id` / `dot_element`——与上行 modifier 事件语境
> 字段集不同，以跳伤语境为准）。只注入内建数学函数（`min`/`max`/`abs`/`round`/
> `clamp`/`sum`）——宿主函数（`stacks`/`has_modifier`/...）不注入，持有者/快照/层数
> 一律命名空间直读（层数读 `$modifier.stacks`，非 `stacks()` 函数）。表达式值即当跳
> 基数（不再 ×快照 atk/×stacks）。首实例：黑天鹅 1307 奥迹 base+inc×($modifier.stacks−1)、
> 海瑟音 1410 裂伤 min(20%×$self.max_hp, 25%×$snapshot.atk)。

#### 白名单函数

> **唯一事实来源**：`sim_schema/expression.py` 的 `EFFECT_FUNCTIONS` / `FORMULA_FUNCTIONS`
> （`parse()` 按 layer 校验，非白名单函数编译期炸）。本表"状态"列与白名单的一致由
> lint 词表闸保证（`tests/docs/test_doc_lint.py`）——**标"未实现"的函数写了编译期炸**。

| 函数 | 说明 | 状态 |
|------|------|------|
| `chance(N)` | N% 概率判定（仅 condition 上下文） | 已实现（白名单层）；**hook 宿主不注入 rng**——hook condition 里写了运行期求值失败按不触发处理（⚠ 日志；公式层 rng 已注入） |
| `mechanic_chance(p)` | 机制概率判定（p ∈ [0,1]，**可变概率变量通道**——概率载体 = 自定义资源，衰减/重置用 `set_resource`/`gain_resource` 表达式原语；roll 由 pipeline（zagreus）真掷同 seed 复现、expected 按 ≥0.5 生效，与 `roll_debuff_apply` 同一期望口径——银狼 LV.999 Top Loot Box 族） | **已实现**（2026-09-07，hook 宿主函数 `_hook_functions`——hook condition 可用（与 `chance(N)` 的 rng 缺口不同路） |
| `in_zone(zone_id)` | 目标是否在指定 zone 内（仅 condition 上下文） | 已实现（白名单层）；**无宿主实现**——`sim/hooks.py` `_hook_functions` 不含，写了运行期"无宿主实现"炸（hook 条件里同按不触发处理） |
| `zone_owner()` | 返回 zone 的拥有者（见 19_zone_system.md） | 未实现（写了编译期炸） |
| `min(a, b)` / `max(a, b)` | 最值 | 已实现 |
| `sum(iterable)` | 求和（如 `sum($team.taunt)`） | 已实现 |
| `clamp(x, lo, hi)` | 裁剪到 [lo, hi] | 已实现 |
| `abs(x)` / `round(x)` | 绝对值 / 四舍五入 | 已实现 |
| `random()` | 均匀随机数 `[0, 1)`（仅全局公式层，见 §22.10） | 已实现（仅公式层） |
| `roll(key)` | 执行级随机绑定：一次行动执行内首次求值采样一次（消耗主流）并绑定执行帧，后续读取零消耗；hook 级 condition（快照层）只许读已绑定键，读未绑定显式报错（禁止采样）；无活动执行帧显式报错（见 `23_event_hook_system.md` §23.15） | **已实现**（2026-10-22，hook 宿主函数 `_hook_functions` 注入——effect/命中域可采样，condition 域只读；公式层无宿主实现，写了运行期"无宿主实现"炸） |
| `lookup_table(name, index)` | 查本模板内嵌表；主要用于 `variable_bindings` | 公式层已实现（白名单层）——但**无宿主注入**（rulebook 求值不传 `functions`，写了运行期"无宿主实现"炸；`variable_bindings` 主通道未接线，见 §22.3 注）；**effect 层未实现**（effect 表达式写了编译期炸） |
| `min_by(collection, key)` | 返回集合中 `key` 最小的元素（如 `min_by(enemies, 'stacks')`，集合参数可用 `enemies` / `allies`；用于 target 表达式） | 未实现（写了编译期炸） |
| `unique_sources(resource_id)` | 资源的来源去重计数（需资源声明 `provenance: true`，见 `16_custom_resources.md` §16.13；"当前持有"口径，耗尽清空重计） | **已实现**（2026-09-06，hook 表达式函数白名单） |
| `has_modifier(target, modifier_id, source="")` | 目标是否持有指定 modifier 实例；可选 `source` 按施加者 `source_id` 窄化（空串=全部来源，目标/来源查无均返回 0。Unicorn `CasterFilter` 目标过滤是首个实例） | 已实现 |
| `has_behavior_flag(target, flag)` | 目标当前任一 modifier 的 `behavior_flags` 是否含指定原始旗标；只读取旗标载体，不从可选性、控制或 DoT 状态反推。敌人 `ByContainBehaviorFlag` 中无专门语义映射的原始旗标（如 `Stealth`、`MuteHitH`）共用此直译通道，查无 actor 返回 `0.0` | **已实现**（2026-11-17，hook 表达式函数白名单） |
| `modifier_source(target, modifier_id)` | 目标所持指定 modifier 的原施加者 `source_id`；查无 actor 或实例返回空串。用于死亡前 `CasterFilter` / 转移时读取回调件来源，不把携带者误当施加者 | **已实现**（2026-10-21，hook 表达式函数白名单） |
| `modifier_kind(target, modifier_id)` | 目标所持指定 modifier 的实际类别：`debuff_kind or control_kind or modifier_type`；查无 actor 或实例返回空串。供 Remodifier.StatusTypeMask 等按实例类别过滤的通道 | **已实现**（hook 表达式函数白名单） |
| `character_id(target)` | 目标角色实例 ID 的模板段（与 ConfigAI 相同，去掉 `__` 后的阶段/关卡实例后缀；查无 actor 返回空串。`ByCompareCharacterID` 的逐目标直译通道） | **已实现**（2026-10-21，hook 表达式函数白名单） |
| `monster_id(target)` | 目标怪物实例 ID 的模板段（与 ConfigAI 相同，去掉 `__` 后的阶段/关卡实例后缀；查无 actor 返回空串。`ByCompareMonsterID` 的逐目标直译通道） | **已实现**（2026-10-21，hook 表达式函数白名单） |
| `monster_rank(target)` | 目标的怪物等级数值（与 ConfigAI 同一份 `MONSTER_RANK_VALUES`：Minion=1 / MinionLv2=2 / Elite=3 / LittleBoss=4 / BigBoss=5；无 policy 或未知等级返回 0。`ByCompareMonsterRank` 的直译通道） | **已实现**（2026-10-21，hook 表达式函数白名单） |
| `controlled(target, kind="")` | 目标是否**受控**——持有任一控制类 modifier（合成 `kind == "control"` 口径，与硬免疫判定 / `$mod.kind`（本表上方命名空间行）同漏斗：`debuff_kind == 'control'` 或 `control_kind` 非空或 `modifier_type == 'control'`；可选第二参数按 `control_kind` 精确过滤，如 `controlled($event.source, 'dominate')`；目标不在场返回 `0.0`，与 `has_modifier` 缺省同口径。长夜月 1141307"忆质 ≥16 且不受控才可用"是首个真实实例（action `available_if` 宿主，2026-09-07 同批落地） | **已实现**（2026-09-07，hook 表达式函数白名单——hook/`available_if`/条件光环三宿主；可选 kind 过滤后续收编） |
| `action_disabled(target)` | 目标是否持有任一 `prevent_action` modifier（与 ConfigAI `DisableAction` 及回合行动阶段同口径；不等于 `controlled`——支配/暴怒可无禁行动件，非控制类 modifier 也可禁行动。敌方 Ability `ByContainBehaviorFlag` / `AbortBehaviorFlags` 直译通道；查无 actor 返回 `0.0`） | **已实现**（2026-10-21，hook 表达式函数白名单） |
| `immune_debuff(target)` | 目标是否持有已启用的全减益免疫件：`grants_immune` 同时含 `debuff` / `dot` / `control`，与敌人原始 `ImmuneDebuff` 同口径；单独控制免疫不算。目标解析同 `has_modifier`，查无 actor 返回 `0.0` | **已实现**（2026-11-16，hook 表达式函数白名单） |
| `unique_target(name)` | 返回全局 UniqueName 当前绑定的 actor_id；名称未绑定返回空串。与目标代数 `pool: "unique:<name>"` 共用 `$level.dynamic_targets`，用于敌人 `TargetFetchUniqueNameEntity` 和 `_BattleEvent_<名称>` 别名；是否仍存活由 `actor_alive` 等谓词另行判定 | **已实现**（2026-11-16，hook 表达式函数白名单） |
| `stacks(target, modifier_id)` | 目标持有的指定 modifier 层数（目标无该 modifier 时返回 **0**——缺省值语义钉死；priority 选择器的 key 表达式等，后期增补）。hook 层目标解析与 `has_modifier` 同通道（actor_id / ActorState / 目标代数 `$it` 命名空间——**跨 actor 读**；昔涟 1141519「天空」层数门控是首个跨 actor 实例，2026-09-07 放开） | 已实现 |
| `modifier_duration(target, modifier_id)` | 目标持有的指定 modifier **剩余时长**（目标解析与 `stacks` 同通道；查无 actor 或无该 modifier 返回 `0.0`。敌方 Ability `ByCompareModifierValue.ValueType=LifeTime` 直译通道，金人惩戒模式剩余一回合时退出是首个实例） | **已实现**（2026-10-20，hook 表达式函数白名单） |
| `sum_stacks(modifier_id, side="enemy")` | 当前在场单位指定 modifier 的**总层数**（`side` 只取 `"ally"`（我方）/ `"enemy"`（敌方，默认）/ `"all"`（双阵营），其他值运行期报错；死亡/放逐单位不计）。用于跨单位聚合同类计数资源；720-Degree Review 将 Grunt 的 Performance Point 汇总给 Team Leader 是首个实例 | **已实现**（2026-10-20，hook 表达式函数白名单） |
| `enemies_alive()` | 当前存活敌人数（"敌方全体行动完毕"类阈值条件的计数源——反击/叠层族；与 `stacks` 同宿主通道，已落地） | 已实现 |
| `damageable_enemies()` | 仍可被削减生命值的敌人数（存活且无任何 `hp_lock` 件——官方"敌方无法被继续削减生命值"判定源，与 `enemies_alive` 同宿主通道；1510 姬子•启行「拓星者」致命/锁血立即最后一击首实例） | **已实现**（2026-09-23，hook 表达式函数白名单） |
| `hp_locked(target)` | 目标是否持有任一 `hp_lock` modifier；与死亡链锁血钳制及 `damageable_enemies` 共用同一判定，查无 actor 返回 `0.0`。敌人 `ByTargetLockHP` 的直译通道 | **已实现**（2026-11-23，hook 表达式函数白名单） |
| `broken_of(target)` | 目标是否处于弱点击破状态（`ActorState.broken` 直读——击破查询正式通道：素裳剑势必触发段/杰帕德/饮月"击破关联"族与飞霄 1220 终结技逐击切换首实例；目标解析与 `has_modifier` 同通道——actor_id / ActorState / `$self` / 目标代数 `$it` 反查，查无返回 0） | **已实现**（2026-09-14，hook 表达式函数白名单） |
| `count(x)` | 列表/集合长度（命中目标数计数——缇宝境界"每命中 1 目标 1 段"族；宿主实现 `sim/hooks.py`） | 已实现 |
| `count_selected(pool, where="true", include_unselectable=false)` | 按目标代数 `pool → where` 过滤后的存活目标数（与 effect `target` 共用求值器；字符串 `pool` 取 `self` / `allies` / `enemies` / `all`，不支持 `$event` 池；`where` 继承当前 `$event` / `$self`，可按事件主目标做左右站位或 modifier 过滤；第三参为真时保留不可选单位。也接受目标代数 dict/JSON，支持 `$event` 池与 concat，缺事件字段的子项按 0 候选；`include_dead: true` 时保留死亡实体，含 `$event.targets` / `$event.hit_targets`。Retarget 空候选判断用此形态，剔除 mode/take/order_by，不消耗随机流） | **已实现**（2026-10-21，hook 表达式函数白名单；2026-11-17 补齐事件命名空间、不可选标志透传与目标规格计数） |
| `count_modifier(modifier_id, ...)` | 持有任一指定 modifier 的**存活单位数**；多个 ID 按 OR 匹配，同一单位不重复计数；可选 `side="ally"`（默认）/ `"enemy"` / `"all"`。Sixfold Plenilune 在攻击开始时快照锁定与候补标记的目标数，是首个实例 | **已实现**（2026-10-20，hook 表达式函数白名单） |
| `debuff_count(target)` / `debuff_count(target, source)` | 目标当前 debuff 总数（求值期现场数，单一事实源；替代 host 计数资源+成对 hook 手工对账）。口径 = 游戏「负面状态」——debuff/dot/control 全计（与硬免疫判定 `$mod.kind` 同漏斗：`debuff_kind or (control if control_kind else modifier_type) != 'buff'`）；按 modifier 实例数，`stacks` 不展开（同源覆盖/异源并存口径）。`source` 参（2026-10-12）：非空时窄化为「指定施加者（modifier `source_id`）施加的负面效果」计数——23047 魂迷「装备者施加的负面效果」/24003「装备者施加的 DoT」来源检索族首实例；空串 = 全口径。目标解析与 `has_modifier` 同通道，查无返回 `0.0` | **已实现**（2026-09-16，hook/`available_if`/条件光环/目标代数/hit_condition 命中域五宿主同槽——21001/23007/23020 按数增益族首实例；`source` 参 2026-10-12 同槽扩编） |
| `has_debuff(target)` | 目标是否持有任意 debuff（存在性谓词；`debuff_count(target) > 0` 的语义糖——落地名 `has_debuff`，与 `debuff_count` 同口径同通道） | **已实现**（2026-09-16，五宿主同槽——117 死水 2pc「受负面状态影响的敌人」首实例） |
| `dot_count(target)` | 目标当前持有的 DoT 件数（`modifier_type == 'dot'` 严口径——控制/纯 debuff 不计；目标解析与 `has_modifier` 同通道，查无返回 `0.0`。116 幽锁 4pc「每承受 1 个持续伤害效果无视 6% 防御」首实例） | **已实现**（2026-09-16，五宿主同槽） |
| `dot_kind(target, kind)` | 目标是否持有指定**种类**的 DoT 件（种类词表 = `sim_schema/action.py` `DOT_KIND_ELEMENTS`——触电 `shock`（雷）/ 风化 `wind_shear`（风）/ 灼烧 `burn`（火）/ 裂伤 `bleed`（物理）；判定 = `modifier_type == 'dot'` 严口径（`dot_count` 同漏斗）且 `dot_element` 命中种类映射属性。kind 小写归一；**字面量参词表外编译期炸**（`expression._FUNC_LITERAL_ARG_VOCAB`），动态参运行期非词表值返回 `0.0`（false-y 安全缺省）。目标解析与 `has_modifier` 同通道，查无返回 `0.0`。21022 延长记号「触电或风化目标增伤」/21026 灼裂集合精确口径/23022 先知按类叠层族首实例） | **已实现**（2026-10-12，hook 表达式函数白名单——hit_condition 命中域同槽） |
| `dot_value(target, modifier_id)` | 目标指定 DoT modifier 的**当跳基数**（跳伤/引爆读数唯一事实源——`pipeline.dot_tick_base` 单漏斗：静态件=施加时快照 `ability_multiplier`×跳伤时刻层数、跳伤时求值表达式件=持有者现值+施加者快照现场求值、击破裂伤=`bleed_base_multi`×ratio；**乘区不在内**，dot_snapshot_ctx 里存了什么就读什么）。「引爆按原 DoT X%」族读数通道（卢卡 111104「85%×原裂伤」首实例）；目标解析与 `has_modifier` 同通道，查无 actor/无该 modifier/非 dot 类返回 `0.0` | **已实现**（2026-09-23，hook 表达式函数白名单） |
| `floor(x)` | 向下取整（阶梯换算前提） | 未实现（写了编译期炸） |
| `count_where(collection, condition)` | 集合中满足条件的元素数（逐元素绑定 `$it`；如 `count_where($event.targets, has_weakness($it, 'fire')) >= 2`——银河沦陷日族） | 未实现（写了编译期炸） |
| `max_over(collection, expr, condition?)` | 集合逐元素求值取最大值（与 count_where/min_by 同形；可选 condition 逐元素过滤。如 `max_over(enemies, "stacks($it, 'MOD_JQ_ASHEN')")`——椒丘/记忆主族；`max_over(enemies, "stacks($it, 'MOD_X')", "abs($it.position - $event.target.position) <= 1")`——相邻集合 = 位置算术，大黑塔族） | 未实现（写了编译期炸） |
| `resource_of(target, resource_id)` | 读取**他人**资源的当前值（跨 actor 资源读取唯一通道——provenance 聚合/persist/跨 actor 联动共用；`$resource` 仅自身。目标不在场/无该资源返回 `0.0`，与 `hp_of` 缺省同口径） | **已实现**（2026-09-07，hook 表达式函数白名单——长夜月 1413 忆灵技读忆师 Memoria（1141301/1141307 倍率基数）是首个真实实例，按"首个真实实例到达时再收"收编；目标解析与 `hp_of` 同通道） |
| `dynamic_of(target, dynamic_key)` | 读取目标动态值（任意 actor_id 的运行态优先，其次经 `CONFIG_AI_INITIAL_DYNAMIC_VALUES` 核定的初值；`AIFlag`/`AICounter`/`AICounter_01` 缺省为 1，其他键缺省为 0。保留键 `current_phase` 读取敌方当前阶段，缺省为 1。目标不在场返回 0，与 `resource_of` 同目标解析通道） | **已实现**（2026-10-20，hook/`available_if` 表达式函数白名单——布洛妮娅（幻象）强化时额外召唤首个实例） |
| `actor_type_of(target)` | 目标的 actor 类别（`character` / `monster` / `summon`——"我方目标"过滤写 `actor_type_of($it) != 'monster'`；目标不在场返回 `""`，与 `has_modifier` 缺省同口径） | **已实现**（2026-09-07，hook 表达式函数白名单——风堇 1140903 族） |
| `path_of(target)` | 目标的**命途**（英文 canonical key——`Actor.path` 已接线字段的 hook 条件消费口；"对同谐命途角色施放时不触发 X"族写 `path_of($event.target) != 'harmony'`，星期日 131302 同谐限制首实例；目标不在场/无命途返回 `""`，与 `actor_type_of` 缺省同口径） | **已实现**（2026-09-09，hook 表达式函数白名单） |
| `has_summon(target)` | 目标当前是否**持有在场召唤物**（存活未放逐、`summoner_id` 反指目标——"若目标持有召唤物则 X"存在性判定族，星期日 131302 增伤额外 +50% 首实例；目标不在场返回 `0.0`，false-y 安全缺省同口径） | **已实现**（2026-09-09，hook 表达式函数白名单） |
| `summoner_of(target)` | 目标的**忆师/召唤者** actor_id（`Actor.summoner_id` 直读——「装备者的忆灵」归属判定正式通道：`summoner_of($event.actor) == $self.actor_id`，替换 `has_summon($self)` 存在性近似（多忆师编队 A 的忆灵在场时 B 的机制误挂病灶——20021/21050/21054/21057/123/124/125/127 八件 2026-10-12 收编）；非召唤物返回 `""`。目标解析与 `stat_of`/`element_of` 同通道，查无返回 `""`（false-y 安全缺省同口径）） | **已实现**（2026-10-12，hook 表达式函数白名单） |
| `actor_alive(target)` | 目标当前是否**在场**（存活未放逐——"在场"判定正式通道；离场不离字典（dismiss 后 actor 仍在 `state.actors` 但 `alive=False`），`actor_type_of` 查表不含存活态故单独立谓词）。召唤物在场查询唯一事实源——`1222 _fy_on_field` / `1407 _nw_on_field` 手工记账闩绝育收编（死亡牵连/复活路径手账错位病灶）；先按完整 actor_id 精确反查，查无再按 `__` 前的模板基础 ID 回查（兼容关卡实例后缀）；查无/已离场/放逐返回 `0.0` | **已实现**（2026-09-17，五宿主同槽——灵砂余烬回响门控/遐蝶换技能互斥 `available_if` 首实例） |
| `hp_of(target)` | 目标的**当前** HP（跨 actor 面板读取——`$self.hp` 仅自身、`$team.hp` 仅聚合列表无 per-id 索引；目标不在场返回 `0.0`，与 `actor_type_of` 缺省同口径。遐蝶 1140703 死龙替身"任意队友承伤降至 1"的阈值判定族） | **已实现**（2026-09-07，hook 表达式函数白名单） |
| `max_hp_of(target)` | 目标的**有效生命上限**（跨 actor 面板读取——effective 口径与 `$self.max_hp` 同通道；目标不在场返回 `0.0`。昔涟 1141503 忆灵 HP% 同步（`hp_of / max_hp_of` 求百分比）族） | **已实现**（2026-09-07，hook 表达式函数白名单） |
| `energy_of(target)` / `max_energy_of(target)` | 目标的**当前能量** / **能量上限**（分别直读 `ActorState.current_energy` 与 `Actor.stats.max_energy`；目标解析与 `hp_of` 同通道，查无返回 `0.0`。敌方 `CurrentSP`/`MaxSP` 的直译通道） | **已实现**（2026-11-17，hook 表达式函数白名单） |
| `special_sp_of(target)` / `max_special_sp_of(target)` | 目标的当前特殊充能 / 上限（分别直读 `ActorState.special_sp` 与 `Actor.stats.max_special_sp`；源为 CharacterConfig.CurrentSpecialSP/MaxSpecialSP） | **已实现**（hook 表达式函数白名单） |
| `toughness_of(target)` | 目标的**当前韧性**（`ActorState.toughness` 直读——敌方 Ability `CurrentStance` 直译通道；目标解析与 `hp_of` 同通道，查无返回 `0.0`） | **已实现**（hook 表达式函数白名单） |
| `action_delay_of(target)` | 目标剩余行动条占一整条的比例（调度器 `remaining / 10000`，与 `SetActionDelay.NormalizedValue` 同口径；查无目标或调度器返回 `0.0`） | **已实现**（hook 表达式函数白名单） |
| `$level`（命名空间） | **关卡级共享黑板**（决策卡 #31——伪 ActorState，不占站位/目标池；`dynamic_of($level, key)` 读写关卡动态值、`has_modifier($level, ...)` 关卡级 modifier） | **已实现**（2026-11-14） |
| `$light_team` / `$dark_team`（命名空间） | **两阵营共享载体**（TargetFetchTeamEntity——独立伪 ActorState，不占站位/普通目标池；modifier、动态值与队伍盾分别保存，不混用 `$level`） | **已实现**（2026-11-17） |
| `monster_unique_id(target)` | 怪物 **UniqueID**（= 模板 ID // 10，决策卡 #30 词表实证；实例 __ 后缀归一化与 `monster_id` 同通道，非数值 id 返回 `0.0`）——敌方 `ByCompareMonsterUniqueID` 谓词直译通道 | **已实现**（2026-11-14，hook 表达式函数白名单） |
| `battle_event_exists(event_id)` | EventID 是否已注册（`ByCompareBattleEventID` 直译通道——战斗事件注册表查询，决策卡 #44） | **已实现**（2026-11-16，hook 表达式函数白名单） |
| `in_elation_time()` | 当前是否正在阿哈时刻主体执行中（`ByIsInElationTime` 直译通道；正常结束与异常退出均复位） | **已实现**（2026-11-17，hook 表达式函数白名单） |
| `turn_owner_action_phase_end()` | 当前回合是否已过行动阶段、进入回合末结算区间（`ByTurnOwnerActionPhaseEnd` 直译通道；下一回合开始复位，不等于 on_action_end） | **已实现**（2026-11-17，hook 表达式函数白名单） |
| `stage_id()` | 当前 `Encounter.encounter_id`（数字字符串转数值，供 `ByCompareStageID` 相等/区间比较） | **已实现**（hook 表达式函数白名单） |
| `max_skill_points()` | 当前队伍战技点上限，复用引擎统一上限读取通道（含上限覆写），供 SetDynamicValueByMaxBP 使用 | **已实现**（hook 表达式函数白名单） |
| `current_turn_state(state)` | InsertAbilityActionPhase/InsertUltraSkillExecuting 读取当前执行帧，无执行帧为假。两态口径不同：前者按 `insert` 旗标 + `action_type != ultimate`；后者**只按 `action_type == ultimate`**（不要求 insert 旗标——`frame.insert` 语义是「机制代放行动」，终结技不走该通道，旧额外要求致恒假）。故敌方自己回合内的终结技也为真，该分支无游戏内锚**待实测**；上游唯一用法（狸猫记者丑照特写特殊照片）AND 了角色 ID 条件，该分支不可达。ModifierPhase1Begin 读取非倒计时回合的开始结算窗口，进入行动阶段前复位，供 ByCurrentTurnState 使用 | **已实现**（hook 表达式函数白名单） |
| `turn_owner_has_action_in_turn()` | 当前回合归属者正在行动，或已完成本回合行动阶段；供 ByTurnOwnerHasActionInTurn 使用 | **已实现**（hook 表达式函数白名单） |
| `is_top_action_delay_target(target, team="", avatar_only=False)` | 目标是否为指定阵营行动条预览的首位；team=dark/light，缺省不限阵营；avatar_only=true 时跳过非 character（召唤物/忆灵），供 AvatarNextTurnOwnerEntity；只读 scheduler.preview，不推进状态 | **已实现**（hook 表达式函数白名单） |
| `target_unselectable(target, side="")` | 目标是否不可选：**battle_event 实体天然不可选**（直接真，与 `pool: "unselectable"` 按 actor_type 含它同口径）；否则读 summon_flags——side=dark/light 分别检查 enemy_targetable/ally_targetable，缺省任一侧禁用即真；供 ByIsTargetUnselectable 与 SourceEntity 使用 | **已实现**（hook 表达式函数白名单；2026-11-28 补 battle_event 口径与池一致） |
| `monster_id_equals(target, raw_id)` | 目标的怪物模板段 ID 是否等于数值 raw_id；raw_id 取整后转字符串，与 monster_id 同归一化，供动态 TargetMonsterID 比较 | **已实现**（hook 表达式函数白名单） |
| `stance_count_of(target)` | 目标韧性条总数：主条 + 全部声明/机制追加条；供 ByCompareStanceCount 读取 | **已实现**（hook 表达式函数白名单） |
| `modifier_max_stacks(target, modifier_id)` | 目标持有的 modifier 的 `max_stack`（MaxLayer 读取；查无目标或 modifier 返回 `0.0`） | **已实现**（hook 表达式函数白名单） |
| `modifier_dynamic_of(target, modifier_id, dynamic_key)` | 目标持有的指定 modifier **实例**的 DynamicValues；表达式以来源持有者与来源实例（含 `$modifier.stacks`）为语境求值。与 ConfigAI 角色级动态值隔离，查无目标、modifier 或键返回 `0.0` | **已实现**（2026-11-17，敌方 SetDynamicValueByCopying.FromModifierName 首实例） |
| `has_pending_one_more(target)` | 目标是否有**挂起的额外回合**（`ByTurnOwnerHasPendingOneMore` 直译通道——scheduler 额外回合队列查询） | **已实现**（2026-11-15，hook 表达式函数白名单） |
| `turn_owner_of()` | **当前回合归属者** actor_id（`ByIsTurnOwnerEntity` 的全语境直译通道——不再限回合/行动事件，引擎逐回合跟踪） | **已实现**（2026-11-15，hook 表达式函数白名单） |
| `wave_index()` | **当前波次索引**（`CurWaveIndex` 直译通道，与引擎 `current_wave` 同值；用于比较前后波次是否变化） | **已实现**（2026-11-16，hook 表达式函数白名单） |
| `position_delta(target, reference)` / `neighbor_of(reference, offset)` | 目标与参照的**同侧站位差** / 参照的**邻居 actor_id**（offset=-1 左邻/+1 右邻）——CasterLeft/RightEntity 等左右邻目标别名的直译通道；不同侧/查无/无邻返回 0/""（决策卡 #35） | **已实现**（2026-11-15，hook 表达式函数白名单） |
| `position_of(target, team)` / `side_size(target, team)` | 目标的**站位索引**（同侧存活列表序，1 起——与 blast 相邻判定同口径）/ 该侧存活单位数；`team` = `'dark'`（敌方）/ `'light'`（我方）；目标不在该侧/查无返回 `0.0`（false-y 安全缺省）。敌方 `ByIsTeamLocationIndexType` 谓词的直译通道（决策卡 #28） | **已实现**（2026-11-02，hook 表达式函数白名单） |
| `count_team(path=..., group=...)` | 队伍编成计数：我方**角色**（`actor_type == 'character'`，忆灵/召唤物不计）中命途为 `path` 的人数（**含阵亡**——"队伍中"是编成口径与存活无关；关键字参数 `path` 必填，英文 canonical key 如 `'remembrance'`。长夜月 1413103「天亮了，雨落了」按「记忆」命途人数变档、昔涟 1415102「岁月的旅人」进战产追忆族）。`group` 参（2026-09-10）：分组计数（`in_group` 同口径——`faction:xxx` 查 `groups` 声明 / `path:<name>` 自动映射）；与 `path` 同给 = **析取**（命途匹配**或**分组命中——1415102「黄金裔或记忆命途」析取支首实例） | **已实现**（2026-09-07，hook 与条件光环（`enable_if`/`stat_exprs`）双宿主——`04_modifier.md` §4.16） |
| `stat_of(target, stat)` | 目标面板单键读取（跨 actor 任意 stat——`hp_of`/`max_hp_of` 的泛化；目标解析与 `hp_of` 同通道，查无 actor/无该键返回 `0.0`）。**口径钉**：hook 语境读**全量面板**（与 `max_hp_of` 同通道）；条件光环域（`enable_if`/`stat_exprs`）读**无条件件面板**（不含任何条件件贡献——构造防环，见 `04_modifier.md` §4.16）。忆灵读忆师面板写 `stat_of($self.summoner_id, 'spd')`（风堇「暴风停歇」小伊卡件、昔涟 1415103 德谬歌件族） | **已实现**（2026-09-07，条件光环宿主 + hook 宿主） |
| `base_stat_of(target, stat)` | 目标 `StatBlock` **基础面板**单键读取（不含 modifier/光环；`def` 映射到底层 `def_` 字段，其他数值字段同名直读；目标解析与 `stat_of` 同通道，查无 actor/非数值字段返回 `0.0`）。用于 Ability `BaseAttack` 等明确基础值语义，不得以 `stat_of` 的有效面板近似；吞神子嗣 Devour 按 BaseAttack 窃取首实例 | **已实现**（2026-10-20，hook 表达式函数白名单） |
| `in_group(actor, group)` | actor 是否属于指定分组（`groups` 字段，见 `03_actor.md` §3.1——`faction:xxx` 查声明表；`path:<name>` 按 `path` 字段自动映射无需声明；如 `in_group($it, 'faction:chrysos_heir')`；目标不在场返回 `0.0`，与 `actor_type_of` 缺省同口径） | **已实现**（2026-09-10，hook 表达式函数白名单——昔涟 1415102 析取支首实例） |
| `who_has(modifier_id, side="ally")` | 持有指定 modifier 的单位 actor_id（反查寻址——"X 的持有者"动态引用族，与 `has_modifier` 对偶；编成序首命中，无持有者返回 `""`——下游 `stat_of`/`element_of` 查无按各自缺省口径）。`side` 只取 `"ally"`（我方，默认）/ `"enemy"`（敌方）/ `"all"`（双阵营），其他值运行期报错；丹恒•腾荒 1414 同袍 `stat_of(who_has('TONGPAO'), 'atk')` / `element_of(who_has('TONGPAO'))` 是我方首实例，炼形者「采气」以 `who_has('ENEMY_REBIRTH', 'enemy')` 查询持有【重生】的敌方单位 | **已实现**（2026-09-10，hook 表达式函数白名单；2026-10-20 增加 `side` 参） |
| `element_of(target)` | 目标元素（伤害属性小写 canonical key——`Actor.element` 字段（`03_actor.md` §3.1，模板/inline member `element` 键声明）；动态元素族 `damage_type` 表达式的取数源；目标不在场/未声明返回 `""`，求值结果由 `deal_damage` 元素词表闸拦报错） | **已实现**（2026-09-10，hook 表达式函数白名单） |
| `elation_of(target)` | 目标**有效面板欢愉度**（跨 actor 单键读取——爻光 150204 大吉大利「攻击者欢愉度低于爻光时用爻光的算」择优族首实例：hook 欢愉伤害源恒持有者，攻击者更高时的择优读取通道，配合 `deal_damage` `elation` 覆写槽（05_effects §造成伤害）写 `max(elation_of($event.actor), $self.elation)`。与 `hp_of`/`max_hp_of`/`stat_of` 同族单键读——hook 语境读**全量面板**（含条件件贡献）；目标解析与 `element_of` 同通道，查无返回 `0.0`） | **已实现**（2026-10-11，hook 表达式函数白名单——hit_condition 命中域同槽） |
| `has_weakness(target, element)` | 目标当前弱点列表是否含指定属性（含植入——`pipeline.effective_weakness` 同口径，`weakness_count` 的单属性谓词形，见 04_modifier.md §4.11；316 劫火宫「击中火弱点目标击破特攻」/108 天才 4pc「量子弱点额外无视防御」族首实例）。element 小写归一；**字面量参词表外编译期炸**（`expression._FUNC_LITERAL_ARG_VOCAB`，元素词表 `sim_schema/action.py` `ELEMENTS`），动态参（`element_of` 族）运行期非词表值返回 `0.0`（false-y 安全缺省——`element_of` 查无得 `""` 落此）。目标解析与 `broken_of` 同通道，查无返回 `0.0` | **已实现**（2026-10-12，hook 表达式函数白名单——hit_condition/hit_stat_exprs 命中域同槽） |
| `weakness_count(target)` | 目标**当前**弱点列表的属性种类数（面板弱点 ∪ modifier `weakness_add` 植入——`pipeline.effective_weakness` 同口径；目标解析与 `has_modifier` 同通道，查无返回 `0.0`。22004 宇宙大生意「每有 1 个不同属性弱点增伤」族首实例） | **已实现**（2026-09-23，hook 表达式函数白名单——hit_condition/hit_stat_exprs 命中域同槽） |
| `has_stat_penalty(target, stat)` | 目标是否持有指定 stat 的负面修饰（泛化「防御降低/减速」检索原语——按 `stat_effects` 负值扫描非 buff 件（debuff/dot/control 全计，与 `has_debuff` 同 new_kind 漏斗）；边界：stat_exprs 条件件运行期求值不静态判号、override_effects 覆写族不判。21044 无边曼舞「对防御降低或减速敌暴伤」族首实例；目标解析与 `has_modifier` 同通道，查无返回 `0.0`） | **已实现**（2026-09-23，hook 表达式函数白名单——hit_condition 命中域宿主） |
| `has_shield(target)` | 目标是否持有护盾实例（`ActorState.shields` 非空直读——逐目标持盾判定通道；128 隐士 4pc「持盾友方暴伤」/21053 持盾增伤族。目标解析与 `has_modifier` 同通道，查无返回 `0.0`） | **已实现**（2026-09-23，hook 表达式函数白名单） |
| `has_shield(target, source)` | 上式的 source 窄化形：持有**指定施加者**提供的护盾才计（隐士 4pc「装备者提供的护盾」字面口径） | **已实现**（2026-09-23，同上） |
| `shielded_count()` | 场上持有护盾的**角色**数（非怪 actor，`ActorState.shields` 非空计数——has_shield 的计数聚合形；21043 两个人的演唱会「每有一名持有护盾的角色增伤」族首实例） | **已实现**（2026-09-23，hook 表达式函数白名单——hit_stat_exprs 命中域同槽） |
| `shield_of(target, modifier_id="")` | 目标当前护盾剩余值合计；第二参非空时只计关联该 modifier 的实例，查无目标或实例返回 `0.0`。敌方 `SetDynamicValueByModifierValue.CurrentShield` 与 `SetDynamicValueByProperty.Value=Shield` 的直译通道，支持 `$light_team`/`$dark_team` 队伍共享盾 | **已实现**（2026-11-17，hook 表达式函数白名单） |
| `target_lists_intersect(first_json, second_json)` | 对两个 JSON 目标代数分别求值，按 `actor_id` 判定是否存在共同实体；`FirstTargetAliveOnly=false` / `SecondTargetAliveOnly=false` 在编译期转为 `include_dead`，不使用名称或人数近似 | **已实现**（2026-11-17，`ByTargetListIntersects` 直译通道） |
| `target_in_selected(spec_json, target)` | 先对 JSON 目标代数完整求值，再按实体 ID 判断 target 是否属于结果；目标表达式在调用方语境解析，可安全用于逐候选谓词，不将成员过滤提前施加到 `index/take` 之前 | **已实现**（2026-11-17，`ByCompareTarget` 集合比较通道） |
| `is_adjacent(target, ref)` | 目标是否与参照目标**相邻**（blast 扩散相邻判定正式通道——与引擎 blast 目标解析同口径：站位=编队序、相邻=同侧**存活**列表索引 ±1；敌方池=存活敌人，我方池=存活且 `enemy_targetable` 的我方单位）。两参各自按 `has_modifier` 同通道解析（actor_id / ActorState / `$self` / 目标代数 `$it` 反查）；查无 actor / 不同侧 / 同一体 / 任一不在存活池返回 `0.0`。blade 主/邻双系数段（官方「主目标 X×tally、相邻 Y×tally」族——1205 刃终结技 tally 相邻段首实例，1205 E1/1212 E1 主/邻区分挡因同族收编）的目标代数 `where` 落点：`{pool: "enemies", where: "is_adjacent($it, $event.target)"}` | **已实现**（2026-09-24，hook 表达式函数白名单） |

> 2026-08-14 / 2026-08-15 / 2026-08-18 落地

#### 运算符

支持标准算术、比较、逻辑运算符（比较含 `in` / `not in` 成员判定——2026-09-23 起，右操作数为 list/tuple，如 `'freeze' in $event.target_control_kinds`）。放行集 = 实现集（`expression.py` `_BIN_OPS`/`_CMP_OPS` 实现表键 + `_UNARY_OPS`/`_BOOL_OPS` 点名集）：`& | ^ << >> @`、`~`、`is/is not` 等无实现运算符 parse 期即炸（2026-10-12 收紧——曾按 `ast.operator`/`ast.cmpop` 基类放行进求值期才炸）：

```yaml
amount: "$self.max_hp * 0.3 + 200"
```

```yaml
condition: "$resource.punchline > 100 && !$target.broken"
```

```yaml
condition: "$self.hp / $self.max_hp < 0.5"
```

#### 禁止项

表达式 DSL 禁止以下行为（安全红线）：

- `import` / `exec` / `eval`
- 循环语句
- 文件 I/O
- 网络访问
- 反射 / 任意 Python 语法

### 22.5 `amount` 字段写法

`amount` / `pct` 等数值字段支持多种形式：

| 形式 | 示例 | 说明 | 状态 |
|------|------|------|------|
| 常量 | `amount: 5` | 固定数值 | 已接线 |
| 关键字 | `amount: "all"` | 全部当前值 | **未接线**（编译期放行——合法裸 Name；运行期"未定义变量"炸） |
| 比例 | `amount: "ratio:0.5"` | 当前值的 50% | **未接线**（编译期炸——表达式预编译闸按表达式处理，非法语法） |
| 表达式 | `amount: "$self.max_hp * 0.3"` | 运行时求值 | 已接线（hook 数值槽，见 `sim/hooks.py` `_hook_amount`） |
| params 引用 | `amount: "param(140903, 1)"` | 编译期按有效等级取模板 `skill_params` 表替换（hook/modifier 系数等级通道——**编译期宏，不是表达式函数**，不进 §22.4 白名单；语法/取档/钳位语义见 `05_effects.md` §5.1） | 已接线（2026-09-08） |
| 体系常量引用 | `amount: "const(aha_start_punchline)"` | 编译期取 `rulebook.yaml` `constants` 数值键替换为字面量（体系常量单源——模板**引用**而非镜像；与 `param()` 同编译期宏通道，不进 §22.4 白名单；语义见 `05_effects.md` §5.1） | 已接线（2026-10-12） |
| 资源引用 | `amount: "$resource.punchline * 0.1"` | 读资源当前值 | **无注入点**（hook ctx 平铺 `res_<id>`——写 `res_punchline * 0.1`，见 §22.4 变量表状态列） |
| 前序结果 | `amount: "$prev.amount * 0.8"` | 同一 action 前一个 effect 结果 | **无注入点**（见 §22.4 变量表状态列） |

### 22.6 `condition` 表达式

`condition` 是返回布尔值的字符串表达式：

```yaml
condition: "$self.hp / $self.max_hp < 0.5"
```

```yaml
condition: "$build.eidolon >= 6"
```

```yaml
condition: "$resource.punchline > 100 && !$target.broken"
```

```yaml
condition: "in_zone('yao_zone')"
```

### 22.7 `target` 选择器

target 字段支持字符串预注册选择器或参数字典。

#### 字符串预注册选择器

> 词表单一事实源：`sim_schema/effect_types.py`（hook 通道 `HOOK_TARGET_SELECTORS` + `$event.<字段>` 动态前缀；policy 通道 `POLICY_TARGET_SELECTORS` / `POLICY_SELECTOR_DICT_TYPES`）——两通道词表**不同**，"状态"列逐行标注；写了越界通道/未登记选择器编译期炸（与引擎同口径）。

| 选择器 | 说明 | 状态 |
|--------|------|------|
| `self` | 自身 | hook + policy 现役 |
| `primary_target` | action 的主目标（由 `target_type` 决定） | policy 现役（hook 写了编译期炸） |
| `random_enemy` | 随机敌人 | 未接线（policy 近似：`"random"`） |
| `random_ally` | 随机友方 | 未接线 |
| `lowest_hp_enemy` | 当前 HP 最低的敌人 | 未接线（policy 近似：`"lowest_hp"`） |
| `lowest_hp_ally` | 当前 HP 最低的友方（含自身） | policy 现役 |
| `highest_hp_enemy` | 当前 HP 最高的敌人 | 未接线（policy 近似：`"highest_hp"`） |
| `highest_hp_ally` | 当前 HP 最高的友方 | 未接线 |
| `all_enemies` | 全体敌人 | hook + policy 现役 |
| `all_allies` | 全体友方（含自身） | hook + policy 现役 |
| `ally_single` | 单个友方（通常配合 `target_type` 或默认主目标） | 未接线 |
| `enemy_single` | 单个敌人（通常配合 `target_type` 或默认主目标） | policy 现役 |
| `ally_aoe` | 友方群体 | 未接线（范围语义由 `target_type` 表达） |
| `enemy_aoe` | 敌方群体 | 未接线（同上） |
| `team_allies` | 队伍内所有友方（不含召唤物/忆灵等独立行动单位） | 未接线 |
| `owner` | 召唤物/忆灵的召唤者 | 未接线（目标态见 `12_summon.md`——代码真身字段 `summoner_id`；"召唤物 of X" 寻址已由代数 `where: "$it.summoner_id == …"` 收编，见下节目标选择代数） |
| `$self.memosprite` | 自身的忆灵（表达式形式，用于 hook/effect 中动态取值） | 未接线 |
| `$event.target` | 事件触发目标（事件响应全域：hook / modifier trigger / summon trigger / hit_condition） | hook 现役（`$event.<字段>` 寻址通道） |
| `$event.targets` | 累积模式下的事件目标列表（hook 累积模式） | **已接线**（2026-09-06 累积模式落地：首现序去重 + `target_filter` 过滤后的 target id 清单；effect target 选择器同值，见 `23_event_hook_system.md` §23.9） |
| `enemy_first` | 敌方列表首个（hook 缺省目标） | hook 现役 |
| `highest_hp` | 当前 HP 最高的敌人 | hook 现役 |
| `highest_hp_hit` | 本次攻击命中目标集中 HP 最高者（payload `hit_targets`，缇宝境界族） | hook 现役 |
| `other_allies` | 除自身外的全体友方 | hook 现役 |
| `character_ref(id)` | 具名角色绑定——官方锁死组合的定点引用（参数为 actor_id）：joint_attack 的 caster、定点回能等 | 未接线（写了编译期炸） |
| `formation_position(n)` | 编队第 n 位的我方角色（1-4，首位为 1；露莎卡族） | 未接线（写了编译期炸） |
| `adjacent_to(ref)` | 某目标的相邻目标集合（相邻 = 位置差 ≤1 的糖化；`include_center: true` 时含目标自身） | 未接线（写了编译期炸） |
| `primary_or(sel)` | 目标回退链：主目标缺失/不可用时回退到备选选择器（如 `primary_or("random_enemy")`） | 未接线（写了编译期炸） |
| `all_memosprites` | 全体忆灵（类别选择器；与 `all_allies` 正交组合） | 未接线（写了编译期炸） |

> 2026-08-14 落地

#### 目标选择代数（已落地 2026-09-07）

上表字符串选择器与下节参数化选择器全部**脱糖为代数**——两通道（hook effect `target` /
policy `target_rules.selector`）共用一台求值器（`sim/target_algebra.py`）：`pool → where →
order_by → index → take → mode`。存量模板零改动；新逻辑直接写代数 dict：

```yaml
# hook 通道（pool 显式）
target: {pool: "enemies", where: "$it.broken", order_by: "-$it.hp", take: 2, mode: "random"}
```

- `concat`：仅 hook 通道的拼接节点，按子目标原顺序展开并保留重复项；外层可再以
  `where` / `order_by` / `index` / `take` / `mode` 过滤、排序或截取完整拼接结果，`pool` 与
  `include_*` 仍只能放在各子目标。TargetSequence 可把它作为基座再接 TargetFilter 等操作；
  `count_selected` 的目标规格形态可计数，缺事件字段的子项按 0 候选。
  已解析别名之间的 `+` 也脱糖为该节点；子目标无法完整解析时保留拒因，不把 `-` 当作拼接。
  别名中的 `" - "` 与 `TargetCompute(Minus)` 同义：在左目标完整结果上追加
  `not target_in_selected(右目标, $it)`，先排除右集合再执行后续操作；既有具名排除规则优先。
  `Remodifier.CasterFilter(Caster)` 复用 `has_modifier($it, id, $self.actor_id)` 过滤施加者，不按目标自身所属阵营近似。
- `pool`（仅 hook 通道；policy 池 = 调用方候选集，写 `pool` 键编译期炸）：`self` / `allies` /
  `enemies` / `enemy_targets`（敌方攻击的我方候选，按 `enemy_targetable` 与来源配对限制 `custom_unselectable` 过滤，与 `allies` 同口径）/ `all` / `all_with_battle_events` / `battle_events` / `last_summons`（最近一次 SummonMonster 任务实际入场的实体组）/ `unselectable`（仅不可选单位与战斗事件）/ `$event.<字段>`（含 `$event.targets` / `$event.hit_targets` 列表通道；单实体字段接受 actor_id 或命中域 ActorState，统一解析为状态对象）/
  `$level` / `$light_team` / `$dark_team`（关卡/队伍伪实体）/
  `unique:<名称>`（读取 `SetTargetUniqueName` 写入的全局唯一目标；未绑定返回空池）
- `include_dead`：可选布尔，缺省 `false`。为 `true` 时 allies/enemies/all 池保留死亡实体，
  供 `DispelStatus(OnlyAlive=false)` 等清除类任务使用；普通攻击/增益目标不得借此绕开存活闸。
- `include_unselectable`：可选布尔，缺省 `false`。为 `true` 时保留存活但不可选中的单位，
  供明确声明 `WithAll…Unselectable` 的上游别名使用；默认目标池的可选性过滤不变。
- `include_summons`：可选布尔，缺省 `false`。为 `true` 时在 `where` 之后追加基目标的召唤物，
  已存在于基列表的实体不重复；随后再执行 `order_by` / `index` / `take` / `mode`，对应 `.WithServant` 后缀。
  外层 `.RemoveServant` 按 `not $it.summoner_id` 过滤；若基目标带 include_summons，则用单子项 concat 保证过滤发生在召唤展开之后。
  `AllTeammate - MMonster_*` 则编译为排除持有对应 modifier 的敌方队友。
- `where`：白名单表达式（`$it` 绑定候选——面板/`actor_id`/`name`（官方实体名，Left/Right Hand 等具名目标族）/`broken`/`hp`/`shield`（当前护盾
  值 = 护盾栈剩余合计，2026-09-08 补——丹恒•腾荒 1414103 峥嵘"当前护盾值最低的我方目标"族
  首实例，配 `order_by: "$it.shield"` + `take: 1`）/`summoner_id`（召唤物反指召唤者，
  2026-09-09 补——"召唤物 of X"寻址写 `$it.summoner_id == $event.target`，星期日 131302
  召唤物同行立即行动首实例；非召唤物为空串）/`enemy_targetable`/`ally_targetable`
  （目标可选标记，缺省均为真；`RemoveUnselectable` 显式过滤）直读 + `has_modifier($it, …)` 反查；
  **hook 通道 `where`/`order_by` 注入 `$event`**（与 hook condition 同 payload 命名空间，
  2026-09-09 接线——policy 通道无事件语境不注入）；legacy 平铺键
  `target_hp` / `target_hp_pct` / `target_broken` 兼容）
- `order_by`：白名单表达式，`-` 前缀降序；**全序纪律**：同值按池序（站位序）决胜；
  `TargetSortByModifierValue(Layer)` 编译为 `stacks($it.actor_id, …)`；
  `TargetShuffle` 在排序前预洗牌（`pre_shuffle`），只影响同值顺序，不破坏极值选择；
  特殊键 `formation` / `-formation` = 池序原样 / 反转编队序（左右横扫族，不参与表达式编译）
- `index`：非负整数，在过滤、排序后精确选择一个零基位置，越界返回空列表；`.SelectN` 是
  一基编队位置语法，编译为 `index=N-1`，`TargetIndex(IndexStrict)` 则直接使用其零基 `IndexValue`。
- `take`：`"all"` | ≥1 整数 | 返回非负整数的 effect 表达式（取前 N；`"first"` = `take: 1` 降糖；
  表达式在每次效果执行时只求值一次，允许返回 0，Unicorn 按已标记人数动态补标是首个实例）
- `mode`：`deterministic`（按序取）/ `random`（roll 由 zagreus 抽 N，同 seed 复现；
  expected 确定化口径 = 按序取前 N 不掷骰）/ `shuffle`（roll 即使全取也做全排列，
  expected 保持原序）/ `taunt_or_random`（仅 hook、仅 `take: 1`：
  强制嘲讽/锁定优先，否则 roll 均匀抽取、expected 取首个候选；保留 `where` 过滤，不读嘲讽值权重。
  敌方 `TauntOrRandomEnemy` 及其 RemoveServant 变体走此通道）/ `taunt_or_aggro`
  （同样仅 hook、仅 `take: 1`，但回退按有效嘲讽值加权；expected 取权重最高者。
  `TauntOrAggroEnemy` 走此通道，对应上游 `RandomByAggroWhenFail` 缺省形态）
- **语义边界**：bounce / repeat（弹射、随机 N 次治疗）归结算层多段实例，**不进**本代数
  （"选谁"与"选几次"分家）
- 实例：敌方 "Deals … to 3 random targets"（`take: 3, mode: "random"`）；按修饰符点名
  （`where: "has_modifier($it, 'CYD_MERIT')"`——1224 师父族正解）

#### 参数化选择器

```yaml
target:
  type: "min"
  key: "stats.hp"
```

```yaml
target:
  type: "filter"
  condition: "in_zone('yao_zone')"
```

```yaml
# priority：优先级函数选择器——key 为逐候选求值的**优先级函数**（白名单表达式，函数体自定义计算方式），
# 返回可比较值（数或元组，元组按字典序比大小）；order 定取最大（desc，默认）/最小（asc）
target:
  type: "priority"
  key: "(is_elite, stacks('MOD_THERTA_INTERPRETATION'))"   # 大黑塔解读重排：先精英、再层数
  order: "desc"
```

`priority` 的 `keys: [a, b, ...]` 写法是 `key: "(a, b, ...)"` 的语法糖（纯属性元组简写，逐键降序比较取首个）。

参数化选择器用于预注册选择器无法表达的复杂目标逻辑。

> **扩散（Blast）攻击的目标声明**（字段形状 2026-08-21 定调）：扩散攻击用 `target_type: "blast"` 声明（与 `single`/`aoe` 同层一枚举，零新概念）+ **副目标倍率表 `scaling_blast`**（按等级数组，与 `scaling` 同构，照抄原始数据——主副倍率各自成长，拒绝 `blast_ratio` 固定比例；`None`=与主目标同倍率）+ 副目标削韧 `toughness_dmg_blast`（`None`=主目标一半，即基线 主20/副10，`01_formula.md` §1.5 / §1.11）。**不再虚构** `enemy_blast` / `adjacent` 选择器——副目标集合由 blast 形态隐式确定（站位=编队序，主目标索引 ±1）。

> **选择器不命中离场者**：所有 `target` 选择器（预注册与参数化）统一**不命中离场者**（放逐状态，见 `05_effects.md` banish_actor）——`all_enemies` / `all_allies` / `team_allies` / `lowest_hp_enemy` 等均自动排除；指向离场者本身的操作（`banish_actor` 的回场恢复）由引擎内部处理，不经选择器。
>
> **分配轴注**：`split: even`（`deal_damage` 可选字段）与选择器**正交**——选择器定"打谁"（范围轴），`split` 定"总量均分还是每目标全额"（分配轴）；均分按结算时存活目标数计（见 `05_effects.md` deal_damage）。
>
> 2026-08-15 落地

### 22.8 命名空间约定

| 上下文 | 前缀 | 例子 |
|--------|------|------|
| variable_bindings 赋值 | `self.xxx` | `self.base_hp = ...` |
| effect 表达式取值 | `$self.xxx` | `amount: "$self.max_hp * 0.3"` |
| 资源取值 | `$resource.xxx` | `amount: "$resource.punchline"` |
| 事件上下文 | `$event.xxx` | `condition: "$event.target != $self.memosprite"` |
| 目标取值 | `$target.xxx` | `condition: "$target.hp < $target.max_hp * 0.5"` |
| build 配置 | `$build.xxx` | `if $build.eidolon >= 6:` / `condition: "$build.eidolon >= 1"` |

### 22.9 条件表达式

DSL 支持类 C 三元运算符：

```yaml
condition: "$target.hp / $target.max_hp < 0.5"
base_universal_multi: "target_toughness > 0 ? 0.9 : 1.0"
```

- 只支持 `condition ? true_value : false_value` 形式
- 不支持 Python 风格 `true_value if condition else false_value`
- `?` 和 `:` 两侧建议加空格，提高可读性

涉及 `random()` 的三元表达式只能在**全局公式层**使用（如 `crit_multi`），effect 表达式层禁止 `random()`。详见 §22.10。

### 22.10 函数白名单

> **唯一事实来源**：`sim_schema/expression.py` 的 `EFFECT_FUNCTIONS` / `FORMULA_FUNCTIONS`
> （`parse()` 按 layer 校验，非白名单函数编译期炸）。本节与 `13_validator.md` §13.5 为镜像复述——
> 改白名单只改 expression.py，两文档同步；§22.4 函数表"状态"列与白名单的一致由 lint 词表闸保证。

DSL 表达式按使用位置分为两层白名单：

| 位置 | 允许函数 | 说明 |
|------|---------|------|
| **全局公式** (`sim_schema/rulebook.yaml`) | effect 层全部 + `random()` + `lookup_table()` | `random()` 均匀随机数 `[0,1)`，仅公式层可用，避免单个 effect 内引入不可控随机性；`lookup_table()` 查模板内嵌表（`variable_bindings` 主通道） |
| **effect 表达式** (`amount` / `condition` / `target_filter` / `enable_if` / `stat_exprs` / `hit_stat_exprs` 等) | `min()`, `max()`, `abs()`, `round()`, `clamp()`, `sum()`, `chance()`, `in_zone()`, `stacks()`, `sum_stacks()`, `modifier_duration()`, `modifier_max_stacks()`, `modifier_dynamic_of()`, `enemies_alive()`, `damageable_enemies()`, `hp_locked()`, `has_modifier()`, `modifier_source()`, `modifier_kind()`, `count()`, `count_selected()`, `count_modifier()`, `unique_sources()`, `mechanic_chance()`, `stage_id()`, `actor_type_of()`, `hp_of()`, `max_hp_of()`, `energy_of()`, `max_energy_of()`, `toughness_of()`, `action_delay_of()`, `resource_of()`, `dynamic_of()`, `count_team()`, `stat_of()`, `base_stat_of()`, `controlled()`, `action_disabled()`, `immune_debuff()`, `unique_target()`, `path_of()`, `has_summon()`, `in_group()`, `who_has()`, `character_id()`, `monster_id()`, `monster_rank()`, `element_of()`, `elation_of()`, `broken_of()`, `has_debuff()`, `debuff_count()`, `dot_count()`, `actor_alive()`, `weakness_count()`, `has_stat_penalty()`, `has_shield()`, `shielded_count()`, `dot_value()`, `is_adjacent()`, `target_lists_intersect()`, `target_in_selected()`, `has_weakness()`, `dot_kind()`, `summoner_of()`, `roll()` | 宿主实现：内建数学函数（expression.py `_builtins`）+ 引擎注入（`sim/hooks.py`：stacks/enemies_alive/has_modifier/count 等；条件光环域宿主见 `04_modifier.md` §4.16）；`sum()` 用于聚合（如 `sum($team.taunt)`）；随机判定通过 `chance()` 显式表达，禁 `random()`；`roll()` 为执行帧级随机绑定（一次行动执行内首采后续零消耗，hook 级 condition 只读已绑定——语义分域见 `23_event_hook_system.md` §23.15）；§22.4 函数表中已登记但本层未列出的函数**未实现**（写了编译期炸），语义见 §22.4 函数表 |

所有位置都禁止：文件 I/O、网络、反射、任意 Python 内置函数。

### 22.11 完整示例

> 以下示例展示语法形态；`hooks` 的完整语义（事件类型、累积模式、`$event` 可变性等）见 `23_event_hook_system.md`。

```yaml
# 示例（语法形态示意——对应真实文件 data/sim_templates/characters/1409_风堇.yaml（生成器骨架，无下列块）；
#  不可编译：lookup_tables/variable_bindings 未接线（§22.3 注）、hooks 块 accumulated/flush_triggers 键未落地（§23.5 字段表））
actor_id: "1409"
name: "hyacine"

lookup_tables:
  base_hp_by_level:        [1200, 1300, 1400]
  skill_1140901_clear_ratio:  [0.50, 0.50, 0.50, 0.50, 0.50]
  skill_1140901_damage_ratio: [0.50, 0.55, 0.60, 0.65, 0.70]
  memps_drain_pct:         [0.05, 0.05, 0.05, 0.05, 0.05]

variable_bindings:
  - self.base_hp          = lookup_table("base_hp_by_level",      index=$build.level - 1)
  - self.clear_ratio      = lookup_table("skill_1140901_clear_ratio", index=$build.skill_levels.skill - 1)
  - self.damage_ratio     = lookup_table("skill_1140901_damage_ratio", index=$build.skill_levels.skill - 1)
  - self.memps_drain_pct  = lookup_table("memps_drain_pct", index=$build.skill_levels.talent - 1)
  - if $build.eidolon >= 6:
      self.clear_ratio = 0.12

custom_resources:
  hyacine_cumulative_heal:
    max: 999999

actions:
  - action_id: "1140901"
    action_type: "memosprite_skill"
    effects:
      - effect_type: "deal_damage"
        target: "all_enemies"
        amount: "$resource.hyacine_cumulative_heal * $self.damage_ratio"
      - effect_type: "consume_resource"
        resource_id: "hyacine_cumulative_heal"
        amount: "ratio:$self.clear_ratio"

hooks:
  - event: "on_hp_decrease"
    scope: "team"
    condition: "$event.target != $self.memosprite"
    accumulated: true
    flush_triggers: ["on_turn_start", "on_after_action"]
    effects:
      # A 模型（X2 裁决）：小伊卡消耗自身 HP → 治疗掉血目标；drain 自身会再发 on_hp_decrease(reason='drain')，上方 condition 排除 memosprite 防自循环
      - effect_type: "drain_hp"
        target: "$self.memosprite"
        amount: "$self.memosprite.max_hp * $self.memps_drain_pct"
        drain_ratio: 1.0
        heal_target: "$event.targets"
```

### 22.12 常见错误

| 错误 | 原因 | 修正 |
|------|------|------|
| `amount: $self.max_hp` | 表达式缺少引号 | `amount: "$self.max_hp"` |
| `self.base_hp = 100` | variable_bindings 中写常量绕过查表 | 用 `lookup_table` 或显式说明 |
| `if eidolon >= 6:` | condition 缺少 `$build` 前缀 | `if $build.eidolon >= 6:` |
| `in_zone(yao_zone)` | 字符串未加引号 | `in_zone('yao_zone')` |
| 引用未定义变量 | `$self.xxx` 既不是 Actor 字段也未在 variable_bindings 中绑定 | 检查字段名或先在 variable_bindings 中定义 |
| `1 + crit_dmg if random() < crit_rate else 1` | 不支持 Python 风格三元 | `(random() < crit_rate) ? (1 + crit_dmg) : 1.0` |

### 22.13 糖与宏纪律

DSL 允许"糖"（宏）——声明式写法在**绑定/编译期**展开为核心原语。以下原则是语言级纪律，适用于全部内建糖（`trigger_limit` / `one_shot` / `active_when` / `every_n` / `accumulate` / `tally` / `scale_by` / `scale_stat` …）与未来的数据宏：

1. **VM 只见原语**：一切糖在绑定/编译期展开完毕——VM 与 validator 只接触展开产物，**引擎零新概念**。糖不存在于运行时
2. **宏体纯数据变换**：糖的定义只做结构拼装与参数替换，**禁止计算**——计算只能出现在白名单表达式里（§22.10）
3. **展开有界**：展开深度设上限，**禁止循环引用**（A 展开出 A = error，宁严勿宽）
4. **先展开后过闸**：展开产物必须过同一套 validator 与 lint 闸，与手写模板同一标准，不许走后门
5. **闭合与开放**：闭合关键字集（VM 层）+ 开放命名空间（表面层）——新糖须经逐项决策且**实例垫底**（泛化必须有实例）；表面可自由生长，核心永远不动

### 22.14 TBD

- 完整 BNF 语法定义（TBD）
- `variable_bindings` 是否支持 `let` 局部变量
- condition 是否支持引用其他已绑定变量
- 祝福计数（模拟宇宙/差分宇宙的"祝福"是**模式限定概念**——阮梅类"按祝福数增益"）：缓议，**不落地**；待模式系统立项

---
