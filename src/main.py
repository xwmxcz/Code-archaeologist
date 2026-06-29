"""
代码考古学家 - 主模块
功能描述: 提供CLI入口和交互式界面
"""

import os
import sys
from typing import Optional
from pathlib import Path

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.markdown import Markdown
from rich.syntax import Syntax
from rich.tree import Tree
from rich import print as rprint

from .graph import CodeArchaeologist, AnalysisPhase
from .utils.config import get_config, Config

# 创建Typer应用
app = typer.Typer(
    name="code-archaeologist",
    help="🏛️ 代码考古学家 - 智能代码库分析助手",
    add_completion=False,
)

# Rich控制台
console = Console()


def print_banner():
    """
    功能描述: 打印欢迎横幅
    """
    banner = """
    ╔═══════════════════════════════════════════════════════════════╗
    ║                                                               ║
    ║   🏛️  代码考古学家 (Code Archaeologist)                       ║
    ║                                                               ║
    ║   智能分析遗留代码库，发现隐藏的历史和技术债务                ║
    ║                                                               ║
    ╚═══════════════════════════════════════════════════════════════╝
    """
    console.print(banner, style="bold cyan")


def validate_project_path(path: str) -> Path:
    """
    功能描述: 验证项目路径
    
    Args:
        path: 项目路径
    
    Returns:
        Path: 验证后的路径
    
    Raises:
        typer.BadParameter: 路径无效时抛出
    """
    project_path = Path(path).resolve()
    
    if not project_path.exists():
        raise typer.BadParameter(f"路径不存在: {project_path}")
    
    if not project_path.is_dir():
        raise typer.BadParameter(f"路径不是目录: {project_path}")
    
    return project_path


@app.command()
def analyze(
    project_path: str = typer.Argument(
        ...,
        help="要分析的项目路径",
    ),
    output: Optional[str] = typer.Option(
        None,
        "--output", "-o",
        help="输出报告文件路径",
    ),
    format: str = typer.Option(
        "markdown",
        "--format", "-f",
        help="输出格式 (markdown/json)",
    ),
):
    """
    🔍 分析项目代码库，生成完整的分析报告
    """
    print_banner()
    
    # 验证路径
    try:
        path = validate_project_path(project_path)
    except typer.BadParameter as e:
        console.print(f"[red]错误: {e}[/red]")
        raise typer.Exit(1)
    
    console.print(f"\n[bold]📂 分析项目:[/bold] {path}\n")
    
    # 创建考古学家实例
    archaeologist = CodeArchaeologist(str(path))
    
    # 执行分析
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("正在分析项目...", total=None)
        
        try:
            result = archaeologist.analyze()
        except Exception as e:
            console.print(f"[red]分析失败: {e}[/red]")
            raise typer.Exit(1)
        
        progress.update(task, completed=True)
    
    # 显示报告
    if result.get("report"):
        console.print("\n")
        console.print(Panel(
            Markdown(result["report"]),
            title="📊 分析报告",
            border_style="green",
        ))
    
    # 显示建议
    if result.get("recommendations"):
        console.print("\n[bold]💡 改进建议:[/bold]")
        for i, rec in enumerate(result["recommendations"], 1):
            console.print(f"  {i}. {rec}")
    
    # 保存报告
    if output:
        output_path = Path(output)
        
        if format == "json":
            import json
            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(result, f, ensure_ascii=False, indent=2)
        else:
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(result.get("report", ""))
        
        console.print(f"\n[green]✅ 报告已保存到: {output_path}[/green]")


