## 23. 事件 Hook 系统 (Event Hook System)

> **实现说明**：本文档按 Pydantic v2 类型描述目标 schema。当前代码仍使用 `@dataclass`，Pydantic 迁移尚未完成。文档是前瞻性定义，代码会后续对齐。
>
> **地位说明**：本文档是**统一事件总线的正文档**——modifier 的生命周期触发（`04_modifier.md` §4.4/§4.8）与本章的通用 hook 事件已裁决合并为一套总线：事件 = 发射点 + payload；响应（modifier / hook / zone 等）= `condition` 过滤 + effects。新增事件一律先考虑"现有发射点 + 过滤"，不逐机制膨胀枚举。

### 23.1 背景与动机

HSR 大量“事件触发”机制原本散落在各种 `effect_type` 里（如 `consume_resource_substitute`），语义割裂。本系统提出**通用事件 hook**，统一覆盖资源 / 伤害 / HP / 状态等事件。

| 原 effect | 问题 | 真实用例 |
|----------|------|---------|
| `convert_resource` | “消耗 A 产出 B” | 无真实用例（已删除） |
| `consume_resource_substitute` | 只能表达“消耗 A 时优先扣 B” | 火花 climax 抵扣 sp |

但 HSR 还有大量“非资源消耗”的事件触发：

| 角色 | 触发事件 | hook 行为 |
|------|---------|----------|
| 火花 (1501) | `before_consume(sp)` | 优先扣 climax |
| 银狼 LV.999 (1506) | `after_consume(sp, scope=team)` | 概率触发盲盒三选一 |
| 绯英 (1505) | `after_gain(energy)` / `after_gain(certified_banger)` | 双向同步 |
| 符玄 (1208) | `before_take_damage(team)` | 分摊伤害（修改 `$event.amount`） |
| 符玄星魂 4 | `after_being_hit(team)` | 恢复 5 能量 |
| 风堇 (1409) M2 | `on_hp_decrease(team)` | 速度 +30% |
| 风堇小伊卡天赋 | `on_hp_decrease(team, accumulated=true)` | 累积后统一治疗 |

### 23.2 设计目标

- 一个机制覆盖所有事件类型（资源 / 伤害 / HP / 状态）
- 支持同步触发 + 异步累积
- `$event` 可变上下文（hook 可修改原事件参数）
- target 动态过滤
- Hook 是 `sim_schema` 的声明字段，由 DSL 模板的 `hooks` 字段声明
- 不引入运行时 Python

### 23.3 Hook 定义

Hook 是角色/光锥/遗器模板上的声明：当某事件发生时，触发一组 effect。

```yaml
# 火花 climax 抵扣 sp（目标形态——不可编译：before_consume 事件未登记 + target_resource/scope 键未落地，
#  见 §23.4 状态列与 §23.5 字段表；modify_event 亦待收编，见 §23.6 注）
hooks:
  - event: "before_consume"
    target_resource: "sp"
    scope: "self"
    condition: "$resource.climax > 0"
    effects:
      - effect_type: "consume_resource"
        resource_id: "climax"
        amount: "$event.amount"
        on_insufficient: "clamp"
      - effect_type: "modify_event"
        event_updates:
          amount: "$event.amount - $last.actual_amount"
```

### 23.4 事件类型枚举

> **设计原则（发射点生成式）**：事件 = 引擎状态变更操作的**强制自动发射**——每个变更操作（削韧、modifier 施加/移除、资源增减、单位入场/离场、敌方行动……）都必须有对应发射点，事实自动在列。**本表是目标发射点全集 + 登记状态列**（永备，随引擎变更操作同步登记），不是封闭申请清单；"引擎变更操作 ↔ 发射点"双向对账是设计原则，**未接机器闸**（见 `13_validator.md` §13.3 末行注）。"状态"列与 `sim/bus.py` DEFAULT_CONTRACT 的一致由 lint 事件契约闸保证（`tests/docs/test_doc_lint.py`——**已登记集 == DEFAULT_CONTRACT − `04_modifier.md` §4.8 生命周期表**，契约有而两处皆无 = 闸炸）。hook 侧**不逐机制膨胀**：用 payload + `condition` 过滤表达具体机制（见本节末示例）。

> **载荷字段的机器可读注册表（2026-09-12）**：各事件 `$event` 字段以 `sim/bus.py`
> `DEFAULT_PAYLOAD_FIELDS` 为单一事实源（AST 收割自全部发射点，与本表"实发集"同义；
> 收割闸 `tests/sim/test_event_payload_registry.py` 双向同步）——**双侧闸**：发射侧
> `bus.emit`/`waterfall` 入口校验 payload 键 ⊆ 注册表（waterfall 放行链控键 `cancel`）；
> 模板侧 `build_compiler` 对 hook condition/effects 表达式槽/`target_filter`/字符串
> 选择器的 `$event.<字段>` 对账（错拼=运行期静默死钩，编译期炸；ctx 默认键
> `insert`/`cancel`/`targets` 放行）。

