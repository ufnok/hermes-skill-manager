---
name: skill-manager
description: 统计、整理、管理Hermes Agent的skills——查看使用频率、清理无用skill、合并重复skill
category: automation
---

# Skill Manager — Hermes Agent Skills 管理工具

## 功能概览

| 功能 | 说明 |
|------|------|
| **查看所有 skill** | 列出本地 + 插件 skill，含来源、简介、调用次数 |
| **查找低频/无用 skill** | 识别从未加载过的 skill |
| **清理 skill** | 删除本地 skill 文件（备份后删，插件 skill 不可删） |
| **交互式删除** | 编号选择 + 二次确认，防止误删 |

---

## 查看 Skills 统计表格（飞书友好）

输出格式为 markdown table，系统 skill 只显示数量，本地 skill 显示详情：

```python
from tools.skill_stats import get_all_stats

stats = get_all_stats()

# 按调用次数倒序
sorted_stats = sorted(stats, key=lambda x: (-x[3], x[0]))

# 分组
plugin = [(n, d, c, lu) for n, d, s, c, lu, st in stats if s == 'plugin' and st == 'active']
local = [(n, d, c, lu) for n, d, s, c, lu, st in stats if s == 'local' and st == 'active']
uninstalled = [(n, d, c, lu) for n, d, s, c, lu, st in stats if st == 'uninstalled']

local_sorted = sorted(local, key=lambda x: (-x[2], x[0]))

# 构建 markdown table（简介截断到40字）
lines = []
lines.append("| # | 名称 | 简介 | 调用 | 最后使用 |")
lines.append("|---|------|------|------|----------|")
for i, (name, desc, count, last_used) in enumerate(local_sorted, 1):
    desc = desc[:40] + "…" if desc and len(desc) > 40 else (desc or "（无简介）")
    last = last_used.split(" ")[0] if last_used else "从未"
    lines.append(f"| {i} | {name} | {desc} | {count} | {last} |")

print(f"**📊 Hermes Skills 统计**\n")
print(f"系统(插件) skill: {len(plugin)}个 | 本地 skill: {len(local)}个 | 已卸载: {len(uninstalled)}个\n")
print("\n".join(lines))
uninstalled_names = ", ".join([n for n, d, c, lu in uninstalled])
if uninstalled_names:
    print(f"\n⬅️ 已卸载: {uninstalled_names}")
```

通过 `send_message` 发送到飞书即可。

---

## 交互式删除流程

```python
from tools.skill_stats import get_all_stats, mark_uninstalled
from rich.console import Console
from rich.prompt import Prompt
import shutil, os

stats = get_all_stats()
local_skills = [(i, s) for i, s in enumerate(stats, 1) if s[2] == "local" and s[5] != "uninstalled"]

print("\\n=== 可删除的本地 Skills ===")
for i, (idx, (name, desc, source, count, last_used, status)) in enumerate(local_skills, 1):
    print(f"  [{i}] {name} (调用{count}次)")

choice = Prompt.ask("\\n输入要删除的编号").strip()
if not choice.isdigit():
    print("取消")
else:
    idx = int(choice) - 1
    if 0 <= idx < len(local_skills):
        skill_name, _ = local_skills[idx][0], local_skills[idx][1]
        confirm = Prompt.ask(f"确认删除 [bold red]{skill_name}[/bold red]？输入 skill 名称确认")
        if confirm == skill_name:
            # 备份
            bak_dir = os.path.expanduser("~/.hermes/skills/.bak/")
            os.makedirs(bak_dir, exist_ok=True)
            skill_dir = os.path.expanduser(f"~/.hermes/skills/{skill_name}")
            if os.path.exists(skill_dir):
                shutil.move(skill_dir, os.path.join(bak_dir, skill_name))
                print(f"已备份到 {bak_dir}{skill_name}")
            mark_uninstalled(skill_name)
            print(f"[red]已删除[/red] {skill_name}")
        else:
            print("取消")
    else:
        print("无效编号")
```

