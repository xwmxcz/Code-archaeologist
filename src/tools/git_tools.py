"""
Git分析工具
功能描述: 提供Git仓库分析的LangChain工具
"""

from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta
from pathlib import Path
from collections import defaultdict

from langchain_core.tools import tool

try:
    import git
    from git import Repo, Commit as GitCommit
    GIT_AVAILABLE = True
except ImportError:
    GIT_AVAILABLE = False

from ..models.commit import Commit, ChangeType, FileChange
from ..utils.config import get_config


def _ensure_git_available():
    """
    功能描述: 确保GitPython可用
    """
    if not GIT_AVAILABLE:
        raise ImportError("gitpython is not installed. Please install it with: pip install gitpython")


def _get_repo(repo_path: str) -> "Repo":
    """
    功能描述: 获取Git仓库对象
    Args:
        repo_path: 仓库路径
    Returns:
        Repo: Git仓库对象
    """
    _ensure_git_available()
    return Repo(repo_path)


@tool
def analyze_git_history(
    repo_path: str,
    since: Optional[str] = None,
    until: Optional[str] = None,
    max_commits: int = 500,
) -> Dict[str, Any]:
    """
    功能描述: 分析Git仓库的提交历史，获取提交统计、贡献者信息和时间线
    
    Args:
        repo_path: Git仓库路径
        since: 开始日期 (YYYY-MM-DD格式)，可选
        until: 结束日期 (YYYY-MM-DD格式)，可选
        max_commits: 最大分析提交数量，默认500
    
    Returns:
        包含提交统计、贡献者信息、时间线的字典
    """
    try:
        repo = _get_repo(repo_path)
        
        # 构建git log参数
        kwargs = {"max_count": max_commits}
        if since:
            kwargs["since"] = since
        if until:
            kwargs["until"] = until
        
        commits_data = []
        contributors = defaultdict(lambda: {"commits": 0, "insertions": 0, "deletions": 0})
        monthly_stats = defaultdict(lambda: {"commits": 0, "insertions": 0, "deletions": 0})
        
        for commit in repo.iter_commits(**kwargs):
            # 提取提交信息
            commit_date = datetime.fromtimestamp(commit.committed_date)
            
            # 计算变更统计
            try:
                stats = commit.stats.total
                insertions = stats.get("insertions", 0)
                deletions = stats.get("deletions", 0)
                files_changed = stats.get("files", 0)
            except Exception:
                insertions = 0
                deletions = 0
                files_changed = 0
            
            # 检测变更类型
            change_type = Commit.detect_change_type(commit.message)
            
            commit_info = {
                "hash": commit.hexsha,
                "short_hash": commit.hexsha[:7],
                "author": commit.author.name,
                "author_email": commit.author.email,
                "date": commit_date.isoformat(),
                "message": commit.message.strip(),
                "files_changed": files_changed,
                "insertions": insertions,
                "deletions": deletions,
                "change_type": change_type.value,
            }
            commits_data.append(commit_info)
            
            # 更新贡献者统计
            author = commit.author.name
            contributors[author]["commits"] += 1
            contributors[author]["insertions"] += insertions
            contributors[author]["deletions"] += deletions
            contributors[author]["email"] = commit.author.email
            contributors[author]["last_commit"] = max(
                contributors[author].get("last_commit", ""),
                commit_date.isoformat()
            )
            
            # 更新月度统计
            month_key = commit_date.strftime("%Y-%m")
            monthly_stats[month_key]["commits"] += 1
            monthly_stats[month_key]["insertions"] += insertions
            monthly_stats[month_key]["deletions"] += deletions
        
        # 排序贡献者
        sorted_contributors = sorted(
            [{"name": k, **v} for k, v in contributors.items()],
            key=lambda x: x["commits"],
            reverse=True
        )
        
        # 排序月度统计
        sorted_monthly = sorted(monthly_stats.items())
        
        return {
            "total_commits": len(commits_data),
            "commits": commits_data[:100],  # 只返回前100个提交的详情
            "contributors": sorted_contributors,
            "contributors_count": len(sorted_contributors),
            "monthly_timeline": [{"month": k, **v} for k, v in sorted_monthly],
            "date_range": {
                "earliest": commits_data[-1]["date"] if commits_data else None,
                "latest": commits_data[0]["date"] if commits_data else None,
            },
        }
    
    except Exception as e:
        return {"error": str(e), "commits": [], "contributors": []}