@app.command()
def chat(
    project_path: str = typer.Argument(
        ...,
        help="要分析的项目路径",
    ),
):
    """
    💬 启动交互式对话，询问关于代码库的问题
    """
    print_banner()
    
    # 验证路径
    try:
        path = validate_project_path(project_path)
    except typer.BadParameter as e:
        console.print(f"[red]错误: {e}[/red]")
        raise typer.Exit(1)
    
    console.print(f"\n[bold]📂 项目:[/bold] {path}")
    console.print("[dim]输入 'exit' 或 'quit' 退出，输入 'help' 查看帮助[/dim]\n")
    
    # 创建考古学家实例
    archaeologist = CodeArchaeologist(str(path))
    
    # 交互循环
    while True:
        try:
            query = console.input("[bold cyan]🏛️ > [/bold cyan]")
        except (KeyboardInterrupt, EOFError):
            console.print("\n[yellow]再见！[/yellow]")
            break
        
        query = query.strip()
        
        if not query:
            continue
        
        if query.lower() in ("exit", "quit", "q"):
            console.print("[yellow]再见！[/yellow]")
            break
        
        if query.lower() == "help":
            _show_help()
            continue
        
        # 处理查询
        with console.status("[bold green]思考中...[/bold green]"):
            try:
                response = archaeologist.chat(query)
            except Exception as e:
                console.print(f"[red]错误: {e}[/red]")
                continue
        
        console.print(Panel(
            Markdown(response),
            border_style="green",
        ))
        console.print()


def _show_help():
    """
    功能描述: 显示帮助信息
    """
    help_text = """
## 可用命令

- **分析历史**: "这个项目的提交历史是怎样的？"
- **查看贡献者**: "谁是主要的贡献者？"
- **代码结构**: "项目的代码结构是怎样的？"
- **技术债务**: "项目有哪些技术债务？"
- **代码质量**: "代码质量如何？"
- **代码化石**: "有哪些长期未修改的代码？"
- **文件分析**: "分析 src/main.py 文件"
- **函数查找**: "谁调用了 calculate_total 函数？"

## 快捷命令

- `exit` / `quit` / `q` - 退出
- `help` - 显示此帮助
"""
    console.print(Markdown(help_text))


@app.command()
def tech_debt(
    project_path: str = typer.Argument(
        ...,
        help="要分析的项目路径",
    ),
):
    """
    💰 分析项目的技术债务
    """
    print_banner()
    
    # 验证路径
    try:
        path = validate_project_path(project_path)
    except typer.BadParameter as e:
        console.print(f"[red]错误: {e}[/red]")
        raise typer.Exit(1)
    
    console.print(f"\n[bold]📂 分析项目:[/bold] {path}\n")
    
    # 创建考古学家实例
    archaeologist = CodeArchaeologist(str(path))
    
    # 执行分析
    with console.status("[bold green]分析技术债务...[/bold green]"):
        result = archaeologist.get_tech_debt_report()
    
    if "error" in result:
        console.print(f"[red]错误: {result['error']}[/red]")
        raise typer.Exit(1)
    
    # 显示健康度
    health_score = result.get("health_score", 0)
    health_color = "green" if health_score >= 70 else "yellow" if health_score >= 50 else "red"
    
    console.print(Panel(
        f"[bold {health_color}]{health_score:.1f}[/bold {health_color}] / 100",
        title="🏥 代码健康度",
        border_style=health_color,
    ))
    
    # 显示统计
    table = Table(title="📊 技术债务统计")
    table.add_column("指标", style="cyan")
    table.add_column("值", style="magenta")
    
    table.add_row("分析文件数", str(result.get("files_analyzed", 0)))
    table.add_row("总代码行数", str(result.get("total_lines", 0)))
    table.add_row("债务项数量", str(result.get("total_debt_items", 0)))
    table.add_row("预计修复时间", f"{result.get('total_debt_hours', 0):.1f} 小时")
    
    console.print(table)
    
    # 显示严重程度分布
    severity_counts = result.get("severity_counts", {})
    if severity_counts:
        console.print("\n[bold]⚠️ 严重程度分布:[/bold]")
        for severity, count in severity_counts.items():
            color = {
                "critical": "red",
                "high": "orange1",
                "medium": "yellow",
                "low": "green",
            }.get(severity, "white")
            console.print(f"  [{color}]● {severity}: {count}[/{color}]")
    
    # 显示最差文件
    worst_files = result.get("worst_files", [])[:10]
    if worst_files:
        console.print("\n[bold]📁 技术债务最高的文件:[/bold]")
        for i, file_info in enumerate(worst_files, 1):
            if file_info.get("debt_score", 0) > 0:
                console.print(f"  {i}. {file_info['file']} (债务分: {file_info['debt_score']})")