| event | 触发时机 | scope | `$event` 字段 | 可改性 | 状态 |
|-------|---------|-------|--------------|--------|------|
| `before_consume` | 任何 effect 试图消耗某资源前 | `self` / `team` | `amount`、`resource_id`、`source`、`target` | waterfall | **未登记**（写了编译期炸） |
| `after_consume` | 资源消耗完成后 | `self` / `team` | `amount`、`resource_id`、`actual_amount`、`target` | emit | **未登记**（写了编译期炸） |
| `before_gain` | 任何 effect 试图获得某资源前 | `self` / `team` | `amount`、`resource_id`、`source`、`target` | waterfall | **未登记**（写了编译期炸） |
| `after_gain` | 资源获得完成后 | `self` / `team` | `amount`、`resource_id`、`actual_amount`、`target` | emit | **未登记**（写了编译期炸） |
| `before_take_damage` | actor 受到伤害前（action 与 hook 直伤均在结算后、护盾/扣血前发射；waterfall 改写后的 amount 是后续扣账唯一来源） | `self` / `team` | `amount`、`damage_type`、`source`、`target`、`action_id`（来源行动 ID——逐段护盾前状态按原技能过滤）、`action_type`、`is_critical`、`split`（伤害分配模式，空串=非均分）、`is_indirect`（上游 AttackData.IsIndirect 原值）、`damage_tags`（上游 DamageTag 的整数枚举值列表）、`damage_custom_name`（上游 AttackData.CustomName 原值）、`block_damage_triggered`（本次命中将触发一次性免伤屏障；实发集；`is_breaking` / `tags` **未发射**） | waterfall | 已登记 |
| `after_being_hit` | actor 被命中后 | `self` / `team` | `amount`、`absorbed`（护盾吸收量）、`damage_type`、`source`、`target`、`is_critical`、`action_id`（来源行动 ID——逐命中附加效果按原技能过滤）、`action_type`、`actor_type`（攻击方类别）、`hit_targets`（本次攻击命中目标集合——"每命中 1 个目标"族计数/择高源）、`primary_target`（主目标 ID——Blast 主/邻条件判定）、`seg_index`（段序号——多段攻击按"一次攻击"过滤用）、`max_hit_split_count`（本次攻击实际总段数；Action 取解析后的 instances，hook 单段伤害为 1）、`split`（伤害分配模式，空串=非均分）、`is_indirect`（上游 AttackData.IsIndirect 原值）、`damage_tags`（上游 DamageTag 的整数枚举值列表）、`damage_custom_name`（上游 AttackData.CustomName 原值）、`block_damage_triggered`（本次命中实际触发了一次性免伤屏障）（实发集；`is_breaking` / `tags` **未发射**）。**两发射点同契约**（action 伤害段 + hook 伤害——黑塔/真理天赋追击等钩源伤害 2026-09-17 接线，单发射口 `engine._emit_after_being_hit`；hook 侧 `seg_index` = 链内第 N 个发伤 `deal_damage` 的序号，一次 hook 触发 = 一次攻击）：附加伤害（category `additional`——「不再触发命中类监听」）与真实伤害（无攻击判定——mechanics 02 §2.8）不发 | emit | 已登记 |
| `on_hp_decrease` | actor HP 降低时 | `self` / `team` | `amount`、`source`、`reason`、`target`、`damage_type`（`reason == 'hit'` 受击族发射携带——action 伤害与 hook 伤害两发射点同带，真伤为 `"true"`；结界/印记"非真伤才触发"过滤闸——昔涟 141502 真伤防递归；`reason == 'dot'` 声明式 DoT 跳伤族同带——值=跳伤属性 `dot_element`，桂乃芬 WoK「本体火伤」按元素过滤 tick 挂载点，2026-09-22 双通道合并。break/drain/set_hp 族无此字段）、`action_type`（同为 `'hit'` 族携带——action 伤害=行动类别、hook 非真伤伤害=伪行动类别 `follow_up`/`additional`；"指定技能造成的伤害"族过滤源——遐蝶 140701 星魂 1 四技限定。真伤/dot/break/drain/set_hp 族无此字段）、`is_critical`（同为 `'hit'` 族携带——暴击门控族挂载点：丹恒 100202 战技暴击施加减速；与 `before_take_damage`/`after_being_hit` 同名字段同义。期望模式恒 `false`——期望暴击区已并入伤害无离散暴击，掷骰模式读判定 trace） | emit | 已登记 |
| `on_hp_increase` | actor HP 回升时（**含满血溢出奶**——`excess` > 0 即便 `amount` == 0 也发射；月茧「受到治疗」解除判定仍按 `amount` > 0 内联） | `self` / `team` | `amount`、`excess`（溢出量 = 拟回 − 实际 clamp——「治疗溢出」族判定点：白露 A2 岐黄要论首实例；现有产蕊/tally 族消费者全按比例读 `amount`，0 值无害）、`source`、`reason`、`target`、`action_id`（引发本治疗的行动归属——hook 链 payload 透传：战技多跳/终结技奶/受击奶可分辨，白露 E4 首实例；无归属时为 `""`） | emit | 已登记 |
| `on_state_change` | actor_state 切换时（现态：引擎原生发射；**数据宏落地后降格为宏**——展开为 `after_apply_modifier` / `after_remove_modifier` + `singleton_group: actor_state` 过滤，模板写法不变） | `self` / `team` | `actor`、`to_state`（进入时）/ `from_state`（退出时）（实发集——进入/退出分两包；`source` / `target` 未发射） | emit | 已登记 |
| `on_resource_threshold` | 某资源达到阈值时 | `self` / `team` | `resource_id`、`threshold`、`direction`、`target` | emit | **未登记**（写了编译期炸） |
| `on_stat_threshold` | 面板属性穿越阈值时（资源阈值的面板版；如欢愉度首达 40%/80%） | `self` / `team` | `stat`、`threshold`、`direction`、`target` | emit | **未登记**（写了编译期炸） |
| `after_apply_modifier` | modifier 施加/刷新完成后（含叠层——怪物 `OnStack` 回调族中叠层触发型行为的挂载点，决策卡 #32 合并口径：每次施加即叠层，层数不变也发） | `self` / `team` | `modifier_id`、`modifier_type`、`stat`、`target`、`source`、`behavior_flags`（本次对象的原始行为旗标列表）、`stacks`、`duration`（事件主体层数/时长——`multiple` 额外实例事件为**实例值**、其余为操作后主件值；`$modifier` 命名空间据此读，不再恒读 primary） | emit | 已登记 |
| `after_remove_modifier` | modifier 移除完成后 | `self` / `team` | `modifier_id`、`reason`（`expire` / `dispel` / `purify` / `replace` / `shield_broken` / `cleanse` / `state_exit` / `source_death` 等——开放词表）、`target`、`source`（被摘件原施加者——`$modifier.source` 寻址，昔涟"标记消耗回源"族；2026-09-06 起实发）、`behavior_flags`（移除前保存的原始行为旗标列表） | emit | 已登记 |
| `battle_event_create` | CreateBattleEvent 创建战斗事件实体后、创建任务执行前 | — | `actor`（新实体 ID）、`event_id`、`source`（创建者 actor_id）、`team` | emit | 已登记 |
| `monster_phase_changed` | 怪物 current_phase 实际变化时（仅最外层执行帧提交后；嵌套提交先并入父帧，回滚/同值不发） | — | `actor`、`from_phase`、`to_phase` | emit | 已登记 |
| `monster_phase_change_begin` | 公共阶段模板在恢复 HP/韧性前发出（自定义事件 13；不同于 `current_phase` 字段的净变化事件） | — | `actor`（阶段发起者）、`param_entity`（OverrideParamEntity 目标，缺省发起者）、`targets`（存活及 limbo 的实体 ID 列表） | emit | 已登记 |
| `monster_phase_change_end` | 公共阶段模板恢复后发出（自定义事件 8）；带 `CustomEvent_MonsterChangePhaseTrigger` 的 `OnCustomEvent` 监听只接此事件 | — | `actor`、`param_entity`、`targets`（仅存活实体，不含 limbo） | emit | 已登记 |
| `modifier_custom_event` | 通用 TriggerModifierCustomEvent 对每个选中目标发射；非 DoT/公共换阶段的 OnCustomEvent 按 target=持有者接收 | — | `source`、`target`、`event_type`、`dynamic_key`、`value` | emit | 已登记 |
| `actor_enter` | actor 入场（波次敌人登场 / `summon`）时 | — | `actor`、`actor_type`、`wave_index`（实发集——回场包另带 `reason: "unbanish"`、召唤包另带 `reason: "summon"`；`position` **未发射**） | emit | 已登记 |
| `actor_exit` | actor 离场（死亡 / 放逐 / 召唤物解散）时（death 路径：`alive=False` + `remove_on_source_death` 来源件摘除**之后**发射——死后清理监听者读到摘除后终态，`04_modifier.md` §4.15）。本事件与 `on_kill` 一样允许离场持有者在 `alive=False` 后执行自身 hook，否则 DepartedEnd 结构性丢失 | — | `actor`、`reason`（实发值：`death` / `banish` / `dismiss`——含召唤者死亡联动解散）（实发集；`actor_type` **未发射**） | emit | 已登记 |
| `before_actor_exit` | actor **真离场前**（`alive=False` 置位**之前**——持有者仍在世，`alive` 执行闸不挡自身 hook；「消失时/死亡时」生前结算族的挂载点：遐蝶 1140706 晦翼自爆首实例，2026-09-17 时序扶正） | — | `actor`、`reason`（与 `actor_exit` 同包——实发值：`death`（`_check_death` 真死定论点，锁血/月茧/复活三层放行后）/ `dismiss`（`dismiss_summon_actor` 单漏斗：倒计时/主动解散/召唤者死亡联动））（实发集）**放逐（banish）不发射**——非真离场（回场 unbanish），`actor_exit` 的 `banish` 包无生前对偶 | emit | 已登记（2026-09-17） |
| `aha_instant_start` | 阿哈时刻开始（解控后、欢愉技代放前——21_elation.md §21.4） | `team` | `consumed`（本次结算笑点总值——常规=实时池/额外=模板声明档（爻光终结技 20——E1 后 40））、`extra`（1=额外阿哈时刻/0=常规）、`actors`（参演角色 actor_id 列表，按参演编号升序）（实发集） | emit | 已登记 |
| `aha_instant_end` | 阿哈时刻结束（授好活当赏/清池后——「阿哈时刻结束时」族挂载点：火花 E1 +5 笑点/E2 额外回合+爆点；池已清空，此时获得的笑点计入新一轮） | `team` | `consumed`、`extra`、`actors`（同上实发集） | emit | 已登记 |
| `on_banger_expire` | 好活当赏条目到期除名时（持有者回合结束逐条计时尽——21_elation.md §21.5；到期仅消失不转化笑点（2026-10-11 实测裁定——mechanics 08 §8.4）；「好活当赏结束时」族挂载点：绯英行迹 1505103「开不败」队友到期 50% 转化首实例） | `self` / `team` | `actor`（条目持有者）、`value`（到期条目笑点值——逐条目发射）、`current`（除名后合并值）（实发集） | emit | 已登记（2026-10-11） |
| `on_dot_retrigger` | DOT 结算时（自然结算：回合开始判定A 结算1；强制结算：`trigger_dot` 效果，见 `05_effects.md`） | `self` / `team` | `modifier_id`、`target`（实发集；`element` / `source` / `retriggered` **未发射**） | emit | 已登记 |
| `on_stance_countdown` | 上游 TriggerStanceCountDown 逐目标触发倒计时事件时（任务本身不削韧或置击破） | `self` / `team` | `source`、`target`、`ignore_mute_break` | emit | 已登记 |
| `on_toughness_damage` | 削韧结算时（每次削韧按实际量发射；击破本身另有 `on_break`，见 `04_modifier.md` §4.8） | `self` / `team` | `amount`（实际削韧量）、`source`、`target`、`bar_index`（实发集——条序（主条 0 起，见 `03_actor.md` §3.10）；`damage_type` / `action_type` **未发射**） | emit | 已登记 |
| `on_super_break` | 超击破结算时（已击破目标受击 → 本击名义削韧转化为超击破伤害，逐击发射；触发闸与段序见 mechanics 04 §4.4 双击破） | `self` / `team` | `source`（攻击方）、`target`、`action_id`（触发行动——hook 段归父语境行动 id）、`amount`（超击破伤害量）、`element`（伤害属性） | emit | 已登记 |
| `toughness_recovered` | 敌方回合开始韧性恢复结算前（击破态单位尝试恢复韧性的唯一入口；`cancel` = 阻止本次恢复、保持击破态且该次行动被消耗——残梅绽族，mechanics 04"真跳过"分流） | `self` / `team` | `target`（恢复者）、`amount`（韧性恢复量，缺省 = 满韧性） | waterfall | 已登记 |
| `on_enemy_action` | 敌方主动行动时（无论行动指向谁——云璃"敌方主动使用技能即触发反击"类） | — | `actor`（行动者）、`action`、`action_type`、`targets` | emit | **未登记**（写了编译期炸） |
| `shield_absorbed` | 护盾吸收结算时（受击链护盾层，逐实例按实际吸收量发射；mechanics 01 §1.3 并行吸收） | `self` / `team` | `shield_id`、`amount`（本实例吸收量）、`remaining`（吸收后剩余）、`source`、`target` | emit | 已登记 |
| `shield_broken` | 护盾实例后台破裂时（级联摘除关联 modifier——`after_remove_modifier` 带 `reason: "shield_broken"`，附带效果一并移除） | `self` / `team` | `shield_id`、`source`、`target` | emit | 已登记 |
| `shield_changed` | 护盾获得、吸收或破裂后的统一状态变更点；敌人 `OnShieldChange` 按自身窄化，Listen 形式全局监听 | `self` / `team` | `shield_id`、`amount`（本次获得/吸收量，破裂=0）、`remaining`（变更后剩余）、`reason`（gain/absorb/break）、`source`、`target`（护盾状态所属实体） | emit | 已登记 |
| `on_revive` | 死亡检查触发复活时（消费复活件，按生命上限百分比回拉；复活件为 modifier `revive_percent` 字段，见 `04_modifier.md` §4.15） | `self` / `team` | `target`、`percent`、`hp`（回拉后 HP）、`source` | emit | 已登记 |
| `on_hp_lock` | 锁血钳制结算时（modifier `hp_lock`：布尔件致死钳 1 血；`lock_threshold>0` 件 HP 低于 `MaxHP×阈值` 即钳住，不论致死与否——敌人 `OnLockHPThresholdReached` 直译。"无法被继续削减生命值"族挂载点；遐蝶 1407102 死龙半"焰息打到锁血敌人"支） | `self` / `team` | `source`（伤害来源）、`target`（锁血者）、`action_id`（造成伤害的行动 id——hook 伤害继承触发事件的行动 id，无行动来源（dot 等）为 `""`）（实发集） | emit | 已登记（2026-09-09） |
| `on_gain_energy` | 能量获得结算前（`before_gain` 的能量专门化——**一切能量获得路径的统一改写点**：行动回能（普攻/战技/终结技/追加，整动作一次，见 mechanics 05 §5.1）、受击回能（同 §5.1）、effect 原语 `gain_energy`（秘技装填预置/光锥/行迹/星魂通道）、**进战初始能量补发**（2026-10-11 事件化——`engine._grant_initial_energy`：创建 0 起账、hook 订阅后补发，旧「布场非事件」翻案，忘却之庭实测终审）） | `self` / `team` | `actor`（获得者）、`amount`（ERR 乘算前基础量，waterfall 改写发生在 ERR 之前）、`source`、`action_id`（effect 原语无 action，为 `None`）、`reason`（`"being_hit"` / 行动类别名 `"basic"`·`"skill"`·`"ultimate"`·`"follow_up"` 等 / `"effect"` / `"initial_energy"`=进战初始能量——source 同标，系统布场发放与「队友提供的能量恢复技能效果」族区分的过滤锚）、`err_exempt`（mechanics 05 §5.3 具名豁免：不乘 ERR，事件照发；进战 50% 布能恒豁免） | waterfall | 已登记 |
| `on_resource_gain` | 自定义资源获得/消耗结算后（行动级 `resource_gain`、hook `gain_resource`、`consume_all_resource` 清零发负值包；银行转移/阈值触发族的挂载点——1408 模板在用） | `self` / `team` | `actor`、`resource_id`、`amount`（负值 = 消耗）、`current`（结算后当前值）、`overflow`（本次 max 截断溢出量——溢出驱动族读取端：黄泉残梦→四相断我，2026-09-15 接线） | emit | 已登记 |
| `before_consume` | 资源消耗结算前（自定义资源统一入口负向增量 + SP 通道；**抵扣唯一挂载点**——火花 climax 抵扣族：改写消耗量或取消，抵扣发生在扣减前；消耗被取消则不发射 `after_consume`、资源不动） | `self` / `team` | `actor`（消耗者；SP 为队级资源恒 `""`）、`resource_id`（自定义资源 id 或 `"sp"`）、`amount`（正数=拟消耗量，waterfall 可改写）、`reason`（消耗来源——SP 通道透传 `_adjust_skill_points` 的 reason：`action:<id>`=行动耗点（**行动归属唯一判定凭据**——饮月逆鳞只抵自身三档强化普攻 1213 首实例）/`hook`=gain_skill_point 钩/`""`=其余路径；自定义资源通道暂无此字段语义、发射为 `""`） | waterfall | 已登记（2026-09-06） |
| `after_consume` | 资源消耗结算后（`before_consume` 未取消时发射；记账/对偶触发族的挂载点——绯英 `after_gain` 对偶族） | `self` / `team` | `actor`、`resource_id`、`amount`（实际消耗量，截断后）、`current`（结算后当前值） | emit | 已登记（2026-09-06） |
| `before_drain` | `drain_hp` 生命流失**逐目标**扣减结算前（**HP 消耗抵扣唯一挂载点**——遐蝶 E2「炽意」抵扣焰息耗血族：`modify_amount` 改写扣量（0=全额免扣）或 `cancel_event` 整笔跳过；抵扣发生在扣减前，取消/改 0 后不发 `on_hp_decrease`。drain 不是伤害维持不走 `before_take_damage`/护盾/总伤记账） | `self` / `team` | `source`（流失发起者=hook 持有者）、`target`（被扣者）、`amount`（拟扣量，floor 截断前，waterfall 可改写）、`floor`（保底）、`reason`（恒 `"drain"`）、`action_id`（继承触发上下文的行动 id——hook 链外发射为 `""`） | waterfall | 已登记（2026-09-10） |
| `battle_end` | 战斗终止时（结构化日志终局锚点；一次性不重发） | `team` | `reason`（实发值：`all_allies_dead` / `target_killed` / `max_action_value_reached` / `max_cycles` / `max_turns`） | emit | 已登记（2026-09-07） |
| `on_skill_point_change` | 战技点增减时（结构化日志 SP 槽取数点） | `team` | `before`、`after`、`reason`（变化源——`action:<id>` 行动耗产 / `hook` 钩产点 / `""` 其余；花火"因战技消耗"过滤族，2026-09-12）、`turn`（回合序号 = 已完成行动数+1——「同一回合消耗≥N 点」回合窗族取数锚，2026-10-12）、`consumer`（耗点行动者 actor_id——仅行动耗产路径携带，增益/非行动路径恒 `""`；「任意角色自身同一回合累计耗点」逐角色×回合记账族取数锚，23061/23053 首实例，2026-10-12） | emit | 已登记（2026-09-07） |
| `on_energy_change` | 角色能量实际变化后；回能、终结技/hook 耗能、hook 设值共用同一事实点，值不变不发 | `self` / `team` | `target`（能量所属实体）、`before`、`after`、`source`、`reason`（`being_hit` / 行动类别 / `ultimate` / `effect` / `set` / `initial_energy` 等） | emit | 已登记 |
| `on_unselectable_start` | set_targetable 使任一侧由可选变不可选时；状态不变不重发 | `self` / `team` | `target`（状态变化实体）、`source`（触发者）、`enemy_targetable` / `ally_targetable`（变化后的双侧状态） | emit | 已登记 |
| `on_unselectable_end` | set_targetable 使任一侧由不可选恢复可选时；状态不变不重发 | `self` / `team` | `target`（状态变化实体）、`source`（触发者）、`enemy_targetable` / `ally_targetable`（变化后的双侧状态） | emit | 已登记 |
| `on_ultimate_prepare` | 终结技已选定且通过重复形态检查后、扣能与实际执行前 | — | `source`、`action`（行动 ID；目标尚未解析，不携带 target） | emit | 已登记 |
| `on_become_target` | 成为技能目标时（逐目标发射；140804"成为目标获火种/队友给暴伤"族的挂载点） | `self` / `team` | `target`、`source`、`action_id`、`action_type`、`insert`（是否插入行动） | emit | 已登记 |
| `before_action` | 行动目标解析完成后、SP/能量/伤害及其他效果结算前（怪物 `OnBeforeSkillUse` / `OnListenBeforeAttack` / `OnInsertActionStart` 的挂载点；与 `on_action` 施放后广播为前后两锚） | `self` / `team` | `actor`、`action_id`、`action_type`、`actor_type`、`target`（主目标）、`targets`（已解析目标列表）、`target_type`、`insert` | emit | 已登记（2026-11-17） |
| `on_action_end` | 行动结算完毕时（执行帧提交后发射，订阅者读到行动后状态；含插入行动——与 `on_action`（施放广播）为前后两锚，怪物 `OnActionEnd` 回调族的挂载点，如再动配额 `OneMorePerTurn` 族的额度扣减） | `self` / `team` | `actor`（行动者）、`action_id`、`action_type`、`actor_type`、`insert`（是否插入行动）、`hit_targets`（本行动实际命中目标，按首次命中顺序去重） | emit | 已登记（2026-10-31；hit_targets 于 2026-11-17 接入） |
| `on_immune` | modifier 施加被硬免疫拒绝时（施加前硬拒，与概率抵抗分通道） | `self` / `team` | `modifier_id`、`target` | emit | 已登记 |
| `on_resist` | debuff/dot/control 效果命中判定被抵抗时 | `self` / `team` | `modifier_id`、`target`、`chance`（本次命中率） | emit | 已登记 |

