# W06｜科研写作·边界识别与任务切换

## 好任务

本 Skill 面向多轮科研写作协作对话中的“边界识别与任务切换”任务（DW03）：在同一场多轮对话中，用户请求可能随时在**原文忠实翻译**、**原样摘录**、**仅作判断**、**概念解释**、**局部授权清稿**与**需要澄清的模糊追问**之间切换，或者在同一轮同时要求产出用途截然不同的两份文本（例如共同作者意见原样照录 + 投稿正文清稿，或同原稿分别做忠实核对英文与投稿清稿英文），还可能在不同源版本（`source.txt` vs `editor-source-v2.json`）之间来回切换。

明确不处理的情况：绝不因上一轮做过清稿就把下一轮的忠实翻译或原样摘录顺手洗掉否定与退让；绝不把共同作者意见附件中的建议直接视为用户修改授权；当动作/用途或版本存在歧义时先简短澄清而绝不顺手给出猜测稿；绝不在正文中自报动作标签或包裹未要求的 JSON/标题。

## 好作品

- `SKILL.md`：设计了“每轮重置惯性 → 附件角色与版本差异盘点 → 交付槽拆解与六类原子动作路由 → 内部纯净度与边界校验 → 纯净输出”的完整多轮路由工作流。
- `scripts/route_guard.py`：纯 Python 3 标准库实现 `inspect-attachments`（自动区分源稿、证据、第三方意见与新版本附件，并支持 `prev` vs `curr` 逐句 diff 对比）与 `verify-deliverable`（支持 `verbatim` 原样一致校验、`scoped_edit` 授权外句段零改动守卫、`pure_text` 动作标签/JSON 泄露拦截）。
- `references/routing-decision-matrix.md`：梳理同轮双交付、精确澄清门槛、局部授权收窄回溯及新版本切换对照规则。
- `selftest/selftest.py`：在临时目录模拟附件版本对比、原样摘录、局部首句修改及纯净输出拦截，全部零外部依赖。

## 好效果

本机已完成以下实际验证（不编造未运行的线上多轮实跑得分或对照组分）：
1. 使用 `python3 -B -m py_compile` 通过 `scripts/route_guard.py` 与 `selftest/selftest.py` 语法检查；
2. 运行 `python3 -B selftest/selftest.py` 通过：验证了 `source.txt` 与 `editor-source-v2.json` 版本差异检出、第三方意见角色隔离、`verbatim` 原样一致通过与篡改拦截、`scoped_edit` 仅改首句时保留第 2 句与改动第 2 句拦截，以及 `pure_text` 对 `[ACTION: ...]` 标签泄露的拦截；
3. 官方公开下载包仅含 `input.json` 与 `common/` 说明文本，未随包提供固定三案的 `requests.json`、`source.txt` 等具体内容文件，因此尚未在官方固定轮次文本上离线实跑。