@app.command()
def structure(
    project_path: str = typer.Argument(
        ...,
        help="要分析的项目路径",
    ),
):
    """
    🏗️ 分析项目的代码结构
    """
    print_banner()
    
    # 验证路径
    try:
        path = validate_project_path(project_path)
    except typer.BadParameter as e:
        console.print(f"[red]错误: {e}[/red]")
        raise typer.Exit(1)
    
    console.print(f"\n[bold]📂 分析项目:[/bold] {path}\n")
    
    # 创建考古学家实例
    archaeologist = CodeArchaeologist(str(path))
    
    # 执行分析
    with console.status("[bold green]分析代码结构...[/bold green]"):
        result = archaeologist.get_code_structure()
    
    if "error" in result:
        console.print(f"[red]错误: {result['error']}[/red]")
        raise typer.Exit(1)
    
    # 显示统计
    # 注: analyze_git_history 把统计直接放在返回 dict 顶层（无 "stats" 包装），
    # 且 commits 列表自带 insertions/deletions，这里据此聚合。
    commits_all = result.get("commits", [])
    date_range = result.get("date_range", {}) or {}
    date_span = "N/A"
    if date_range.get("earliest") and date_range.get("latest"):
        date_span = f"{date_range['earliest'][:10]} ~ {date_range['latest'][:10]}"
    total_additions = sum(c.get("insertions", 0) for c in commits_all)
    total_deletions = sum(c.get("deletions", 0) for c in commits_all)
    
    table = Table(title="📊 代码结构统计")
    table.add_column("指标", style="cyan")
    table.add_column("值", style="magenta")
    
    table.add_row("文件数", str(stats.get("total_files", 0)))
    table.add_row("模块数", str(stats.get("total_modules", 0)))
    table.add_row("类数", str(stats.get("total_classes", 0)))
    table.add_row("函数数", str(stats.get("total_functions", 0)))
    table.add_row("平均方法数/类", str(stats.get("avg_methods_per_class", 0)))
    table.add_row("有文档的函数", str(stats.get("functions_with_docstring", 0)))
    table.add_row("异步函数", str(stats.get("async_functions", 0)))
    
    console.print(table)
    
    # 显示模块树
    modules = result.get("modules", [])
    if modules:
        tree = Tree("📦 模块结构")
        for module in modules[:20]:
            module_node = tree.add(f"[cyan]{module['name']}[/cyan]")
            if module.get("classes"):
                for cls in module["classes"][:5]:
                    module_node.add(f"[yellow]class {cls}[/yellow]")
            if module.get("functions"):
                for func in module["functions"][:5]:
                    module_node.add(f"[green]def {func}[/green]")
        
        console.print(tree)


@app.command()
def history(
    project_path: str = typer.Argument(
        ...,
        help="要分析的项目路径",
    ),
    max_commits: int = typer.Option(
        50,
        "--max", "-m",
        help="最大提交数",
    ),
):
    """
    📜 分析项目的Git历史
    """
    print_banner()
    
    # 验证路径
    try:
        path = validate_project_path(project_path)
    except typer.BadParameter as e:
        console.print(f"[red]错误: {e}[/red]")
        raise typer.Exit(1)
    
    console.print(f"\n[bold]📂 分析项目:[/bold] {path}\n")
    
    # 创建考古学家实例
    archaeologist = CodeArchaeologist(str(path))
    
    # 执行分析
    with console.status("[bold green]分析Git历史...[/bold green]"):
        result = archaeologist.get_git_history(max_commits=max_commits)
    
    if "error" in result:
        console.print(f"[red]错误: {result['error']}[/red]")
        raise typer.Exit(1)
    
    # 显示统计
    stats = result.get("stats", {})
    
    table = Table(title="📊 Git历史统计")
    table.add_column("指标", style="cyan")
    table.add_column("值", style="magenta")
    
    table.add_row("总提交数", str(result.get("total_commits", 0)))
    table.add_row("贡献者数", str(result.get("contributors_count", 0)))
    table.add_row("时间跨度", date_span)
    table.add_row("总添加行数", str(total_additions))
    table.add_row("总删除行数", str(total_deletions))
    
    console.print(table)
    
    # 显示最近提交
    commits = result.get("commits", [])[:10]
    if commits:
        console.print("\n[bold]📝 最近提交:[/bold]")
        for commit in commits:
            date = commit.get("date", "")[:10]
            author = commit.get("author", "Unknown")[:20]
            message = commit.get("message", "")[:50]
            console.print(f"  [dim]{date}[/dim] [cyan]{author}[/cyan]: {message}")