@tool
def get_file_blame(repo_path: str, file_path: str) -> Dict[str, Any]:
    """
    功能描述: 获取文件的blame信息，追踪每行代码的作者和最后修改时间
    
    Args:
        repo_path: Git仓库路径
        file_path: 文件相对路径
    
    Returns:
        包含每行作者信息和统计的字典
    """
    try:
        repo = _get_repo(repo_path)
        
        # 获取blame信息
        blame_data = repo.blame("HEAD", file_path)
        
        lines_info = []
        author_stats = defaultdict(lambda: {"lines": 0, "commits": set()})
        
        line_number = 1
        for commit, lines in blame_data:
            commit_date = datetime.fromtimestamp(commit.committed_date)
            author = commit.author.name
            
            for line in lines:
                lines_info.append({
                    "line": line_number,
                    "author": author,
                    "commit": commit.hexsha[:7],
                    "date": commit_date.isoformat(),
                    "content": line[:100] if line else "",  # 截断长行
                })
                
                author_stats[author]["lines"] += 1
                author_stats[author]["commits"].add(commit.hexsha)
                line_number += 1
        
        # 转换统计信息
        sorted_authors = sorted(
            [
                {
                    "author": k,
                    "lines": v["lines"],
                    "commits": len(v["commits"]),
                    "percentage": round(v["lines"] / len(lines_info) * 100, 2) if lines_info else 0,
                }
                for k, v in author_stats.items()
            ],
            key=lambda x: x["lines"],
            reverse=True
        )
        
        return {
            "file_path": file_path,
            "total_lines": len(lines_info),
            "authors": sorted_authors,
            "lines": lines_info[:500],  # 只返回前500行的详情
        }
    
    except Exception as e:
        return {"error": str(e), "file_path": file_path, "authors": []}


@tool
def find_major_changes(
    repo_path: str,
    threshold: int = 100,
    max_results: int = 50,
) -> Dict[str, Any]:
    """
    功能描述: 识别重大变更（大规模重构、架构变更等）
    
    Args:
        repo_path: Git仓库路径
        threshold: 变更行数阈值，超过此值视为重大变更，默认100
        max_results: 最大返回结果数，默认50
    
    Returns:
        包含重大变更列表的字典
    """
    try:
        repo = _get_repo(repo_path)
        
        major_changes = []
        
        for commit in repo.iter_commits(max_count=1000):
            try:
                stats = commit.stats.total
                total_changes = stats.get("insertions", 0) + stats.get("deletions", 0)
                
                if total_changes >= threshold:
                    commit_date = datetime.fromtimestamp(commit.committed_date)
                    change_type = Commit.detect_change_type(commit.message)
                    
                    # 获取变更的文件列表
                    changed_files = list(commit.stats.files.keys())[:20]  # 最多20个文件
                    
                    major_changes.append({
                        "hash": commit.hexsha,
                        "short_hash": commit.hexsha[:7],
                        "author": commit.author.name,
                        "date": commit_date.isoformat(),
                        "message": commit.message.strip()[:200],
                        "insertions": stats.get("insertions", 0),
                        "deletions": stats.get("deletions", 0),
                        "total_changes": total_changes,
                        "files_changed": stats.get("files", 0),
                        "changed_files": changed_files,
                        "change_type": change_type.value,
                        "is_merge": len(commit.parents) > 1,
                    })
                    
                    if len(major_changes) >= max_results:
                        break
            
            except Exception:
                continue
        
        # 按变更量排序
        major_changes.sort(key=lambda x: x["total_changes"], reverse=True)
        
        return {
            "total_found": len(major_changes),
            "threshold": threshold,
            "major_changes": major_changes,
        }
    
    except Exception as e:
        return {"error": str(e), "major_changes": []}