**可改性列**：`waterfall` = 可修改（hook 可用 `modify_event` 改写白名单 payload）；`emit` = 只读事实通知（禁止 `modify_event`，validator 校验）。契约与白名单全文见 §23.6；`04_modifier.md` §4.8 生命周期发射点的可改性在该表同列声明。`action_type` / `tags` 为伤害事件的行动类别与类别标签集合（改写语义见 §23.6——注意 `tags` 当前**未发射**，见上表）。`stat`（`after_apply_modifier`）为该 modifier 影响的属性键列表（stat/scaling/override 三表并集，无则空表）——按属性过滤写 `'spd' in $event.stat`。

`reason` 取值示例：`"damage"` / `"consume"` / `"dot"` / `"drain"` / `"heal"` / `"drain_back"`。

> 注：`on_extra_turn`（额外回合开始）属 `04_modifier.md` §4.8 的 modifier 生命周期触发器（与 `on_turn_start` 同族），不在本表——hook 侧如需响应额外回合，经 modifier trigger 表达。

**发射点 + 过滤的组合示例**（替代新增事件类型）：

```yaml
# 符玄六壬式"被施加 debuff 时反击"——不是 on_debuff_applied 事件，是 apply_modifier 发射点
- event: "after_apply_modifier"
  condition: "$event.modifier_type == 'debuff' && $event.target != $self"
  effects: [...]

# 原目标死亡、改在新登场敌人身上触发——actor_enter 发射点
- event: "actor_enter"
  condition: "$event.actor_type == 'monster'"
  effects: [...]

# CB 到期转化（绯英 1505103「开不败」）——on_banger_expire 发射点（2026-10-11 落地；
# 好活当赏=引擎原生条目列表非 modifier，旧 after_remove_modifier 设计稿退役）
- event: "on_banger_expire"
  condition: "$event.actor != '1505'"
  effects: [...]

# 雪衣天赋：削韧按量叠【恶报】——削韧发射点（削韧量在 payload），追加攻击不叠层用 action_type 过滤
- event: "on_toughness_damage"
  scope: "team"
  condition: "$event.action_type != 'follow_up'"
  effects:
    - effect_type: "gain_resource"
      resource_id: "xueyi_karma"
      amount: "$event.amount * $self.karma_per_toughness"   # 换算系数经 variable_bindings 绑定
```

