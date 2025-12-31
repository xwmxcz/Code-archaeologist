#!/usr/bin/env python
"""
快速入门示例
功能描述: 演示如何使用代码考古学家API
"""

import sys
from pathlib import Path

# 添加src目录到路径
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))

from src import CodeArchaeologist


def main():
    """
    功能描述: 主函数，演示基本用法
    """
    # 使用当前项目作为示例
    project_path = Path(__file__).parent.parent
    
    print("=" * 60)
    print("🏛️ 代码考古学家 - 快速入门示例")
    print("=" * 60)
    print(f"\n📂 分析项目: {project_path}\n")
    
    # 创建考古学家实例
    archaeologist = CodeArchaeologist(str(project_path))
    
    # 1. 获取代码结构
    print("📊 1. 代码结构分析")
    print("-" * 40)
    structure = archaeologist.get_code_structure()
    
    if "error" not in structure:
        stats = structure.get("stats", {})
        print(f"  文件数: {stats.get('total_files', 0)}")
        print(f"  模块数: {stats.get('total_modules', 0)}")
        print(f"  类数: {stats.get('total_classes', 0)}")
        print(f"  函数数: {stats.get('total_functions', 0)}")
    else:
        print(f"  错误: {structure['error']}")
    
    print()
    
    # 2. 获取技术债务报告
    print("💰 2. 技术债务分析")
    print("-" * 40)
    tech_debt = archaeologist.get_tech_debt_report()
    
    if "error" not in tech_debt:
        print(f"  健康度: {tech_debt.get('health_score', 0):.1f}/100")
        print(f"  债务项: {tech_debt.get('total_debt_items', 0)}")
        print(f"  预计修复时间: {tech_debt.get('total_debt_hours', 0):.1f} 小时")
    else:
        print(f"  错误: {tech_debt['error']}")
    
    print()
    
    # 3. 获取Git历史（如果是Git仓库）
    print("📜 3. Git历史分析")
    print("-" * 40)
    git_history = archaeologist.get_git_history(max_commits=10)
    
    if "error" not in git_history:
        stats = git_history.get("stats", {})
        print(f"  总提交数: {stats.get('total_commits', 0)}")
        print(f"  贡献者数: {stats.get('contributor_count', 0)}")
        
        commits = git_history.get("commits", [])[:3]
        if commits:
            print("  最近提交:")
            for commit in commits:
                print(f"    - {commit.get('message', '')[:50]}")
    else:
        print(f"  错误: {git_history['error']}")
    
    print()
    
    # 4. 查找代码化石
    print("🦴 4. 代码化石检测")
    print("-" * 40)
    fossils = archaeologist.find_code_fossils(days_threshold=180)
    
    if "error" not in fossils:
        print(f"  发现化石: {fossils.get('fossil_count', 0)} 个")
        print(f"  化石代码行: {fossils.get('total_fossil_lines', 0)}")
    else:
        print(f"  错误: {fossils['error']}")
    
    print()
    print("=" * 60)
    print("✅ 分析完成！")
    print("=" * 60)


if __name__ == "__main__":
    main()