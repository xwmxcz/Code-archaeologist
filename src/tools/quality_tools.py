"""
代码质量分析工具
功能描述: 提供代码复杂度、重复代码、代码异味等分析的LangChain工具
"""

from typing import Optional, List, Dict, Any
from pathlib import Path
from collections import defaultdict
import os
import re

from langchain_core.tools import tool

try:
    from radon.complexity import cc_visit, cc_rank
    from radon.metrics import mi_visit, mi_rank
    from radon.raw import analyze
    RADON_AVAILABLE = True
except ImportError:
    RADON_AVAILABLE = False

from ..models.tech_debt import TechDebt, DebtType, Severity
from ..utils.config import get_config


# 代码文件扩展名映射
LANGUAGE_EXTENSIONS = {
    ".py": "python",
    ".js": "javascript",
    ".ts": "typescript",
    ".jsx": "javascript",
    ".tsx": "typescript",
    ".java": "java",
    ".go": "go",
    ".rs": "rust",
    ".c": "c",
    ".cpp": "cpp",
    ".h": "c",
    ".hpp": "cpp",
    ".cs": "csharp",
    ".rb": "ruby",
    ".php": "php",
    ".swift": "swift",
    ".kt": "kotlin",
    ".scala": "scala",
    ".vue": "vue",
    ".svelte": "svelte",
}


def _get_language(file_path: str) -> str:
    """
    功能描述: 根据文件扩展名获取编程语言
    Args:
        file_path: 文件路径
    Returns:
        str: 编程语言名称
    """
    ext = Path(file_path).suffix.lower()
    return LANGUAGE_EXTENSIONS.get(ext, "unknown")


def _is_code_file(file_path: str) -> bool:
    """
    功能描述: 判断是否是代码文件
    Args:
        file_path: 文件路径
    Returns:
        bool: 是否是代码文件
    """
    ext = Path(file_path).suffix.lower()
    return ext in LANGUAGE_EXTENSIONS


def _read_file_content(file_path: str) -> Optional[str]:
    """
    功能描述: 读取文件内容
    Args:
        file_path: 文件路径
    Returns:
        str: 文件内容，读取失败返回None
    """
    try:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()
    except Exception:
        return None