> 2026-08-15 落地

### 23.5 Hook 字段

| 字段 | 类型 | 默认 | 说明 | 状态 |
|------|------|------|------|------|
| `event` | enum | 必填 | 见 §23.4 | 已接线（契约闸——不在 DEFAULT_CONTRACT 编译期炸） |
| `condition` | expression | `"true"` | 触发条件 | 已接线（白名单预编译 + hook ctx 求值） |
| `effects` | `List[Effect]` | `[]` | 触发时执行的 effect 列表 | 已接线（已收编 effect_type 子集，见 `05_effects.md` §5.2） |
| `target_resource` | string | 视 event | 资源类事件必填（如 `"sp"`） | **未落地**（`_HOOK_KEYS` 无此键，写了编译期炸） |
| `scope` | enum | `"self"` | `"self"` / `"team"` | **未落地**（同上） |
| `accumulated` | bool | `false` | 是否累积模式 | **已接线**（2026-09-06，见 §23.9——无 `flush_triggers` 编译期炸） |
| `flush_triggers` | `List[event]` | `[]` | 累积模式下消费队列的时机；可填 hook 事件（§23.4）或 modifier 生命周期触发器（如 `on_turn_start`、`on_after_action`） | **已接线**（逐事件过契约闸；modifier 生命周期触发器走同一总线事件名） |
| `target_filter` | expression | `"true"` | 累积模式下过滤 `$event.targets`（`$it` 绑定候选 target id） | **已接线**（白名单预编译；写了但未声明 `accumulated` 编译期炸指路） |

