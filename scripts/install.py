#!/usr/bin/env python3
"""
skill-manager 安装脚本
自动完成 skill_stats 模块安装 + skills_tool.py patch + 数据库初始化

用法:
    python3 scripts/install.py
"""
import os
import sys
import shutil
import re
from pathlib import Path

SKILL_MANAGER_DIR = Path(__file__).parent.parent
TOOLS_SRC = SKILL_MANAGER_DIR / "tools" / "skill_stats.py"
SCRIPT_DIR = Path(__file__).parent

def get_pipx_venv_path():
    """查找当前 Python 对应的 pipx venv 路径"""
    # 尝试从 sys.executable 推断
    venv_path = Path(os.__file__).parent.parent.parent  # .../lib/python3.12/site-packages
    site_packages = venv_path
    tools_dir = site_packages / "tools"
    return tools_dir

def get_pipx_venv_tools_dir():
    """获取 pipx venv 的 site-packages tools 目录"""
    # 方式1: 从 sys.executable 追溯
    python_path = Path(sys.executable)
    venv_root = python_path.parent.parent  # .../lib/python3.12
    site_packages = venv_root / "lib" / f"python{python_path.parts[-3].replace('python', '')}" / "site-packages"
    
    # 方式2: 尝试 pipx show
    import subprocess
    try:
        result = subprocess.run(
            ["pipx", "venv-path", "hermes-agent"],
            capture_output=True, text=True, timeout=10
        )
        if result.returncode == 0:
            venv_path = Path(result.stdout.strip())
            site_packages = venv_path / "lib" / f"python{venv_path.parts[-1].replace('python', '')}" / "site-packages"
            tools_dir = site_packages / "tools"
            if tools_dir.exists():
                return tools_dir
    except Exception:
        pass
    
    return None

def find_tools_dir():
    """尝试多种方式找到 pipx venv tools 目录"""
    # 方式1: pipx venv-path
    import subprocess
    try:
        result = subprocess.run(
            ["pipx", "venv-path", "hermes-agent"],
            capture_output=True, text=True, timeout=10
        )
        if result.returncode == 0:
            venv_path = Path(result.stdout.strip())
            # venv_path = ~/.local/share/pipx/venvs/hermes-agent
            tools_dir = venv_path / "lib" / "python3.12" / "site-packages" / "tools"
            if tools_dir.exists():
                return tools_dir
    except Exception as e:
        print(f"  [尝试1失败] {e}")
    
    # 方式2: 从 sys.executable 推断
    python_path = Path(sys.executable)
    for parent in python_path.parents:
        if parent.name.startswith("lib/python"):
            site_packages = parent
            tools_dir = site_packages / "tools"
            if tools_dir.exists() and (tools_dir / "skills_tool.py").exists():
                return tools_dir
    
    # 方式3: 搜索常见路径
    home = Path.home()
    common_paths = [
        home / ".local" / "share" / "pipx" / "venvs" / "hermes-agent" / "lib" / "python3.12" / "site-packages" / "tools",
    ]
    for p in common_paths:
        if p.exists() and (p / "skills_tool.py").exists():
            return p
    
    return None

def step1_copy_skill_stats(tools_dir):
    """步骤1: 复制 skill_stats.py 到 pipx venv tools 目录"""
    if not TOOLS_SRC.exists():
        print(f"❌ 错误: 找不到 {TOOLS_SRC}")
        return False
    
    dest = tools_dir / "skill_stats.py"
    
    # 备份旧文件
    if dest.exists():
        bak = tools_dir / "skill_stats.py.bak"
        shutil.copy2(dest, bak)
        print(f"  [已备份旧文件到] {bak}")
    
    shutil.copy2(TOOLS_SRC, dest)
    print(f"  [已复制] {TOOLS_SRC} → {dest}")
    return True