@tool
def calculate_complexity(file_path: str) -> Dict[str, Any]:
    """
    功能描述: 计算文件的代码复杂度，包括圈复杂度、认知复杂度和维护性指数
    
    Args:
        file_path: 文件路径
    
    Returns:
        包含复杂度指标的字典
    """
    try:
        content = _read_file_content(file_path)
        if content is None:
            return {"error": f"Cannot read file: {file_path}"}
        
        language = _get_language(file_path)
        
        # 基本行数统计
        lines = content.split("\n")
        total_lines = len(lines)
        blank_lines = sum(1 for line in lines if not line.strip())
        
        result = {
            "file_path": file_path,
            "language": language,
            "total_lines": total_lines,
            "blank_lines": blank_lines,
            "code_lines": total_lines - blank_lines,
        }
        
        # 对Python文件使用radon进行详细分析
        if language == "python" and RADON_AVAILABLE:
            try:
                # 圈复杂度分析
                cc_results = cc_visit(content)
                
                functions = []
                total_complexity = 0
                max_complexity = 0
                
                for item in cc_results:
                    complexity = item.complexity
                    total_complexity += complexity
                    max_complexity = max(max_complexity, complexity)
                    
                    functions.append({
                        "name": item.name,
                        "type": item.__class__.__name__,
                        "line": item.lineno,
                        "complexity": complexity,
                        "rank": cc_rank(complexity),
                        "is_high_complexity": complexity > 10,
                    })
                
                avg_complexity = total_complexity / len(functions) if functions else 0
                
                result["cyclomatic_complexity"] = {
                    "total": total_complexity,
                    "average": round(avg_complexity, 2),
                    "max": max_complexity,
                    "functions_count": len(functions),
                    "high_complexity_count": sum(1 for f in functions if f["is_high_complexity"]),
                }
                result["functions"] = functions[:50]  # 最多返回50个函数
                
                # 维护性指数
                try:
                    mi_score = mi_visit(content, multi=False)
                    result["maintainability_index"] = {
                        "score": round(mi_score, 2),
                        "rank": mi_rank(mi_score),
                    }
                except Exception:
                    pass
                
                # 原始指标
                try:
                    raw = analyze(content)
                    result["raw_metrics"] = {
                        "loc": raw.loc,  # 总行数
                        "lloc": raw.lloc,  # 逻辑行数
                        "sloc": raw.sloc,  # 源代码行数
                        "comments": raw.comments,  # 注释行数
                        "multi": raw.multi,  # 多行字符串
                        "blank": raw.blank,  # 空行
                    }
                    result["comment_ratio"] = round(raw.comments / raw.sloc * 100, 2) if raw.sloc > 0 else 0
                except Exception:
                    pass
            
            except Exception as e:
                result["radon_error"] = str(e)
        
        else:
            # 对非Python文件进行简单分析
            # 统计注释行（简单启发式）
            comment_patterns = {
                "python": r'^\s*#',
                "javascript": r'^\s*(//|/\*|\*)',
                "typescript": r'^\s*(//|/\*|\*)',
                "java": r'^\s*(//|/\*|\*)',
                "go": r'^\s*(//|/\*|\*)',
                "c": r'^\s*(//|/\*|\*)',
                "cpp": r'^\s*(//|/\*|\*)',
            }
            
            pattern = comment_patterns.get(language, r'^\s*(//|#|/\*|\*)')
            comment_lines = sum(1 for line in lines if re.match(pattern, line))
            
            result["comment_lines"] = comment_lines
            result["comment_ratio"] = round(comment_lines / (total_lines - blank_lines) * 100, 2) if (total_lines - blank_lines) > 0 else 0
            
            # 简单的复杂度估算（基于控制流关键字）
            control_keywords = {
                "python": ["if", "elif", "else", "for", "while", "try", "except", "with", "and", "or"],
                "javascript": ["if", "else", "for", "while", "switch", "case", "try", "catch", "&&", "||"],
                "typescript": ["if", "else", "for", "while", "switch", "case", "try", "catch", "&&", "||"],
                "java": ["if", "else", "for", "while", "switch", "case", "try", "catch", "&&", "||"],
                "go": ["if", "else", "for", "switch", "case", "select", "&&", "||"],
            }
            
            keywords = control_keywords.get(language, ["if", "else", "for", "while"])
            complexity_estimate = 1  # 基础复杂度
            
            for keyword in keywords:
                complexity_estimate += content.count(f" {keyword} ") + content.count(f"\t{keyword} ")
            
            result["estimated_complexity"] = complexity_estimate
        
        return result
    
    except Exception as e:
        return {"error": str(e), "file_path": file_path}