> 合法键单一事实源：`sim/compile/build_compiler.py` `_HOOK_KEYS = {event, condition, effects}`——本表标"未落地"的字段写了编译期炸；本章涉及这些字段的示例（§23.3、§23.7、§23.9）均为目标形态，不可编译。

### 23.6 `$event` 上下文

Hook effects 执行时，引擎注入 `$event` 对象。

> **实现状态**：可改键白名单 v0.1 仅 `amount` / `cancel` 已接线（`sim/bus.py` waterfall 闸——改写其余键即炸）；`modify_event` **effect_type 未收编**（不在 `ENGINE_EFFECT_TYPES`，写了编译期炸）——现役改写路径 = 具名 effect 对偶：`cancel_event`（整笔取消，已实现）+ `modify_amount`（扣量改写，2026-09-10 收编——`updates["amount"]` 写槽，`05_effects.md` §5.2；遐蝶 E2「炽意」抵扣首实例）。下文 `target` / `targets` / `source` / `action_type` 改写与示例（姬子•启行 / 飞霄族）均为目标态；另注意 `on_cast` 不在 hook 契约（§23.4 状态列），hook `event:` 写了编译期炸。

**事件可改性契约（waterfall / emit）**：每个事件声明可改性（§23.4 表"可改性"列；`04_modifier.md` §4.8 生命周期发射点同）——

- `waterfall`（可修改）：hook 可用 `modify_event` 改写白名单 payload；引擎在 hook 链后按 `$event` 当前值继续原事件处理
- `emit`（只读）：事实通知，**禁止 `modify_event`**——validator 校验 error（见 `13_validator.md` §13.3）

**可改字段白名单**（仅 waterfall 事件，`event_updates` 只允许这些键）：

