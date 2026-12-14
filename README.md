# W06｜边界识别与任务切换（DW03）

面向多轮科研写作协作与任务切换的边界识别 Skill，按交付槽独立判定六类原子动作（原样摘录、忠实翻译、仅作判断、概念解释、局部授权清稿、按需澄清），严格隔离版本与授权范围并保障主响应纯净。

## 目录结构

- `SKILL.md`：Skill 主入口与多轮路由/边界守卫规范
- `scripts/route_guard.py`：纯 Python 3 标准库 CLI（`inspect-attachments`、`verify-deliverable`）
- `references/routing-decision-matrix.md`：复合交付槽、澄清门槛与版本切换矩阵
- `selftest/selftest.py`：临时目录离线自测脚本
- `SUBMISSION.md` / `GITHUB_URL.txt`：参赛说明与公开仓库索引