@tool
def get_contributor_stats(repo_path: str) -> Dict[str, Any]:
    """
    功能描述: 获取详细的贡献者统计信息，包括提交数、代码行数、活跃时间等
    
    Args:
        repo_path: Git仓库路径
    
    Returns:
        包含贡献者详细统计的字典
    """
    try:
        repo = _get_repo(repo_path)
        
        contributors = defaultdict(lambda: {
            "commits": 0,
            "insertions": 0,
            "deletions": 0,
            "files_touched": set(),
            "first_commit": None,
            "last_commit": None,
            "active_days": set(),
        })
        
        for commit in repo.iter_commits(max_count=2000):
            author = commit.author.name
            commit_date = datetime.fromtimestamp(commit.committed_date)
            
            try:
                stats = commit.stats.total
                insertions = stats.get("insertions", 0)
                deletions = stats.get("deletions", 0)
                files = list(commit.stats.files.keys())
            except Exception:
                insertions = 0
                deletions = 0
                files = []
            
            contributors[author]["commits"] += 1
            contributors[author]["insertions"] += insertions
            contributors[author]["deletions"] += deletions
            contributors[author]["files_touched"].update(files)
            contributors[author]["active_days"].add(commit_date.date().isoformat())
            contributors[author]["email"] = commit.author.email
            
            # 更新时间范围
            if contributors[author]["first_commit"] is None:
                contributors[author]["first_commit"] = commit_date.isoformat()
            contributors[author]["last_commit"] = commit_date.isoformat()
        
        # 转换为可序列化格式
        result = []
        for name, stats in contributors.items():
            result.append({
                "name": name,
                "email": stats.get("email", ""),
                "commits": stats["commits"],
                "insertions": stats["insertions"],
                "deletions": stats["deletions"],
                "total_changes": stats["insertions"] + stats["deletions"],
                "files_touched": len(stats["files_touched"]),
                "active_days": len(stats["active_days"]),
                "first_commit": stats["first_commit"],
                "last_commit": stats["last_commit"],
            })
        
        # 按提交数排序
        result.sort(key=lambda x: x["commits"], reverse=True)
        
        # 计算总体统计
        total_commits = sum(c["commits"] for c in result)
        total_insertions = sum(c["insertions"] for c in result)
        total_deletions = sum(c["deletions"] for c in result)
        
        return {
            "contributors_count": len(result),
            "total_commits": total_commits,
            "total_insertions": total_insertions,
            "total_deletions": total_deletions,
            "contributors": result,
        }
    
    except Exception as e:
        return {"error": str(e), "contributors": []}


@tool
def detect_code_fossils(
    repo_path: str,
    days_threshold: int = 365,
    min_lines: int = 50,
) -> Dict[str, Any]:
    """
    功能描述: 检测代码化石（长期未修改的代码文件）
    
    Args:
        repo_path: Git仓库路径
        days_threshold: 未修改天数阈值，默认365天
        min_lines: 最小代码行数，默认50行（忽略小文件）
    
    Returns:
        包含代码化石列表的字典
    """
    try:
        repo = _get_repo(repo_path)
        config = get_config()
        
        # 获取所有文件的最后修改时间
        file_last_modified = {}
        file_authors = defaultdict(set)
        
        for commit in repo.iter_commits(max_count=5000):
            commit_date = datetime.fromtimestamp(commit.committed_date)
            
            try:
                for file_path in commit.stats.files.keys():
                    if file_path not in file_last_modified:
                        file_last_modified[file_path] = {
                            "date": commit_date,
                            "commit": commit.hexsha[:7],
                            "author": commit.author.name,
                        }
                    file_authors[file_path].add(commit.author.name)
            except Exception:
                continue
        
        # 计算化石
        now = datetime.now()
        threshold_date = now - timedelta(days=days_threshold)
        fossils = []
        
        # 代码文件扩展名
        code_extensions = {
            ".py", ".js", ".ts", ".jsx", ".tsx", ".java", ".go", ".rs",
            ".c", ".cpp", ".h", ".hpp", ".cs", ".rb", ".php", ".swift",
            ".kt", ".scala", ".vue", ".svelte",
        }
        
        for file_path, info in file_last_modified.items():
            # 检查是否是代码文件
            ext = Path(file_path).suffix.lower()
            if ext not in code_extensions:
                continue
            
            # 检查文件是否仍然存在
            full_path = Path(repo_path) / file_path
            if not full_path.exists():
                continue
            
            # 检查是否超过阈值
            if info["date"] < threshold_date:
                days_since_modified = (now - info["date"]).days
                
                # 获取文件行数
                try:
                    with open(full_path, "r", encoding="utf-8", errors="ignore") as f:
                        lines = len(f.readlines())
                except Exception:
                    lines = 0
                
                if lines >= min_lines:
                    fossils.append({
                        "file_path": file_path,
                        "last_modified": info["date"].isoformat(),
                        "last_commit": info["commit"],
                        "last_author": info["author"],
                        "days_since_modified": days_since_modified,
                        "lines": lines,
                        "contributors_count": len(file_authors.get(file_path, set())),
                    })
        
        # 按未修改天数排序
        fossils.sort(key=lambda x: x["days_since_modified"], reverse=True)
        
        return {
            "threshold_days": days_threshold,
            "min_lines": min_lines,
            "fossils_count": len(fossils),
            "fossils": fossils[:100],  # 最多返回100个
        }
    
    except Exception as e:
        return {"error": str(e), "fossils": []}