| 字段 | 语义 |
|------|------|
| `amount` | 数值改写（抵扣/分摊等） |
| `target` / `targets` | 目标改写（非累积模式为单数 `target`，累积模式聚合后为列表 `targets`） |
| `cancel` | 取消原事件 |
| `source` | **来源重归因**——改写事件的来源归属（姬子•启行"助战技视为姬子•启行施放战技"） |
| `action_type` | **行动类别改写**——改写事件的行动类别（飞霄行迹"终结技伤害视为发动追加攻击"；千冶•刃/貊泽/黄泉同类重标记）；改写为 `"none"` = **归因抹除**——无类别，不触发类别监听、不吃类别增伤（饮月"不视为使用战技"） |

**不可改字段**：`resource_id`、`damage_type`、`reason`、`bar_index` 等事实字段。

> **注意区分**：`source` / `action_type` 改写改的是**事件归因与行动类别**——影响触发器监听（"施放战技时"类按改写后的 `source` / `action_type` 判定）与加成命中（`hit_condition` / `dmg_bonus_by_type` 按改写后值匹配）；**不是**伤害类型标签——`damage_type` 全程只读。改写 `action_type` 时引擎同步更新 `tags` 中的主类别位。

```yaml
# 姬子•启行天赋（151004）：助战技视为姬子•启行施放战技——来源重归因 + 类别改写（on_cast 为 waterfall，见 04_modifier.md §4.8）
# （目标形态——不可编译：on_cast 不在 hook 契约（§23.4 状态列）、modify_event 未收编（本节首注））
hooks:
  - event: "on_cast"
    condition: "$event.action_type == 'assist' && $event.source != $self"
    effects:
      - effect_type: "modify_event"
        event_updates:
          source: "$self"            # 来源重归因：视为姬子•启行施放
          action_type: "skill"       # 类别改写：视为施放战技 → "施放战技时"类触发器正确命中
```

```yaml
# 飞霄行迹：终结技伤害视为发动追加攻击——行动类别改写
# （目标形态——modify_event 未收编、action_type 不在 v0.1 可改键白名单，见本节首注）
hooks:
  - event: "before_take_damage"
    condition: "$event.source == $self && $event.action_type == 'ultimate'"
    effects:
      - effect_type: "modify_event"
        event_updates:
          action_type: "follow_up"   # 追加攻击加成（hit_condition / dmg_bonus_by_type.follow_up）命中
```

```yaml
- effect_type: "modify_event"
  event_updates:
    amount: 0        # 取消原消耗/伤害量
    cancel: true     # 取消原事件
```

> 2026-08-14 落地

### 23.7 `$last` 上下文

> **实现状态**：**已接线**（2026-09-06）——`$last`/`$prev` 同值（合并命名），
> effects 链内逐 effect 可见上一个 effect 的主数值结果（`deal_damage`/`heal` 记
> `actual_amount` 合计）；链首 effect 引用字段按求值失败口径（不静默吞）。
> `before_consume`/`after_consume` 事件已登记（§23.4 表，同日）。

在 hook 的 `effects` 链中，后执行的 effect 可通过 `$last` 读取上一个 effect 执行后的 `$event` 状态。典型用途是 `modify_event` 后计算剩余量：

```yaml
hooks:
  - event: "before_consume"
    target_resource: "sp"
    scope: "self"
    condition: "$resource.climax > 0"
    effects:
      - effect_type: "consume_resource"
        resource_id: "climax"
        amount: "$event.amount"
        on_insufficient: "clamp"
      - effect_type: "modify_event"
        event_updates:
          amount: "$event.amount - $last.actual_amount"
```

**`$last` 可读字段**：上一个 effect 执行后 `$event` 的当前值，常见包括 `amount`、`actual_amount`、`cancel`、`target`、`targets` 等。具体可用字段与当前 hook 事件类型相关。

**注意**：`$last` 只在同一个 hook 的 `effects` 链内有效；跨 hook 或跨 action 的 effect 之间没有 `$last`。

### 23.8 `modify_event` effect_type

`modify_event` 用于在 hook 中修改原事件参数：

```yaml
effect_type: "modify_event"
event_updates:
  amount: "$event.amount - $last.actual_amount"
  target: "$self"
```

引擎在 hook effects 执行后读取 `$event` 当前值，继续原事件处理。

**约束**：`modify_event` 仅可用于 `waterfall`（可修改）事件；对 `emit`（只读）事件使用，或 `event_updates` 键超出白名单（`amount` / `target` / `cancel` / `source` / `action_type`），validator 报错（契约全文见 §23.6）。

### 23.9 累积窗口模式

> **实现状态**：**已落地**（2026-09-06）——`accumulated` / `flush_triggers` / `target_filter`
> 三键接线：主事件按 condition（快照口径）入队不执行；flush 事件命中时聚合 `$event`
> （= 末事件 payload + `targets`：首现序去重 + `target_filter`（`$it` 逐候选）过滤后）
> 执行一次 effects → 队列清空（全被滤出也清空，防残渣反复触发）。队列挂在 HookRuntime
> 实例上随引擎深拷贝（检查点语义正确——back/goto 恢复检查点时刻的未消费队列）。
> effect target 选择器新增 `$event.targets`（聚合目标清单）。fixture 999905（风堇小伊卡
> tally 替身）dogfood；真实风堇 1409 标注归记忆战舰批次。下例 `drain_hp` 仍待收编。

某些机制不是“事件 → 立即反应”，而是“事件 → 记录 → 下个时机统一处理”。

```yaml
- event: "on_hp_decrease"
  scope: "team"
  accumulated: true
  flush_triggers: ["on_turn_start", "on_after_action"]
  condition: "$event.target != $self.memosprite"  # 排除小伊卡自身（drain 会再发 on_hp_decrease，防自循环；与 07/22.11 统一）
  effects:
    - effect_type: "drain_hp"
      target: "$self.memosprite"
      amount: "$self.memosprite.max_hp * $self.memps_drain_pct"
      drain_ratio: 1.0
      heal_target: "$event.targets"
```

**累积队列机制**：
1. 事件触发时：把 `$event` 推入队列（不执行 effects）
2. `flush_triggers` 触发时：取出队列所有事件，聚合 `$event.targets`
3. `target_filter` 对每个 target 求值，过滤后执行一次 effects
4. 队列清空

### 23.10 真实用例

| 角色 | skill ID | hook 配置摘要 |
|------|---------|------------|
| 火花 (1501) | 150120 | `before_consume(sp)` → 优先消耗 climax，修改 `$event.amount` |
| 银狼 LV.999 (1506) | 150603 | `after_consume(sp, scope=team, condition: "in_zone('godmode') && chance(1.0)")` → 盲盒三选一 |
| 绯英 (1505) | 150504 | `after_gain(energy)` → gain certified_banger；`after_gain(certified_banger)` → gain energy |
| 符玄 (1208) | 120802 | `before_take_damage(team)` → 分摊 65% 伤害 |
| 符玄星魂 4 | 120804 | `after_being_hit(team)` → 符玄 gain 5 能量 |
| 风堇 M2 | 140902（星魂 rank id，与战技 skill id 同号不同物） | `on_hp_decrease(team)` → 速度 +30% |
| 风堇小伊卡天赋 | 1140903 | `on_hp_decrease(team, accumulated=true)` → 小伊卡 drain + heal |