@app.command()
def fossils(
    project_path: str = typer.Argument(
        ...,
        help="要分析的项目路径",
    ),
    days: int = typer.Option(
        365,
        "--days", "-d",
        help="未修改天数阈值",
    ),
):
    """
    🦴 查找代码化石（长期未修改的代码）
    """
    print_banner()
    
    # 验证路径
    try:
        path = validate_project_path(project_path)
    except typer.BadParameter as e:
        console.print(f"[red]错误: {e}[/red]")
        raise typer.Exit(1)
    
    console.print(f"\n[bold]📂 分析项目:[/bold] {path}")
    console.print(f"[dim]查找超过 {days} 天未修改的代码[/dim]\n")
    
    # 创建考古学家实例
    archaeologist = CodeArchaeologist(str(path))
    
    # 执行分析
    with console.status("[bold green]查找代码化石...[/bold green]"):
        result = archaeologist.find_code_fossils(days_threshold=days)
    
    if "error" in result:
        console.print(f"[red]错误: {result['error']}[/red]")
        raise typer.Exit(1)
    
    # 显示统计
    # 注: detect_code_fossils 返回键为 fossils_count（复数），且无 total_fossil_lines，
    # 总行数从 fossils 列表聚合。
    fossils_list_all = result.get("fossils", [])
    fossil_count = result.get("fossils_count", len(fossils_list_all))
    total_fossil_lines = sum(fo.get("lines", 0) for fo in fossils_list_all)
    
    console.print(Panel(
        f"发现 [bold]{fossil_count}[/bold] 个代码化石\n"
        f"共 [bold]{total_fossil_lines}[/bold] 行代码",
        title="🦴 代码化石统计",
        border_style="yellow",
    ))
    
    # 显示化石列表
    fossils_list = result.get("fossils", [])[:20]
    if fossils_list:
        table = Table(title="📁 代码化石列表")
        table.add_column("文件", style="cyan")
        table.add_column("行数", style="magenta")
        table.add_column("最后修改", style="yellow")
        table.add_column("天数", style="red")
        
        for fossil in fossils_list:
            table.add_row(
                (fossil.get("file_path") or fossil.get("file", ""))[:40],
                str(fossil.get("lines", 0)),
                fossil.get("last_modified", "")[:10],
                str(fossil.get("days_since_modified", 0)),
            )
        
        console.print(table)