def step2_patch_skills_tool(tools_dir):
    """步骤2: Patch skills_tool.py 注入 record_skill_view 调用"""
    skills_tool = tools_dir / "skills_tool.py"
    if not skills_tool.exists():
        print(f"❌ 错误: 找不到 {skills_tool}")
        return False
    
    content = skills_tool.read_text(encoding="utf-8")
    original = content
    
    # 检查是否已 patch
    if "from tools.skill_stats import record_skill_view" in content:
        print("  [SKIP] import 已存在，跳过")
    else:
        # 注入 import（在 "from tools.registry import registry, tool_error" 之后）
        content = content.replace(
            "from tools.registry import registry, tool_error",
            "from tools.registry import registry, tool_error\nfrom tools.skill_stats import record_skill_view"
        )
        print("  [已注入] from tools.skill_stats import record_skill_view")
    
    # Patch 点1: plugin skill 返回前 (约 line 860)
    # 特征: record_skill_view 后面跟着 return _serve_plugin_skill
    if "record_skill_view(name, str(plugin_skill_md))" not in content:
        content = content.replace(
            "                record_skill_view(name, str(plugin_skill_md))\n                return _serve_plugin_skill(plugin_skill_md, namespace, bare)",
            "                record_skill_view(name, str(plugin_skill_md))\n                return _serve_plugin_skill(plugin_skill_md, namespace, bare)"
        )
        # 用更宽的上下文找
        pattern1 = r'(return _serve_plugin_skill\(plugin_skill_md, namespace, bare\))'
        replacement1 = r'record_skill_view(name, str(plugin_skill_md))\n                \1'
        new_content = re.sub(pattern1, replacement1, content)
        if new_content != content:
            content = new_content
            print("  [已Patch] 插件 skill 记录点 (return _serve_plugin_skill 之前)")
        else:
            print("  [跳过] 插件 skill 记录点 (未找到合适位置)")
    else:
        print("  [SKIP] 插件 skill 记录点已存在")
    
    # Patch 点2: 子文件 skill_view 返回前 (约 line 1104)
    if "record_skill_view(name, str(target_file))" not in content:
        pattern2 = r'(return json\.dumps\(\s*\{[^}]*"success": True,)'
        replacement2 = r'record_skill_view(name, str(target_file))\n            \1'
        new_content = re.sub(pattern2, replacement2, content)
        if new_content != content:
            content = new_content
            print("  [已Patch] 子文件 skill 记录点 (return json.dumps 之前)")
        else:
            print("  [跳过] 子文件 skill 记录点 (未找到合适位置)")
    else:
        print("  [SKIP] 子文件 skill 记录点已存在")
    
    # Patch 点3: 普通 skill 返回前 (约 line 1315)
    if "record_skill_view(skill_name, rel_path)" not in content:
        pattern3 = r'(return json\.dumps\(result, ensure_ascii=False\))'
        replacement3 = r'record_skill_view(skill_name, rel_path)\n        \1'
        new_content = re.sub(pattern3, replacement3, content)
        if new_content != content:
            content = new_content
            print("  [已Patch] 普通 skill 记录点 (return json.dumps result 之前)")
        else:
            print("  [跳过] 普通 skill 记录点 (未找到合适位置)")
    else:
        print("  [SKIP] 普通 skill 记录点已存在")
    
    if content != original:
        skills_tool.write_text(content, encoding="utf-8")
        print(f"  [已保存] {skills_tool}")
    
    return True

def step3_init_db(tools_dir):
    """步骤3: 初始化数据库"""
    sys.path.insert(0, str(tools_dir))
    try:
        from tools.skill_stats import ensure_skill_in_db
        count = ensure_skill_in_db()
        print(f"  [已初始化] {count} skills 入库")
        return True
    except Exception as e:
        print(f"  [错误] 数据库初始化失败: {e}")
        return False

def step4_restart_gateway():
    """步骤4: 提示重启 hermes-gateway"""
    print()
    print("=" * 50)
    print("✅ 安装完成！")
    print()
    print("建议重启 hermes-gateway 使 patch 生效:")
    print("    systemctl --user restart hermes-gateway")
    print()
    print("或手动加载 skill-manager 测试:")
    print("    /skill skill-manager")
    print("=" * 50)

def main():
    print("🔧 skill-manager 安装脚本")
    print()
    
    # 1. 找 tools 目录
    tools_dir = find_tools_dir()
    if tools_dir is None:
        print("❌ 无法找到 pipx venv tools 目录")
        print("   请确认 hermes-agent 已通过 pipx 安装")
        sys.exit(1)
    print(f"📁 pipx venv tools: {tools_dir}")
    
    # 2. 复制 skill_stats.py
    print()
    print("📦 步骤1: 安装 skill_stats.py")
    if not step1_copy_skill_stats(tools_dir):
        sys.exit(1)
    
    # 3. Patch skills_tool.py
    print()
    print("🔧 步骤2: Patch skills_tool.py")
    if not step2_patch_skills_tool(tools_dir):
        sys.exit(1)
    
    # 4. 初始化数据库
    print()
    print("🗄️  步骤3: 初始化数据库")
    step3_init_db(tools_dir)
    
    # 5. 完成
    step4_restart_gateway()

if __name__ == "__main__":
    main()
