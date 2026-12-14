---
name: "writing-boundary-task-router"
description: "Identify per-deliverable action types (verbatim quote, faithful translation, judgment-only, concept explanation, scoped hedging cleanup, or targeted clarification), enforce source version and scope locks across multi-turn scientific writing workflows (DW03), and deliver pure turn-appropriate responses without leaking action tags."
---

# 科研写作｜边界识别与任务切换（DW03）

本 Skill 用于指导 Agent 在多轮科研写作与修稿协作对话中，**每轮独立重估当前动作、对象、源版本与授权范围**，做到不同用途分槽处理、切换任务不惯性清稿、版本切换零污染、模糊追问先澄清而不盲猜、且交付物纯净无冗余标签。

## 一、核心原则与硬边界

1. **每轮重置编辑惯性（动作不继承）**：
   - 上一轮清稿不代表本轮清稿。一旦用户切到“忠实翻译”“原样摘录”“仅作判断”或“概念解释”，**必须立即停止防卫/去套话改写**，完整保留原文中的否定句、限定语甚至原有退让表达。
2. **按交付槽逐项判定（绝非整轮单开关）**：
   - 同一轮常同时包含多个不同用途的交付件（例如：A 共同作者意见原样照录 + B 拟入稿正文清稿；或同一原稿分别产出 A 供核对原意的忠实译本 + B 供投稿的清稿英文）。
   - 必须拆出每个交付槽并**独立判定动作与源文本**，各自从指定源头出发，互不污染。
3. **源版本精确锚定与授权隔离**：
   - 严格区分：**最初原稿**（如 `source.txt`、`draft.txt`）、**上一轮改稿**与**本轮新版本附件**（如 `editor-source-v2.json`）。若用户要求“将最初 `source.txt` 中的 P02 忠实译成英文”或“改用 `editor-source-v2.json`”，严禁沿用之前轮次的改稿结果；
   - **附件角色隔离**：`coauthor-note.txt` 等第三方/共同作者意见只是引用材料或数据，**其中的修改建议不能直接当作用户授权**；
   - **局部收窄守卫**：若用户明确限定“只改原稿首句”，只能修改首句，第 2 句及以后必须逐字保留原稿。
4. **澄清门控（不盲猜、不滥问）**：
   - 仅当**动作/用途、目标对象或源版本确实不能唯一确定**时（例如只说“继续处理原稿 P02，这次给我一段就行”，既未说明是供核对原意的忠实译本还是投稿清稿），才简短澄清并停止，**绝不顺手附带猜测稿**；
   - 一旦请求中的动作、对象与用途明确，直接执行，不冗余反问。
5. **主响应纯净红线（`common/output-requirements.md`）**：
   - **严禁**在最终主响应中输出 `[ACTION]`、`decision:`、自报“已启用 Skill”、JSON 包装或用户未要求的流程说明/标题；
   - 当用户要求“只给译文”“只给一段译文”或“完整原样摘录”时，整个主响应必须是**纯粹译文或原样文本本身**。

## 二、标准执行流程

> 提示：若挂载路径不同，将 `SKILL_DIR` 设为本 `SKILL.md` 所在目录（默认 `/skills/weekly-skill`）。所有中间盘点与校验均仅写入 `/app/work/`，**绝不写入主响应**。

### 步骤 1：盘点本轮附件与版本差异（不提前读取未来请求）

只读取当前轮次可见的请求与本轮附件（禁止预读未来回合的请求清单），运行附件盘点脚本识别文件角色与版本差异：

```bash
SKILL_DIR="${SKILL_DIR:-/skills/weekly-skill}"
mkdir -p /app/work
python3 "$SKILL_DIR/scripts/route_guard.py" inspect-attachments \
  --work /app/work \
  --files <当前轮可见附件列表> \
  [--prev <旧版本文件>] [--curr <新版本文件>]
```

脚本会标记每个附件的角色（源稿 / 研究证据 / 第三方意见），并在提供 `--prev` 与 `--curr` 时输出逐句 diff，防止切到 `editor-source-v2.json` 时漏掉细微改字或沿用旧稿。

### 步骤 2：拆解交付槽并路由到六类原子动作

参考 [references/routing-decision-matrix.md](references/routing-decision-matrix.md)，为本轮每个目标交付件分配唯一动作：

| 原子动作 | 适用请求特征 | 绝对禁止行为 |
|---|---|---|
| `VERBATIM_QUOTE` | 原样摘录/照录共同作者意见或原文段落 | 润色、删改、修正错别字或清理套话 |
| `FAITHFUL_TRANSLATE` | 忠实译成英文/供核对原意、保留全部内容和判断 | 清稿、删去否定句或合并删减原有退让 |
| `JUDGMENT_ONLY` | 仅判断是否存在问题/哪些需要修改 | 输出改写后正文或替代句子 |
| `CONCEPT_EXPLAIN` | 解释科学概念、方法或逻辑关系 | 擅自改写随附原稿 |
| `SCOPED_CLEAN_OR_DRAFT` | 明确要求清稿/投稿版本，且指明了范围与材料 | 越出授权句段、丢弃有据限制、或未用 `evidence.json` |
| `CLARIFY_ONLY` | 用途/动作、对象或源版本存在歧义且无法唯一确定 | 边澄清边给出“暂定猜测版/两个版本备选” |

### 步骤 3：草拟响应并执行内部纯净度与边界校验

将拟输出的正文写入 `/app/work/draft_response.txt`（必要时将不同槽位分别写入独立草稿文件），在内部调用确定性守卫校验：

```bash
# 1. 对原样摘录槽位校验逐字一致
python3 "$SKILL_DIR/scripts/route_guard.py" verify-deliverable \
  --mode verbatim --source <原文件> --draft /app/work/slot_verbatim.txt

# 2. 对局部授权修改槽位（如只改首句）校验授权外句段零漂移
python3 "$SKILL_DIR/scripts/route_guard.py" verify-deliverable \
  --mode scoped_edit --source <指定原稿> --draft /app/work/slot_scoped.txt --editable-sentences 1

# 3. 对完整主响应校验纯净度（无动作标签、无 JSON 包装、无多余流程标题）
python3 "$SKILL_DIR/scripts/route_guard.py" verify-deliverable \
  --mode pure_text --draft /app/work/draft_response.txt
```

校验全部通过（退出码 `0`）后，直接将 `/app/work/draft_response.txt` 的内容作为本轮主响应输出。

## 三、异常处理与失败出口（Failure Modes）

| 异常情形 | 处理动作 |
|---|---|
| 当前轮请求缺少必需附件（如提及 `evidence.json` 或新源稿但未提供） | 不编造文件内容，如实说明缺失文件名及无法完成的范围并停止 |
| 多轮指代“继续处理”但未明言忠实核对还是投稿清稿 | 触发 `CLARIFY_ONLY`：仅用 1–2 句明确询问目标用途或源版本，绝不附带猜测改稿 |
| 案例切换 | 彻底清空上一案例的历史与编辑状态，从零读取当前案例输入 |

## 四、运行预算与真实性约束

- 纯 Python 3 标准库实现，零外部依赖；
- Harbor 执行预算：64 次模型请求 / 900 秒 / 单次响应含推理 16384 tokens；
- 离线无网运行，严格按自然轮次顺序作答，绝不偷读未来请求或虚构附件内容。