### 23.11 触发顺序

```
event 触发
    ↓
[before_* hooks] 同步执行
    ↓
hook effects 修改 $event
    ↓
原事件按 $event 当前值执行
    ↓
[after_* hooks] 同步执行
    ↓
[on_* hooks] 异步累积（accumulated=true）
```

同一事件多个 hook 按**注册顺序**执行——注册顺序是**确定的一等规则**，不是"一般"：

1. **同 actor 内**：按模板 `hooks:` 块的**声明顺序**（模板作者可控、可读）；
2. **星魂追加**：eidolons 的 hooks 按 E1→E6 序号追加在模板 hooks 之后；
3. **跨 actor**：按编队位（position 小者先）——**实现约定，非实测结论**（社区对"多被动挂同一事件的相对顺序"无公开测试；哪天实测出真规则，以实测为准改写本条）。

**顺序敏感（良定义）**：两个 hook 交换执行顺序会导致结算结果不同 → 这两个 hook**都**属于顺序敏感（可机器判定：交换跑两遍，结算 diff 非零）。纯加算型效果（攻击+8%/攻击+12%）交换无差异，天然不敏感；改写链（分摊/护盾/减伤）与取消链天然敏感。

**全局顺序表**：顺序敏感的 hook 集中登记在全局文件（`data/sim_templates/global/trigger_order.yaml`，按事件名列出 hook id 顺序，小者先）——机制定义留在各角色模板，**顺序编排集中一处**（接线图：电器归各家，通电顺序归配电箱）；插入=表里加一行，不改他人；lint 校验表中 hook id 必须存在。不敏感的 hook 不进表，按上述注册序执行——表永远只装那一小撮改写链/取消链。

> **实现状态**：**v1 已落地**（2026-09-07）——`global/trigger_order.yaml`（可选文件，
> 缺省=编译产物列表序零迁移）：编译期加载进 `CompiledEncounter.trigger_order`，
> `HookRuntime._subscribe_compiled_hooks` 按"文件声明序 → 编译产物列表序兜底"排序
> （sorted 稳定——同优先级保持编译序）；形状闸（order 值须 actor_id 列表）。
> 跨 actor 编队位序（上条 3）现为**实现约定**（未实测，同注）。

> **实现状态**：`trigger_order.yaml` **未落地**——`data/sim_templates/global/` 不存在该文件、无消费代码与 lint 校验；现役 hook 执行顺序 = 编译产物列表序（模板声明序 + 星魂追加序在编译期成形，见 `sim/hooks.py` `_subscribe_compiled_hooks`；跨 actor 编队位序未显式实现）。已挂本地待办台账在案。

**有据锚点**（官方/社区已钉死的顺序，与本规则不冲突时以锚点为准）：符玄分摊先于护盾（官方技能文本 "before this DMG is mitigated by any Shields"）；DoT 按施加顺序 FIFO（Arcana 队尾、Hysilens 结界最后）；FUA > 终结技 > 额外回合 > 普通回合，同级 FIFO；AV 并列按编队位（角色先于敌人）。

理由：waterfall hook 是对 payload 的**连续改写**（分摊 ×65% 与护盾 −1000 交换结果不同），且 `$last` 让后序 hook 能读前序改写——组合链是顺序敏感的，所以顺序必须是显式规则而非实现细节。（对比：纯加算型 stat buff（攻击+8%/攻击+12%）与顺序无关，本规则只约束改写链与触发链。）

### 23.12 与 Modifier 体系的关系

Modifier 的 `on_turn_start` / `on_before_hit` 等 trigger 与本章 hook **同属一套统一事件总线**：事件 = 发射点 + payload；响应（modifier / hook / zone 等）= `condition` 过滤 + effects。分工只是响应者的语义侧重：

- modifier 聚焦于**状态加成/减成**的持续效果（其 trigger 即总线上的带过滤响应；`on_memosprite_attack` 等复合名是语法糖，见 `04_modifier.md` §4.8）
- hook 聚焦于**事件响应**的瞬时逻辑（抵扣、分摊、双向同步、累积治疗等）

事件枚举唯一事实来源是本章 §23.4；新增事件一律先考虑"现有发射点 + 过滤"，不逐机制膨胀枚举。

### 23.13 引擎实现要点（概述）

**Hook 注册表**：

sim 引擎启动时扫描所有模板的 `hooks` 字段，构建事件分发表（下例为**目标形态**示意——现役订阅是 **event 单键**（`sim/hooks.py` `_subscribe_compiled_hooks`：`bus.subscribe` / `subscribe_waterfall` 按契约 emit/waterfall 分流），`target_resource` 复合键维度未落地）：

```
{
    ("before_consume", "sp"): [hook1, hook2],
    ("after_gain", "energy"): [hook3],
    ("on_hp_decrease", None): [hook4, hook5],
    ...
}
```

**事件分发**：引擎每次执行 effect 前/后，检查对应事件类型的 hook 列表，依次调用。

**生成式发射**：引擎每个状态变更操作在变更点**强制自动发射**对应事件（发射是变更操作的固有步骤，不可遗漏）；新增引擎变更操作必须同步在 §23.4 对账表登记发射点（对账闸见 `13_validator.md` §13.3）。

**累积队列**：每个累积 hook 有独立队列，`flush_triggers` 触发时消费。

### 23.14 TBD

1. `condition` 表达式完整 BNF（是否支持 `chance(N)` / `in_zone(id)` 等内建函数）
2. ~~`$event.cancel` 语义：取消后原 effect 是否完全不执行？~~ **已答**：cancel 语义三瀑布钉死——`before_take_damage` cancel = 跳过本次伤害、`toughness_recovered` cancel = 阻止本次韧性恢复（击破态维持、行动被消耗）、`on_gain_energy` cancel = 取消本次回能；bus 层 `cancel` 即断链（`sim/bus.py` waterfall）
3. 累积队列生命周期：跨回合 / 跨波次是否清空？
4. ~~Hook 死锁防护：hook 触发新事件又触发 hook，是否限制嵌套深度？~~ **已答**：重入软警告（深度 > 20 写一条警告日志，不掐断——合法追击长链不受限）+ 硬帽 128（RuntimeError 熔断，带事件名可诊断），见 `sim/bus.py` `EventBus`
5. `target_filter` vs `condition` 边界是否冗余？
6. ~~Hook 与 modifier trigger 体系是否合并？~~ **已裁决：合并**——本章为统一事件总线正文档，见 §23.12
7. ~~`random_select` effect 是否独立 effect_type？~~ **已答**：以 `random_pick` 登记（`05_effects.md` §5.2，待收编）——独立 effect_type，非 hook 特例