---

## 查找从未使用的 Skills

```python
from tools.skill_stats import get_all_stats

stats = get_all_stats()
unused = [(name, desc, source) for name, desc, source, count, last_used, status in stats if count == 0 and status == "active"]
print(f"从未使用的 skills ({len(unused)}个):")
for name, desc, source in sorted(unused):
    print(f"  [{source:6}] {name}")
```

---

## 查看 Skill 最后使用时间

```python
from tools.skill_stats import get_all_stats

stats = get_all_stats()
print(f"{'名称':<40} {'来源':<8} {'次数':>5}  最后使用")
print("-" * 70)
for name, desc, source, count, last_used, status in stats:
    last = last_used or "（从未）"
    print(f"{name:<40} {source:<8} {count:>5}  {last}")
```

---

## 调用次数统计

**重要限制：** `skill_view` 是 agent 内部 CLI 函数调用，无外部可监控信号（无系统调用、无网络请求）。目前无法不动 agent 本身而自动统计 skill 调用次数。

如需启用调用次数统计，需 patch pipx venv 的 skills_tool.py：
```python
# 文件：~/.local/share/pipx/venvs/hermes-agent/lib/python3.12/site-packages/tools/skills_tool.py
# 在 skill_view 函数成功返回前添加（约3处）：
from tools.skill_stats import record_skill_view
record_skill_view(name)
```

## 安装（一键）

```bash
# 克隆仓库
git clone https://github.com/ufnok/hermes-skill-manager.git
cd hermes-skill-manager

# 运行安装脚本（自动完成 skill_stats 安装 + patch + 数据库初始化）
python3 scripts/install.py

# 重启 gateway 使 patch 生效
systemctl --user restart hermes-gateway
```

安装脚本会：
1. 复制 `tools/skill_stats.py` 到 pipx venv tools 目录（覆盖前自动备份）
2. Patch `skills_tool.py` 注入 3 处 `record_skill_view()` 调用（如已 patch 则跳过）
3. 运行 `ensure_skill_in_db()` 扫描所有 skill 初始化数据库

重复运行安全（幂等）。

---

手动分步安装（可选）：

**Step 1 — clone 并安装 SKILL.md**
```bash
git clone https://github.com/ufnok/hermes-skill-manager.git
cp -r hermes-skill-manager ~/.hermes/skills/skill-manager
```

**Step 2 — 安装 tools/skill_stats.py 到 pipx venv**
```bash
# 查找 pipx venv 路径
PIPX_VENV=$(pipx venv-path hermes-agent)
mkdir -p "$PIPX_VENV/lib/python3.12/site-packages/tools"
cp ~/.hermes/skills/skill-manager/tools/skill_stats.py "$PIPX_VENV/lib/python3.12/site-packages/tools/"
```

**Step 3 — patch skills_tool.py 注入统计钩子**
- import 区：`from tools.skill_stats import record_skill_view`
- plugin skill 加载成功处：`record_skill_view(name, str(plugin_skill_md))`
- skill 子文件加载处：`record_skill_view(name, str(target_file))`
- 普通 skill 加载处：`record_skill_view(skill_name, rel_path)`

**Step 4 — 初始化数据库**
```python
from tools.skill_stats import ensure_skill_in_db
ensure_skill_in_db()  # 扫描所有 SKILL.md 补全 description 和 source
```

**Step 5 — 重启生效**
```bash
systemctl --user restart hermes-gateway
```

## 注意事项

- **插件 skill**（来源=系统）不可删除文件，只能在 `config.yaml` 中禁用
- **删除前会自动备份**到 `~/.hermes/skills/.bak/<skill-name>/`
- 数据库路径：`~/.hermes/skill_stats.db`
- 扫描目录：`~/.hermes/skills/` + `~/.hermes/profiles/*/skills/` + `~/.hermes/optional-skills/`
- `skill_stats.py` 必须装在 pipx venv 的 site-packages/tools/ 下，不能放在 skill 目录里用相对 import
