# Hermes Skill Manager

Hermes Agent 的 **Skill 管理工具** — 统计、整理、清理 skills。

## 解决什么问题

Hermes Agent 会创建 skills，但缺少管理能力：

- **不知道有哪些 skill** — 每次需要时记不住名字
- **不知道哪些有用** — 无法判断该加载哪个
- **低频 skill 没人用** — 占用列表空间但不产生价值
- **skill 路径混乱** — 本地 skill 和插件 skill 混在一起
- **无法追踪使用情况** — 不知道每个 skill 被用过几次

## 核心功能

| 功能 | 说明 |
|------|------|
| **Skills 统计表** | 名称 + 简介 + 来源 + 调用次数，Rich 表格呈现 |
| **自动记录调用** | skill_view 被调用时自动 +1，写入独立数据库 |
| **来源标识** | 区分 ⚙ 系统(插件) 和 📁 本地(用户) |
| **交互式删除** | 编号选择 + 输入名称二次确认，防误删 |
| **软删除** | 删除后标记 `status=uninstalled`，记录保留 |

## 安装

```bash
# 克隆仓库
git clone https://github.com/ufnok/hermes-skill-manager.git
cd hermes-skill-manager

# 一键安装（自动完成 skill_stats 安装 + patch + 数据库初始化）
python3 scripts/install.py

# 重启 hermes-agent 使 patch 生效
systemctl --user restart hermes-gateway
```

安装脚本会：
1. 复制 `tools/skill_stats.py` 到 pipx venv tools 目录（覆盖前自动备份）
2. Patch `skills_tool.py` 注入 3 处 `record_skill_view()` 调用（如已 patch 则跳过）
3. 运行 `ensure_skill_in_db()` 扫描所有 skill 初始化数据库

重复运行安全（幂等）。

## 使用

加载 skill：
```
/skill skill-manager
```

### 查看统计表格

每次加载 skill 时自动输出 markdown 格式统计表，也可手动运行：

```python
from tools.skill_stats import get_all_stats

stats = get_all_stats()
sorted_stats = sorted(stats, key=lambda x: (-x[3], x[0]))

# 分组输出
plugin = [(n,d,c,lu) for n,d,s,c,lu,st in stats if s=='plugin' and st=='active']
local = [(n,d,c,lu) for n,d,s,c,lu,st in stats if s=='local' and st=='active']
uninstalled = [(n,d,c,lu) for n,d,s,c,lu,st in stats if st=='uninstalled']

local_sorted = sorted(local, key=lambda x: (-x[2], x[0]))

lines = []
lines.append("| # | 名称 | 简介 | 调用 | 最后使用 |")
lines.append("|---|------|------|------|----------|")
for i, (name, desc, count, last_used) in enumerate(local_sorted, 1):
    desc = (desc or "（无简介）")[:40]
    last = (last_used or "从未").split(" ")[0]
    lines.append(f"| {i} | {name} | {desc} | {count} | {last} |")

print(f"系统 skill: {len(plugin)}个 | 本地 skill: {len(local)}个 | 已卸载: {len(uninstalled)}个\n")
print("\n".join(lines))
```

通过 `send_message` 发送到飞书即可。

### 交互式删除

```
/skill skill-manager
# 按编号选择要删除的 skill
# 输入 skill 名称二次确认
# 自动备份到 ~/.hermes/skills/.bak/<skill-name>/
```

## 技术实现

### 数据库

独立数据库 `~/.hermes/skill_stats.db`，表结构：

```sql
CREATE TABLE skills (
    name TEXT PRIMARY KEY,
    description TEXT DEFAULT '',
    source TEXT DEFAULT 'local',   -- 'local' 或 'plugin'
    call_count INTEGER DEFAULT 0,
    last_used TEXT DEFAULT '',
    status TEXT DEFAULT 'active',  -- 'active' 或 'uninstalled'
    skill_path TEXT DEFAULT ''
);
```

### skill_view Patch

在 `hermes_agent/tools/skills_tool.py` 的三处成功返回前注入 `record_skill_view()`：

1. **插件 skill** (`namespace:name` 格式) 加载成功时
2. **skill 内文件** (`skill_view(name, file_path)`) 加载成功时
3. **普通 skill** 加载成功时

每次调用 `call_count++`，`last_used` 更新为当前时间。

### 扫描范围

- `~/.hermes/skills/` — 用户本地 skills
- `~/.hermes/profiles/*/skills/` — 各 profile 的 skills
- `~/.hermes/optional-skills/` — 系统可选 skills

### 删除逻辑

1. 插件 skill → 显示 `[系统-不可删]`，禁止删除
2. 本地 skill → 显示 `[编号] 删除`
3. 删除前要求输入 skill 名称二次确认
4. 删除时备份到 `~/.hermes/skills/.bak/<skill-name>/`
5. 数据库标记 `status='uninstalled'`，不删除记录

## 注意事项

- **插件 skill**（来源=系统）不可删除文件，只能在 `config.yaml` 中禁用
- **删除前会自动备份**，恢复时从 `.bak/` 移回即可
- 统计数据来自 `skill_view` 调用，agent 自动加载的 skill 不计入（与旧版 `state.db` 不同）

## 更新日志

- **v0.3.0** — 一键安装脚本 `scripts/install.py`，自动完成 skill_stats 安装 + skills_tool.py patch + 数据库初始化，重复运行安全
- **v0.2.0** — 独立 `skill_stats.db`，patch skill_view 自动记录调用，交互式删除 + 二次确认
- **v0.1.0** — 初始版本，基于 `state.db` 正则匹配统计
