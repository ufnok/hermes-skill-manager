---
name: skill-manager
description: 统计、整理、管理Hermes Agent的84个skills——查看使用频率、清理无用skill、合并重复skill
category: automation
---

# Skill Manager — Hermes Agent Skills 管理工具

## 功能概览

1. **查看所有 skill** — 列出本地 + 插件 skill，含来源、文件路径、使用次数
2. **使用统计** — 从 state.db 读取 skill_view 调用次数，按频率排序
3. **查找低频/无用 skill** — 识别从未加载过的 skill
4. **清理 skill** — 删除本地 skill 文件
5. **重复检测** — 发现功能重叠的 skill

## 查看所有 Skills（含统计）

```bash
python3 << 'EOF'
import sqlite3, json, os, re

SKILLS_DIR = os.path.expanduser("~/.hermes/skills/")
DB_PATH = os.path.expanduser("~/.hermes/state.db")

# 获取本地 skills
local_skills = {}
if os.path.exists(SKILLS_DIR):
    for f in os.listdir(SKILLS_DIR):
        if f.endswith(".md"):
            local_skills[f[:-3]] = os.path.join(SKILLS_DIR, f)

# 从数据库读取使用统计
conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()
cursor.execute("""
  SELECT tool_calls, timestamp 
  FROM messages 
  WHERE tool_calls LIKE '%skill_view%' 
  ORDER BY timestamp DESC
""")
usage = {}
for row in cursor.fetchall():
    try:
        calls = json.loads(row[0])
        for call in calls:
            fn = call.get("function", {})
            if fn.get("name") == "skill_view":
                args = fn.get("arguments", "{}")
                m = re.search(r'"name"\s*:\s*"([^"]+)"', args)
                if m:
                    name = m.group(1)
                    usage[name] = usage.get(name, 0) + 1
    except: pass
conn.close()

# 输出
print(f"{'名称':<45} {'调用次数':>8} {'来源':>10}")
print("-" * 70)
all_names = sorted(set(list(local_skills.keys()) + list(usage.keys())))
for name in all_names:
    count = usage.get(name, 0)
    source = "local" if name in local_skills else "plugin"
    print(f"{name:<45} {count:>8} {source:>10}")

print(f"\n本地: {len(local_skills)} | 统计到: {len(usage)} | 总skill数: ~84")
EOF
```

## 查找从未使用的 Skills

```bash
python3 << 'EOF'
import sqlite3, json, re

DB_PATH = os.path.expanduser("~/.hermes/state.db")

known = [
    "dogfood","douyin-creator-tools-setup","hermes-cron-manual-edit","claude-code","codex",
    "hermes-agent","opencode","architecture-diagram","ascii-art","ascii-video","excalidraw",
    "ideation","manim-video","p5js","popular-web-designs","remotion-guide","remotion-subtitle-sync",
    "remotion-video-production","songwriting-and-ai-music","jupyter-live-kernel","webhook-subscriptions",
    "himalaya","minecraft-modpack-server","pokemon-player","codebase-inspection","github-auth",
    "github-code-review","github-issues","github-pr-workflow","github-repo-management","find-nearby",
    "mcporter","native-mcp","gif-search","heartmula","songsee","youtube-content",
    "audiocraft-audio-generation","axolotl","clip","dspy","evaluating-llms-harness",
    "fine-tuning-with-trl","gguf-quantization","grpo-rl-training","guidance","huggingface-hub",
    "llama-cpp","modal-serverless-gpu","obliteratus","outlines","peft-fine-tuning",
    "pytorch-fsdp","segment-anything-model","serving-llms-vllm","stable-diffusion-image-generation",
    "unsloth","weights-and-biases","whisper","obsidian","feishu-rich-preview-send",
    "feishu-send-image","xinmeiti-feishu-send","google-workspace","linear","nano-pdf",
    "notion","ocr-and-documents","powerpoint","godmode","arxiv","blogwatcher",
    "llm-wiki","polymarket","research-paper-writing","openhue","xinmeiti-daily-article-workflow",
    "xitter","plan","requesting-code-review","subagent-driven-development","systematic-debugging",
    "test-driven-development","writing-plans"
]

conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()
cursor.execute("SELECT tool_calls FROM messages WHERE tool_calls LIKE '%skill_view%'")
used = set()
for row in cursor.fetchall():
    try:
        calls = json.loads(row[0])
        for call in calls:
            fn = call.get("function", {})
            if fn.get("name") == "skill_view":
                args = fn.get("arguments", "{}")
                m = re.search(r'"name"\s*:\s*"([^"]+)"', args)
                if m:
                    used.add(m.group(1))
    except: pass
conn.close()

unused = [s for s in known if s not in used]
print(f"从未加载过的 skills ({len(unused)}个):")
for s in unused:
    print(f"  - {s}")
EOF
```

## 查看 Skill 最后使用时间

```bash
python3 << 'EOF'
import sqlite3, json, re
from datetime import datetime

DB_PATH = os.path.expanduser("~/.hermes/state.db")
conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()
cursor.execute("""
  SELECT tool_calls, timestamp 
  FROM messages 
  WHERE tool_calls LIKE '%skill_view%' 
  ORDER BY timestamp DESC
  LIMIT 200
""")
records = {}
for row in cursor.fetchall():
    try:
        calls = json.loads(row[0])
        for call in calls:
            fn = call.get("function", {})
            if fn.get("name") == "skill_view":
                args = fn.get("arguments", "{}")
                m = re.search(r'"name"\s*:\s*"([^"]+)"', args)
                if m and m.group(1) not in records:
                    records[m.group(1)] = datetime.fromtimestamp(row[1]).strftime("%Y-%m-%d %H:%M")
    except: pass
conn.close()

for name, dt in sorted(records.items(), key=lambda x: x[1], reverse=True):
    print(f"{dt}  {name}")
EOF
```

## 删除本地 Skill（先备份再删）

```bash
# 1. 检查 skill 是否为本地文件
ls ~/.hermes/skills/<skill-name>.md

# 2. 备份
cp ~/.hermes/skills/<skill-name>.md ~/.hermes/skills/<skill-name>.md.bak

# 3. 删除
rm ~/.hermes/skills/<skill-name>.md

# 4. 确认
echo "已删除并备份"
```

## 发现重复/相似 Skills

以下 skill 功能可能重叠，建议定期检查：

| 组合 | 说明 |
|------|------|
| `remotion-guide` vs `remotion-video-production` | 视频制作 |
| `github-pr-workflow` vs `github-code-review` | GitHub PR流程 |
| `huggingface-hub` vs `github-repo-management` | 模型/代码托管 |
| `xinmeiti-feishu-send` vs `feishu-rich-preview-send` | 飞书发送 |

## 注意事项

- 插件提供的 skill 无法删除文件，只能忽略
- 删除前务必先备份
- state.db 只记录显式 `skill_view` 调用，自动加载的 skill 不计入