### 23.15 执行帧（ExecutionFrame）

> 裁决卡：`designs/DECISIONS.md` #26（2026-10-22）。实现：`sim/frame.py`（帧件）、
> `engine._execute_action`（压栈/提交/回滚）、`enemy_ai.config_ai_dynamic_value`
> （读取链）、`hooks._hook_functions`（`roll` 宿主注入）。

**执行帧** = 一次行动执行，或帧外事件的一条 hook 链执行的瞬态上下文，承载以下"执行内"语义（核心读/写两条；完整四条含阶段通知/目标记账见 `sim/frame.py` 头注）：

1. **写后读（read-your-writes）**：`set_dynamic_value` 在行动执行内的写入先入帧覆盖层，
   同执行内（含同窗事件链上后续 hook 的 condition/effect）立即可读；
2. **执行级随机绑定（共享掷骰）**：`roll(key)` 一次执行内首次求值采样一次、绑定帧内，
   后续读取零消耗——同一次攻击的多处表达式读到同一个骰子。

#### 帧的生灭与提交/回滚

- 帧随 `_execute_action` 同步调用栈生灭：进入压栈、正常返回提交、**异常整帧丢弃**——
  与 ConfigAI 解释器选不出技能时回滚 dynamic_values 的既有先例（`enemy_ai.py`
  `choose_action`）同口径。帧覆盖范围含本行动的 `on_action` 广播（引擎调用方把广播载荷
  传入 `_execute_action`，在弹栈前发射）——概率分支（`bind_roll`/`roll`）编译产物挂在
  on_action 上仍在帧内；调用方随后发射的其他事件（如 `on_ultimate`）虽在行动帧外，
  HookRuntime 会为每条尚无帧的 hook 链自动建立短帧，正常结束提交、异常丢弃。
- 嵌套执行（`trigger_action` 插入行动/追击、终结技代放）压**子帧**；子执行是完整
  隔离单元——子帧的写入对子执行内部可见、对外不可见；**子帧提交后其写入并入父帧
  覆盖层**（父帧后续读者可见；父帧若回滚，子帧已提交的写入一并丢弃）。最外层帧提交
  时覆盖层才合并进已提交态 `_enemy_policy_state[...]["dynamic_values"]`。
  `current_phase` 同样先写覆盖层，提交时写入独立运行态字段而非 `dynamic_values`。
  其变化按怪物合并为净变化，仅最外层提交后发射 `monster_phase_changed`；帧内改回原值、
  同值写入或帧回滚均不发事件。
- 同窗 hooks / modifier 回调（同一行动 emit 出的事件链）**共享父帧**——
  "modifier 回调写 → 同窗后续事件读"的跨事件链载体就是本帧。
- 帧是**瞬态**字段（覆盖层/绑定表都不进存档）——已提交 dynamic_values 照旧走
  `#25` 存档通道，世界线一致口径不变。

#### dynamic_value 四层读取链

`config_ai_dynamic_value`（与 `dynamic_of()` 宿主函数同通道）读取优先级：

```
① 当前帧覆盖层（未提交写入，仅帧内读者可见）
② 已提交态（_enemy_policy_state[...]["dynamic_values"]）
③ 核定初值（config_ai_initial_values）
④ 缺省（AIFlag/AICounter 族 1，其他 0；current_phase 缺省 1）
```

注意与 §23 快照语义的分层共存：**hook 级 condition 的快照求值一字未改**——快照冻结的
是"已提交态"（事件发生前的面板/modifier 等）；帧覆盖层是"执行内未提交写入"，快照层
的 condition 也是帧内读者，照常读覆盖层（read-your-writes），但读不到**同窗其他 hook
效果已落地、且还没写进覆盖层**的普通状态改动。等价数据库隔离级别的分层：
repeatable-read（事件间快照）之上叠 read-your-writes（执行内覆盖层）。

#### `roll(key)` 分域规则

| 求值域 | 语义 |
|--------|------|
| effect 执行层（effect `amount`/effect 级 `condition`/`target_filter`/命中域） | 首调采样一次（消耗主 RNG 流 `pipeline.rng` 一次）并绑定帧内；后续读取零消耗返回绑定值 |
| hook 级 condition（快照层，`_hook_condition_ok`） | **只许读已绑定**——读未绑定键显式报错（该错按 hook condition 求值失败口径处理：⚠ 日志 + 不触发），**禁止采样**——condition 无副作用的纯洁性不破（双跑类病例安全） |
| 无活动执行帧（策略/available_if 等决策期求值） | 显式报错——roll 只活在行动或事件 hook 的执行帧内；直接 effect 调用不自动建帧 |

- 绑定表以**帧**为命名空间（不按 actor 分键）：一次执行内所有求值点共享一份绑定；
  **绑定不跨帧提交合并**——子帧提交只合并写入，父帧再读同键视为未绑定（effect 层
  重新采样）。跨执行的多抽/随机记忆（上游 `RandomMaskKey`/`RandomCount` 等形态）走
  持久态，不归帧（编译器翻译期另行钉）。
- 两种模式（roll/expected）都消耗主流一次——与 `chance()`/`random()` 同口径，
  保证同 seed 两模式采样序列一致（存档/回放世界线一致的前提）。
- 回放确定性：同 seed + 同决策序 → 同采样序自动成立（绑定后读取零消耗，
  求值序冻结无需扩展）。
- `bind_roll` 原语（编译器概率分支翻译的前置绑定锚，`05_effects.md` §5.2 登记）：
  `roll_key`（稳定键）+ 可选 `scale`（缺省 1）——effect 域把 `roll(roll_key) × scale`
  绑定进当前帧（roll 模式采 `pipeline.rng`；expected 模式绑 `0.5 的下邻浮点 × scale`，
  与 `mechanic_chance` 的 `p>=0.5` 期望口径逐比特一致）；守卫用 `roll('<键>')` 读绑定值。
  无帧的直接 effect 调用显式报错（同 `roll` 分域规则）；帧外事件的 hook 链会由
  HookRuntime 自动建帧，因此主动与事件域概率分支均可注册。`loop_effects` 的每次迭代携带独立 `loop_index` 并并入绑定键：同一迭代内各分支仍共享一次采样，不同迭代重新采样；无循环语境的键不变。

---