@tool
def get_file_history(
    repo_path: str,
    file_path: str,
    max_commits: int = 100,
) -> Dict[str, Any]:
    """
    功能描述: 获取单个文件的完整修改历史
    
    Args:
        repo_path: Git仓库路径
        file_path: 文件相对路径
        max_commits: 最大返回提交数，默认100
    
    Returns:
        包含文件修改历史的字典
    """
    try:
        repo = _get_repo(repo_path)
        
        history = []
        total_insertions = 0
        total_deletions = 0
        authors = set()
        
        for commit in repo.iter_commits(paths=file_path, max_count=max_commits):
            commit_date = datetime.fromtimestamp(commit.committed_date)
            
            # 获取该文件在此提交中的变更
            try:
                file_stats = commit.stats.files.get(file_path, {})
                insertions = file_stats.get("insertions", 0)
                deletions = file_stats.get("deletions", 0)
            except Exception:
                insertions = 0
                deletions = 0
            
            change_type = Commit.detect_change_type(commit.message)
            
            history.append({
                "hash": commit.hexsha,
                "short_hash": commit.hexsha[:7],
                "author": commit.author.name,
                "date": commit_date.isoformat(),
                "message": commit.message.strip()[:200],
                "insertions": insertions,
                "deletions": deletions,
                "change_type": change_type.value,
            })
            
            total_insertions += insertions
            total_deletions += deletions
            authors.add(commit.author.name)
        
        # 计算文件年龄
        if history:
            first_commit_date = datetime.fromisoformat(history[-1]["date"])
            file_age_days = (datetime.now() - first_commit_date).days
        else:
            file_age_days = 0
        
        return {
            "file_path": file_path,
            "total_commits": len(history),
            "total_insertions": total_insertions,
            "total_deletions": total_deletions,
            "authors": list(authors),
            "authors_count": len(authors),
            "file_age_days": file_age_days,
            "history": history,
        }
    
    except Exception as e:
        return {"error": str(e), "file_path": file_path, "history": []}


# ==================== 辅助函数 ====================

def get_repo_info(repo_path: str) -> Dict[str, Any]:
    """
    功能描述: 获取仓库基本信息
    Args:
        repo_path: 仓库路径
    Returns:
        Dict: 仓库信息
    """
    try:
        repo = _get_repo(repo_path)
        
        # 获取当前分支
        try:
            current_branch = repo.active_branch.name
        except TypeError:
            current_branch = "HEAD"
        
        # 获取远程URL
        try:
            remote_url = repo.remotes.origin.url if repo.remotes else None
        except Exception:
            remote_url = None
        
        # 获取最新提交
        try:
            latest_commit = repo.head.commit
            latest_commit_info = {
                "hash": latest_commit.hexsha[:7],
                "message": latest_commit.message.strip()[:100],
                "author": latest_commit.author.name,
                "date": datetime.fromtimestamp(latest_commit.committed_date).isoformat(),
            }
        except Exception:
            latest_commit_info = None
        
        return {
            "path": repo_path,
            "current_branch": current_branch,
            "remote_url": remote_url,
            "latest_commit": latest_commit_info,
            "is_dirty": repo.is_dirty(),
        }
    
    except Exception as e:
        return {"error": str(e)}