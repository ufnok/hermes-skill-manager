# Hermes Skill Manager

Hermes Agent 的 **Skill 管理工具** — 统计、整理、清理 skills。

## 解决什么问题

Hermes Agent 内置  skills，用户逐渐积累后遇到以下问题：

- **不知道有哪些 skill** — 每次需要时记不住名字
- **不知道哪些有用** — 无法判断该加载哪个
- **低频 skill 没人用** — 占用列表空间但不产生价值
- **skill 路径混乱** — 本地 skill 和插件 skill 混在一起
- **发布后无法追踪** — 不知道每个 skill 被用过几次

## 核心功能

| 功能 | 说明 |
|------|------|
| 列出所有 skills | 含来源（local/plugin）、文件路径 |
| 使用频率统计 | 从 state.db 读取 skill_view 调用次数 |
| 查找低频 skill | 识别从未加载过的 skill |
| 查看最后使用时间 | 按时间排序，清理长期未用的 |
| 删除本地 skill | 备份后删除，避免误删 |
| 发现重复 skill | 整理功能重叠的 skill 组合 |

## 快速使用

加载 skill：
```
/skill hermes-skill-manager
```

查看所有 skills（含调用次数）：
```bash
python3 << 'EOF'
# 见 SKILL.md 中"查看所有 Skills（含统计）"脚本
EOF
```

查找从未用过的 skills：
```bash
python3 << 'EOF'
# 见 SKILL.md 中"查找从未使用的 Skills"脚本
EOF
```

## 本地 skill vs 插件 skill

- **本地 skill**：存储在 `~/.hermes/skills/` 或 `~/.hermes/profiles/*/skills/`，可以直接删除文件
- **插件 skill**：Hermes 内置，无法删除文件，只能在 config.yaml 中禁用

## 典型工作流

### 1. 定期清理（每月一次）
1. 运行"查找从未使用的 Skills"
2. 确认列表 → 确认无误后删除本地文件
3. 重启 hermes-agent

### 2. 选择加载哪个 skill
1. 运行"查看所有 Skills（含统计）"
2. 按调用次数排序
3. 选择高频 skill 优先熟悉使用

### 3. 合并重复 skill
1. 运行"发现重复/相似 Skills"查看重叠列表
2. 决定保留哪个
3. 将被删 skill 的内容合并到保留的 skill
4. 删除被删 skill 文件

## 注意事项

- 删除前**务必先备份**
- state.db 只记录显式 `skill_view` 调用，agent 自动加载的 skill 不计入
- 插件 skill 无法删除文件，只能通过配置禁用