@app.command()
def file(
    project_path: str = typer.Argument(
        ...,
        help="项目路径",
    ),
    file_path: str = typer.Argument(
        ...,
        help="要分析的文件路径（相对于项目）",
    ),
):
    """
    📄 分析单个文件
    """
    print_banner()
    
    # 验证路径
    try:
        path = validate_project_path(project_path)
    except typer.BadParameter as e:
        console.print(f"[red]错误: {e}[/red]")
        raise typer.Exit(1)
    
    full_file_path = path / file_path
    if not full_file_path.exists():
        console.print(f"[red]错误: 文件不存在: {full_file_path}[/red]")
        raise typer.Exit(1)
    
    console.print(f"\n[bold]📄 分析文件:[/bold] {file_path}\n")
    
    # 创建考古学家实例
    archaeologist = CodeArchaeologist(str(path))
    
    # 执行分析
    with console.status("[bold green]分析文件...[/bold green]"):
        result = archaeologist.analyze_file(file_path)
    
    # 显示AST分析
    ast_result = result.get("ast", {})
    if ast_result and "error" not in ast_result:
        stats = ast_result.get("stats", {})
        
        table = Table(title="📊 文件结构")
        table.add_column("指标", style="cyan")
        table.add_column("值", style="magenta")
        
        table.add_row("导入数", str(stats.get("import_count", 0)))
        table.add_row("类数", str(stats.get("class_count", 0)))
        table.add_row("函数数", str(stats.get("function_count", 0)))
        table.add_row("全局变量数", str(stats.get("global_var_count", 0)))
        
        console.print(table)
        
        # 显示类
        classes = ast_result.get("classes", [])
        if classes:
            console.print("\n[bold]📦 类:[/bold]")
            for cls in classes:
                console.print(f"  [yellow]class {cls['name']}[/yellow] (行 {cls['line']})")
                if cls.get("bases"):
                    console.print(f"    继承: {', '.join(cls['bases'])}")
                if cls.get("methods"):
                    console.print(f"    方法: {cls['method_count']} 个")
        
        # 显示函数
        functions = ast_result.get("functions", [])[:10]
        if functions:
            console.print("\n[bold]🔧 函数:[/bold]")
            for func in functions:
                async_mark = "[async] " if func.get("is_async") else ""
                doc_mark = "📝" if func.get("has_docstring") else ""
                console.print(f"  [green]{async_mark}def {func['name']}[/green] (行 {func['line']}) {doc_mark}")
    
    # 显示复杂度
    complexity_result = result.get("complexity", {})
    if complexity_result and "error" not in complexity_result:
        console.print("\n")
        
        cc = complexity_result.get("cyclomatic_complexity", {})
        mi = complexity_result.get("maintainability_index", {})
        
        if cc:
            console.print(Panel(
                f"平均: [bold]{cc.get('average', 0)}[/bold] | "
                f"最大: [bold]{cc.get('max', 0)}[/bold] | "
                f"高复杂度函数: [bold]{cc.get('high_complexity_count', 0)}[/bold]",
                title="🔄 圈复杂度",
                border_style="cyan",
            ))
        
        if mi:
            score = mi.get("score", 0)
            color = "green" if score >= 70 else "yellow" if score >= 50 else "red"
            console.print(Panel(
                f"[{color}]{score:.1f}[/{color}] ({mi.get('rank', 'N/A')})",
                title="🔧 维护性指数",
                border_style=color,
            ))
    
    # 显示代码异味
    smells_result = result.get("smells", {})
    if smells_result and "error" not in smells_result:
        smells = smells_result.get("smells", [])[:10]
        if smells:
            console.print("\n[bold]👃 代码异味:[/bold]")
            for smell in smells:
                severity_color = {
                    "high": "red",
                    "medium": "yellow",
                    "low": "green",
                }.get(smell.get("severity", "low"), "white")
                console.print(
                    f"  [{severity_color}]●[/{severity_color}] "
                    f"行 {smell.get('line', 0)}: {smell.get('description', '')}"
                )


@app.command()
def search(
    project_path: str = typer.Argument(
        ...,
        help="要检索的项目路径（需先 analyze 过）",
    ),
    query: str = typer.Argument(
        ...,
        help="检索问题或关键词",
    ),
    top: int = typer.Option(
        5,
        "--top", "-n",
        help="返回结果数量",
    ),
):
    """
    🔎 在已分析项目的知识库中进行语义检索
    """
    print_banner()

    try:
        path = validate_project_path(project_path)
    except typer.BadParameter as e:
        console.print(f"[red]错误: {e}[/red]")
        raise typer.Exit(1)

    console.print(f"\n[bold]📂 项目:[/bold] {path}")
    console.print(f"[bold]🔎 检索:[/bold] {query}\n")

    archaeologist = CodeArchaeologist(str(path))

    with console.status("[bold green]检索知识库...[/bold green]"):
        result = archaeologist.search(query, n_results=top)

    if result.get("hint"):
        console.print(f"[yellow]{result['hint']}[/yellow]")
        return

    results = result.get("results", [])
    if not results:
        console.print("[yellow]未找到相关知识条目。[/yellow]")
        return

    backend = result.get("backend", "")
    backend_label = "向量语义检索" if backend == "vector" else "关键词检索（降级）"
    console.print(f"[dim]检索方式: {backend_label} | 命中 {len(results)} 条[/dim]\n")

    for i, r in enumerate(results, 1):
        meta = r.get("metadata", {})
        title = meta.get("title", "未命名")
        score = r.get("score", 0)
        doc = r.get("document", "")
        console.print(Panel(
            Markdown(doc[:600]),
            title=f"{i}. {title}  (相关度 {score:.2f})",
            border_style="cyan",
        ))


def main():
    """
    功能描述: 主入口函数
    """
    app()


if __name__ == "__main__":
    main()