@tool
def detect_duplications(
    directory: str,
    min_lines: int = 6,
    file_extensions: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    功能描述: 检测目录中的重复代码
    
    Args:
        directory: 目录路径
        min_lines: 最小重复行数，默认6行
        file_extensions: 要检查的文件扩展名列表，默认检查所有代码文件
    
    Returns:
        包含重复代码信息的字典
    """
    try:
        if file_extensions is None:
            file_extensions = list(LANGUAGE_EXTENSIONS.keys())
        
        # 收集所有代码文件
        code_files = []
        for root, dirs, files in os.walk(directory):
            # 跳过常见的非代码目录
            dirs[:] = [d for d in dirs if d not in {
                ".git", "node_modules", "__pycache__", ".venv", "venv",
                "dist", "build", ".idea", ".vscode", "vendor",
            }]
            
            for file in files:
                if any(file.endswith(ext) for ext in file_extensions):
                    code_files.append(os.path.join(root, file))
        
        # 提取代码块
        file_blocks = {}
        for file_path in code_files:
            content = _read_file_content(file_path)
            if content is None:
                continue
            
            lines = content.split("\n")
            # 提取连续的非空行块
            blocks = []
            current_block = []
            start_line = 0
            
            for i, line in enumerate(lines):
                stripped = line.strip()
                if stripped and not stripped.startswith(("#", "//", "/*", "*", "'''", '"""')):
                    if not current_block:
                        start_line = i + 1
                    current_block.append(stripped)
                else:
                    if len(current_block) >= min_lines:
                        blocks.append({
                            "start_line": start_line,
                            "end_line": start_line + len(current_block) - 1,
                            "content": "\n".join(current_block),
                            "hash": hash("\n".join(current_block)),
                        })
                    current_block = []
            
            # 处理最后一个块
            if len(current_block) >= min_lines:
                blocks.append({
                    "start_line": start_line,
                    "end_line": start_line + len(current_block) - 1,
                    "content": "\n".join(current_block),
                    "hash": hash("\n".join(current_block)),
                })
            
            if blocks:
                rel_path = os.path.relpath(file_path, directory)
                file_blocks[rel_path] = blocks
        
        # 查找重复
        hash_to_locations = defaultdict(list)
        for file_path, blocks in file_blocks.items():
            for block in blocks:
                hash_to_locations[block["hash"]].append({
                    "file": file_path,
                    "start_line": block["start_line"],
                    "end_line": block["end_line"],
                    "lines": block["end_line"] - block["start_line"] + 1,
                })
        
        # 过滤出重复的块
        duplications = []
        for block_hash, locations in hash_to_locations.items():
            if len(locations) > 1:
                # 获取代码内容示例
                sample_file = locations[0]["file"]
                sample_content = ""
                for file_path, blocks in file_blocks.items():
                    if file_path == sample_file:
                        for block in blocks:
                            if block["hash"] == block_hash:
                                sample_content = block["content"][:500]  # 截断
                                break
                        break
                
                duplications.append({
                    "occurrences": len(locations),
                    "lines": locations[0]["lines"],
                    "locations": locations,
                    "sample": sample_content,
                })
        
        # 按重复次数和行数排序
        duplications.sort(key=lambda x: (x["occurrences"], x["lines"]), reverse=True)
        
        # 计算统计
        total_duplicated_lines = sum(
            d["lines"] * (d["occurrences"] - 1) for d in duplications
        )
        
        return {
            "files_analyzed": len(code_files),
            "duplications_found": len(duplications),
            "total_duplicated_lines": total_duplicated_lines,
            "duplications": duplications[:50],  # 最多返回50个
        }
    
    except Exception as e:
        return {"error": str(e), "duplications": []}


@tool
def identify_code_smells(file_path: str) -> Dict[str, Any]:
    """
    功能描述: 识别文件中的代码异味
    
    Args:
        file_path: 文件路径
    
    Returns:
        包含代码异味列表的字典
    """
    try:
        content = _read_file_content(file_path)
        if content is None:
            return {"error": f"Cannot read file: {file_path}"}
        
        language = _get_language(file_path)
        lines = content.split("\n")
        smells = []
        
        # 1. 长函数检测
        if language == "python":
            function_pattern = r'^(\s*)def\s+(\w+)'
            current_function = None
            function_start = 0
            function_indent = 0
            
            for i, line in enumerate(lines):
                match = re.match(function_pattern, line)
                if match:
                    # 检查上一个函数
                    if current_function and (i - function_start) > 50:
                        smells.append({
                            "type": "long_function",
                            "severity": "medium",
                            "line": function_start + 1,
                            "name": current_function,
                            "length": i - function_start,
                            "description": f"函数 '{current_function}' 有 {i - function_start} 行，建议拆分",
                            "suggestion": "将长函数拆分为多个小函数，每个函数只做一件事",
                        })
                    
                    current_function = match.group(2)
                    function_start = i
                    function_indent = len(match.group(1))
        
        # 2. 长行检测
        for i, line in enumerate(lines):
            if len(line) > 120:
                smells.append({
                    "type": "long_line",
                    "severity": "low",
                    "line": i + 1,
                    "length": len(line),
                    "description": f"第 {i + 1} 行有 {len(line)} 个字符，超过120字符限制",
                    "suggestion": "将长行拆分为多行，提高可读性",
                })
        
        # 3. 过多参数检测
        if language == "python":
            param_pattern = r'def\s+\w+\s*\(([^)]*)\)'
            for i, line in enumerate(lines):
                match = re.search(param_pattern, line)
                if match:
                    params = match.group(1)
                    param_count = len([p for p in params.split(",") if p.strip()])
                    if param_count > 5:
                        smells.append({
                            "type": "too_many_parameters",
                            "severity": "medium",
                            "line": i + 1,
                            "count": param_count,
                            "description": f"函数有 {param_count} 个参数，建议不超过5个",
                            "suggestion": "考虑使用对象或字典来封装参数",
                        })
        
        # 4. 深层嵌套检测
        max_indent = 0
        for i, line in enumerate(lines):
            if line.strip():
                indent = len(line) - len(line.lstrip())
                indent_level = indent // 4  # 假设4空格缩进
                if indent_level > 4:
                    if indent_level > max_indent:
                        max_indent = indent_level
                        smells.append({
                            "type": "deep_nesting",
                            "severity": "medium",
                            "line": i + 1,
                            "depth": indent_level,
                            "description": f"第 {i + 1} 行嵌套深度为 {indent_level}，建议不超过4层",
                            "suggestion": "使用早返回、提取函数等方式减少嵌套",
                        })
        
        # 5. TODO/FIXME/HACK 检测
        todo_pattern = r'(TODO|FIXME|HACK|XXX|BUG)[\s:]*(.{0,100})'
        for i, line in enumerate(lines):
            match = re.search(todo_pattern, line, re.IGNORECASE)
            if match:
                smells.append({
                    "type": "todo_comment",
                    "severity": "low",
                    "line": i + 1,
                    "tag": match.group(1).upper(),
                    "content": match.group(2).strip()[:100],
                    "description": f"发现 {match.group(1).upper()} 注释",
                    "suggestion": "处理或跟踪这些待办事项",
                })
        
        # 6. 魔法数字检测
        magic_number_pattern = r'(?<!["\'])\b(\d{2,})\b(?!["\'])'
        for i, line in enumerate(lines):
            # 跳过注释行
            if line.strip().startswith(("#", "//", "*")):
                continue
            
            matches = re.findall(magic_number_pattern, line)
            for num in matches:
                if int(num) not in {0, 1, 2, 10, 100, 1000}:  # 常见数字除外
                    smells.append({
                        "type": "magic_number",
                        "severity": "low",
                        "line": i + 1,
                        "value": num,
                        "description": f"发现魔法数字 {num}",
                        "suggestion": "将魔法数字提取为命名常量",
                    })
        
        # 7. 空的异常处理检测
        if language == "python":
            empty_except_pattern = r'except.*:\s*\n\s*(pass|\.\.\.)\s*$'
            content_with_newlines = content
            for match in re.finditer(empty_except_pattern, content_with_newlines, re.MULTILINE):
                line_num = content[:match.start()].count("\n") + 1
                smells.append({
                    "type": "empty_exception_handler",
                    "severity": "high",
                    "line": line_num,
                    "description": "发现空的异常处理块",
                    "suggestion": "至少记录异常信息，不要静默忽略错误",
                })
        
        # 按严重程度排序
        severity_order = {"high": 0, "medium": 1, "low": 2}
        smells.sort(key=lambda x: severity_order.get(x["severity"], 3))
        
        # 统计
        smell_counts = defaultdict(int)
        for smell in smells:
            smell_counts[smell["type"]] += 1
        
        return {
            "file_path": file_path,
            "language": language,
            "total_smells": len(smells),
            "smell_counts": dict(smell_counts),
            "smells": smells[:100],  # 最多返回100个
        }
    
    except Exception as e:
        return {"error": str(e), "file_path": file_path, "smells": []}


@tool
def estimate_tech_debt(
    directory: str,
    file_extensions: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    功能描述: 估算目录的技术债务
    
    Args:
        directory: 目录路径
        file_extensions: 要检查的文件扩展名列表
    
    Returns:
        包含技术债务评估的字典
    """
    try:
        if file_extensions is None:
            file_extensions = list(LANGUAGE_EXTENSIONS.keys())
        
        # 收集所有代码文件
        code_files = []
        for root, dirs, files in os.walk(directory):
            dirs[:] = [d for d in dirs if d not in {
                ".git", "node_modules", "__pycache__", ".venv", "venv",
                "dist", "build", ".idea", ".vscode", "vendor",
            }]
            
            for file in files:
                if any(file.endswith(ext) for ext in file_extensions):
                    code_files.append(os.path.join(root, file))
        
        # 分析每个文件
        all_debts = []
        file_scores = []
        total_lines = 0
        
        for file_path in code_files[:200]:  # 限制分析文件数
            rel_path = os.path.relpath(file_path, directory)
            
            # 计算复杂度
            complexity_result = calculate_complexity.invoke({"file_path": file_path})
            
            # 识别代码异味
            smells_result = identify_code_smells.invoke({"file_path": file_path})
            
            file_debt_score = 0
            file_lines = complexity_result.get("total_lines", 0)
            total_lines += file_lines
            
            # 基于复杂度的债务
            if "cyclomatic_complexity" in complexity_result:
                cc = complexity_result["cyclomatic_complexity"]
                if cc.get("max", 0) > 20:
                    debt = TechDebt(
                        file_path=rel_path,
                        debt_type=DebtType.COMPLEXITY,
                        severity=Severity.HIGH,
                        title="极高复杂度",
                        description=f"最大圈复杂度为 {cc['max']}，平均为 {cc['average']}",
                        suggestion="重构复杂函数，拆分为更小的函数",
                        estimated_effort="4h",
                        estimated_hours=4.0,
                    )
                    all_debts.append(debt.to_dict())
                    file_debt_score += 4
                elif cc.get("max", 0) > 10:
                    debt = TechDebt(
                        file_path=rel_path,
                        debt_type=DebtType.COMPLEXITY,
                        severity=Severity.MEDIUM,
                        title="高复杂度",
                        description=f"最大圈复杂度为 {cc['max']}",
                        suggestion="考虑简化复杂函数",
                        estimated_effort="2h",
                        estimated_hours=2.0,
                    )
                    all_debts.append(debt.to_dict())
                    file_debt_score += 2
            
            # 基于代码异味的债务
            if "smells" in smells_result:
                high_severity_smells = [s for s in smells_result["smells"] if s["severity"] == "high"]
                if high_severity_smells:
                    debt = TechDebt(
                        file_path=rel_path,
                        debt_type=DebtType.SMELL,
                        severity=Severity.HIGH,
                        title=f"发现 {len(high_severity_smells)} 个高严重度代码异味",
                        description=", ".join(set(s["type"] for s in high_severity_smells)),
                        suggestion="优先处理高严重度的代码异味",
                        estimated_effort="2h",
                        estimated_hours=2.0,
                    )
                    all_debts.append(debt.to_dict())
                    file_debt_score += len(high_severity_smells) * 2
            
            # 基于维护性指数的债务
            if "maintainability_index" in complexity_result:
                mi = complexity_result["maintainability_index"]
                if mi.get("score", 100) < 20:
                    debt = TechDebt(
                        file_path=rel_path,
                        debt_type=DebtType.COMPLEXITY,
                        severity=Severity.CRITICAL,
                        title="极低维护性",
                        description=f"维护性指数为 {mi['score']}，等级为 {mi['rank']}",
                        suggestion="此文件需要重大重构",
                        estimated_effort="8h",
                        estimated_hours=8.0,
                    )
                    all_debts.append(debt.to_dict())
                    file_debt_score += 8
            
            file_scores.append({
                "file": rel_path,
                "lines": file_lines,
                "debt_score": file_debt_score,
            })
        
        # 检测重复代码
        dup_result = detect_duplications.invoke({
            "directory": directory,
            "min_lines": 6,
        })
        
        if dup_result.get("duplications_found", 0) > 0:
            for dup in dup_result.get("duplications", [])[:10]:
                debt = TechDebt(
                    file_path=dup["locations"][0]["file"],
                    debt_type=DebtType.DUPLICATION,
                    severity=Severity.MEDIUM if dup["occurrences"] < 5 else Severity.HIGH,
                    title=f"代码重复 ({dup['occurrences']} 处)",
                    description=f"{dup['lines']} 行代码在 {dup['occurrences']} 个位置重复",
                    suggestion="提取公共代码为函数或模块",
                    estimated_effort="1h",
                    estimated_hours=1.0,
                )
                all_debts.append(debt.to_dict())
        
        # 计算总体评分
        total_debt_score = sum(d.get("estimated_hours", 0) for d in all_debts)
        
        # 健康评分 (0-100)
        if total_lines > 0:
            debt_density = total_debt_score / (total_lines / 1000)  # 每千行代码的债务小时
            health_score = max(0, 100 - debt_density * 10)
        else:
            health_score = 100
        
        # 按严重程度统计
        severity_counts = defaultdict(int)
        type_counts = defaultdict(int)
        for debt in all_debts:
            severity_counts[debt["severity"]] += 1
            type_counts[debt["debt_type"]] += 1
        
        # 排序文件
        file_scores.sort(key=lambda x: x["debt_score"], reverse=True)
        
        return {
            "files_analyzed": len(code_files),
            "total_lines": total_lines,
            "total_debt_items": len(all_debts),
            "total_debt_hours": round(total_debt_score, 1),
            "health_score": round(health_score, 1),
            "severity_counts": dict(severity_counts),
            "type_counts": dict(type_counts),
            "worst_files": file_scores[:20],
            "debts": all_debts[:50],  # 最多返回50个债务项
            "duplications_summary": {
                "count": dup_result.get("duplications_found", 0),
                "duplicated_lines": dup_result.get("total_duplicated_lines", 0),
            },
        }
    
    except Exception as e:
        return {"error": str(e), "debts": []}