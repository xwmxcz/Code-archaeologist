
"""
AST分析工具
功能描述: 提供代码结构分析、依赖提取、函数/类解析的LangChain工具
"""

from typing import Optional, List, Dict, Any, Set
from pathlib import Path
from collections import defaultdict
import os
import re
import ast

from langchain_core.tools import tool

from ..models.dependency import Dependency, DependencyType
from ..models.code_file import CodeFile
from ..utils.config import get_config


# 语言扩展名映射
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


class PythonASTAnalyzer(ast.NodeVisitor):
    """
    功能描述: Python AST分析器，用于提取代码结构信息
    """
    
    def __init__(self, source_code: str):
        """
        功能描述: 初始化分析器
        Args:
            source_code: Python源代码
        """
        self.source_code = source_code
        self.lines = source_code.split("\n")
        
        # 收集的信息
        self.imports = []
        self.from_imports = []
        self.classes = []
        self.functions = []
        self.global_variables = []
        self.decorators = []
        self.docstrings = []
        self.calls = []
        
    def analyze(self) -> Dict[str, Any]:
        """
        功能描述: 执行AST分析
        Returns:
            Dict: 分析结果
        """
        try:
            tree = ast.parse(self.source_code)
            self.visit(tree)
            
            return {
                "imports": self.imports,
                "from_imports": self.from_imports,
                "classes": self.classes,
                "functions": self.functions,
                "global_variables": self.global_variables,
                "decorators": list(set(self.decorators)),
                "calls": self.calls[:100],  # 限制调用数量
            }
        except SyntaxError as e:
            return {
                "error": f"Syntax error: {e}",
                "line": e.lineno,
            }
    
    def visit_Import(self, node: ast.Import):
        """处理import语句"""
        for alias in node.names:
            self.imports.append({
                "module": alias.name,
                "alias": alias.asname,
                "line": node.lineno,
            })
        self.generic_visit(node)
    
    def visit_ImportFrom(self, node: ast.ImportFrom):
        """处理from...import语句"""
        module = node.module or ""
        for alias in node.names:
            self.from_imports.append({
                "module": module,
                "name": alias.name,
                "alias": alias.asname,
                "line": node.lineno,
                "level": node.level,  # 相对导入级别
            })
        self.generic_visit(node)
    
    def visit_ClassDef(self, node: ast.ClassDef):
        """处理类定义"""
        # 获取基类
        bases = []
        for base in node.bases:
            if isinstance(base, ast.Name):
                bases.append(base.id)
            elif isinstance(base, ast.Attribute):
                bases.append(f"{self._get_attribute_name(base)}")
        
        # 获取装饰器
        decorators = []
        for dec in node.decorator_list:
            if isinstance(dec, ast.Name):
                decorators.append(dec.id)
            elif isinstance(dec, ast.Call) and isinstance(dec.func, ast.Name):
                decorators.append(dec.func.id)
            elif isinstance(dec, ast.Attribute):
                decorators.append(self._get_attribute_name(dec))
        
        # 获取方法
        methods = []
        for item in node.body:
            if isinstance(item, ast.FunctionDef) or isinstance(item, ast.AsyncFunctionDef):
                methods.append({
                    "name": item.name,
                    "line": item.lineno,
                    "is_async": isinstance(item, ast.AsyncFunctionDef),
                    "is_private": item.name.startswith("_"),
                    "is_magic": item.name.startswith("__") and item.name.endswith("__"),
                })
        
        # 获取类属性
        attributes = []
        for item in node.body:
            if isinstance(item, ast.Assign):
                for target in item.targets:
                    if isinstance(target, ast.Name):
                        attributes.append(target.id)
        
        # 获取文档字符串
        docstring = ast.get_docstring(node)
        
        self.classes.append({
            "name": node.name,
            "line": node.lineno,
            "end_line": node.end_lineno,
            "bases": bases,
            "decorators": decorators,
            "methods": methods,
            "attributes": attributes,
            "docstring": docstring[:500] if docstring else None,
            "method_count": len(methods),
        })
        
        self.decorators.extend(decorators)
        self.generic_visit(node)
    
    def visit_FunctionDef(self, node: ast.FunctionDef):
        """处理函数定义"""
        self._process_function(node, is_async=False)
    
    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef):
        """处理异步函数定义"""
        self._process_function(node, is_async=True)
    
    def _process_function(self, node, is_async: bool):
        """
        功能描述: 处理函数/方法定义
        Args:
            node: AST节点
            is_async: 是否是异步函数
        """
        # 检查是否是顶层函数（不在类中）
        # 通过检查父节点来判断
        
        # 获取参数
        args = []
        for arg in node.args.args:
            args.append({
                "name": arg.arg,
                "annotation": self._get_annotation(arg.annotation),
            })
        
        # 获取装饰器
        decorators = []
        for dec in node.decorator_list:
            if isinstance(dec, ast.Name):
                decorators.append(dec.id)
            elif isinstance(dec, ast.Call) and isinstance(dec.func, ast.Name):
                decorators.append(dec.func.id)
            elif isinstance(dec, ast.Attribute):
                decorators.append(self._get_attribute_name(dec))
        
        # 获取返回类型注解
        return_annotation = self._get_annotation(node.returns)
        
        # 获取文档字符串
        docstring = ast.get_docstring(node)
        
        self.functions.append({
            "name": node.name,
            "line": node.lineno,
            "end_line": node.end_lineno,
            "is_async": is_async,
            "is_private": node.name.startswith("_"),
            "is_magic": node.name.startswith("__") and node.name.endswith("__"),
            "args": args,
            "arg_count": len(args),
            "decorators": decorators,
            "return_annotation": return_annotation,
            "docstring": docstring[:500] if docstring else None,
            "has_docstring": docstring is not None,
        })
        
        self.decorators.extend(decorators)
        self.generic_visit(node)
    
    def visit_Assign(self, node: ast.Assign):
        """处理赋值语句（全局变量）"""
        # 只处理模块级别的赋值
        for target in node.targets:
            if isinstance(target, ast.Name):
                # 检查是否是常量（全大写）
                is_constant = target.id.isupper()
                self.global_variables.append({
                    "name": target.id,
                    "line": node.lineno,
                    "is_constant": is_constant,
                })
        self.generic_visit(node)
    
    def visit_Call(self, node: ast.Call):
        """处理函数调用"""
        call_name = None
        if isinstance(node.func, ast.Name):
            call_name = node.func.id
        elif isinstance(node.func, ast.Attribute):
            call_name = self._get_attribute_name(node.func)
        
        if call_name:
            self.calls.append({
                "name": call_name,
                "line": node.lineno,
            })
        
        self.generic_visit(node)
    
    def _get_attribute_name(self, node: ast.Attribute) -> str:
        """
        功能描述: 获取属性访问的完整名称
        Args:
            node: Attribute节点
        Returns:
            str: 完整名称
        """
        parts = []
        current = node
        while isinstance(current, ast.Attribute):
            parts.append(current.attr)
            current = current.value
        if isinstance(current, ast.Name):
            parts.append(current.id)
        return ".".join(reversed(parts))
    
    def _get_annotation(self, node) -> Optional[str]:
        """
        功能描述: 获取类型注解的字符串表示
        Args:
            node: 注解节点
        Returns:
            str: 注解字符串
        """
        if node is None:
            return None
        if isinstance(node, ast.Name):
            return node.id
        if isinstance(node, ast.Constant):
            return str(node.value)
        if isinstance(node, ast.Subscript):
            return ast.unparse(node) if hasattr(ast, 'unparse') else str(node)
        if isinstance(node, ast.Attribute):
            return self._get_attribute_name(node)
        return None


@tool
def analyze_python_file(file_path: str) -> Dict[str, Any]:
    """
    功能描述: 分析Python文件的AST结构，提取类、函数、导入等信息
    
    Args:
        file_path: Python文件路径
    
    Returns:
        包含代码结构信息的字典
    """
    try:
        content = _read_file_content(file_path)
        if content is None:
            return {"error": f"Cannot read file: {file_path}"}
        
        analyzer = PythonASTAnalyzer(content)
        result = analyzer.analyze()
        
        result["file_path"] = file_path
        result["language"] = "python"
        result["total_lines"] = len(content.split("\n"))
        
        # 计算统计信息
        result["stats"] = {
            "import_count": len(result.get("imports", [])) + len(result.get("from_imports", [])),
            "class_count": len(result.get("classes", [])),
            "function_count": len(result.get("functions", [])),
            "global_var_count": len(result.get("global_variables", [])),
        }
        
        return result
    
    except Exception as e:
        return {"error": str(e), "file_path": file_path}


@tool
def extract_dependencies(file_path: str) -> Dict[str, Any]:
    """
    功能描述: 从代码文件中提取依赖关系
    
    Args:
        file_path: 代码文件路径
    
    Returns:
        包含依赖信息的字典
    """
    try:
        content = _read_file_content(file_path)
        if content is None:
            return {"error": f"Cannot read file: {file_path}"}
        
        language = _get_language(file_path)
        dependencies = []
        
        if language == "python":
            # 使用AST分析Python依赖
            analyzer = PythonASTAnalyzer(content)
            result = analyzer.analyze()
            
            # 处理import语句
            for imp in result.get("imports", []):
                module = imp["module"]
                # 判断是否是标准库
                is_stdlib = _is_python_stdlib(module.split(".")[0])
                
                dependencies.append({
                    "name": module,
                    "type": "stdlib" if is_stdlib else "external",
                    "import_type": "import",
                    "line": imp["line"],
                    "alias": imp["alias"],
                })
            
            # 处理from...import语句
            for imp in result.get("from_imports", []):
                module = imp["module"]
                is_stdlib = _is_python_stdlib(module.split(".")[0]) if module else False
                is_relative = imp["level"] > 0
                
                dependencies.append({
                    "name": f"{module}.{imp['name']}" if module else imp["name"],
                    "type": "relative" if is_relative else ("stdlib" if is_stdlib else "external"),
                    "import_type": "from_import",
                    "line": imp["line"],
                    "alias": imp["alias"],
                    "level": imp["level"],
                })
        
        elif language in ("javascript", "typescript"):
            # 使用正则表达式分析JS/TS依赖
            # import语句
            import_pattern = r'import\s+(?:{[^}]+}|\*\s+as\s+\w+|\w+)\s+from\s+[\'"]([^\'"]+)[\'"]'
            for match in re.finditer(import_pattern, content):
                module = match.group(1)
                line = content[:match.start()].count("\n") + 1
                
                is_relative = module.startswith(".")
                is_node_module = not is_relative and not module.startswith("@")
                
                dependencies.append({
                    "name": module,
                    "type": "relative" if is_relative else "external",
                    "import_type": "es_import",
                    "line": line,
                })
            
            # require语句
            require_pattern = r'(?:const|let|var)\s+(?:{[^}]+}|\w+)\s*=\s*require\s*\([\'"]([^\'"]+)[\'"]\)'
            for match in re.finditer(require_pattern, content):
                module = match.group(1)
                line = content[:match.start()].count("\n") + 1
                
                is_relative = module.startswith(".")
                
                dependencies.append({
                    "name": module,
                    "type": "relative" if is_relative else "external",
                    "import_type": "require",
                    "line": line,
                })
        
        elif language == "go":
            # Go import语句
            import_pattern = r'import\s+(?:\(\s*([^)]+)\s*\)|"([^"]+)")'
            for match in re.finditer(import_pattern, content):
                if match.group(1):
                    # 多行import
                    imports_block = match.group(1)
                    for imp_match in re.finditer(r'"([^"]+)"', imports_block):
                        module = imp_match.group(1)
                        dependencies.append({
                            "name": module,
                            "type": "stdlib" if not "/" in module else "external",
                            "import_type": "go_import",
                        })
                else:
                    # 单行import
                    module = match.group(2)
                    dependencies.append({
                        "name": module,
                        "type": "stdlib" if not "/" in module else "external",
                        "import_type": "go_import",
                    })
        
        elif language == "java":
            # Java import语句
            import_pattern = r'import\s+(static\s+)?([a-zA-Z_][\w.]*(?:\.\*)?)\s*;'
            for match in re.finditer(import_pattern, content):
                is_static = match.group(1) is not None
                module = match.group(2)
                line = content[:match.start()].count("\n") + 1
                
                is_java_stdlib = module.startswith("java.") or module.startswith("javax.")
                
                dependencies.append({
                    "name": module,
                    "type": "stdlib" if is_java_stdlib else "external",
                    "import_type": "static_import" if is_static else "import",
                    "line": line,
                })
        
        # 统计
        type_counts = defaultdict(int)
        for dep in dependencies:
            type_counts[dep["type"]] += 1
        
        return {
            "file_path": file_path,
            "language": language,
            "dependency_count": len(dependencies),
            "type_counts": dict(type_counts),
            "dependencies": dependencies,
        }
    
    except Exception as e:
        return {"error": str(e), "file_path": file_path}


def _is_python_stdlib(module_name: str) -> bool:
    """
    功能描述: 判断是否是Python标准库模块
    Args:
        module_name: 模块名
    Returns:
        bool: 是否是标准库
    """
    # 常见的Python标准库模块
    stdlib_modules = {
        "abc", "aifc", "argparse", "array", "ast", "asynchat", "asyncio",
        "asyncore", "atexit", "audioop", "base64", "bdb", "binascii",
        "binhex", "bisect", "builtins", "bz2", "calendar", "cgi", "cgitb",
        "chunk", "cmath", "cmd", "code", "codecs", "codeop", "collections",
        "colorsys", "compileall", "concurrent", "configparser", "contextlib",
        "contextvars", "copy", "copyreg", "cProfile", "crypt", "csv",
        "ctypes", "curses", "dataclasses", "datetime", "dbm", "decimal",
        "difflib", "dis", "distutils", "doctest", "email", "encodings",
        "enum", "errno", "faulthandler", "fcntl", "filecmp", "fileinput",
        "fnmatch", "fractions", "ftplib", "functools", "gc", "getopt",
        "getpass", "gettext", "glob", "graphlib", "grp", "gzip", "hashlib",
        "heapq", "hmac", "html", "http", "idlelib", "imaplib", "imghdr",
        "imp", "importlib", "inspect", "io", "ipaddress", "itertools",
        "json", "keyword", "lib2to3", "linecache", "locale", "logging",
        "lzma", "mailbox", "mailcap", "marshal", "math", "mimetypes",
        "mmap", "modulefinder", "multiprocessing", "netrc", "nis",
        "nntplib", "numbers", "operator", "optparse", "os", "ossaudiodev",
        "pathlib", "pdb", "pickle", "pickletools", "pipes", "pkgutil",
        "platform", "plistlib", "poplib", "posix", "posixpath", "pprint",
        "profile", "pstats", "pty", "pwd", "py_compile", "pyclbr",
        "pydoc", "queue", "quopri", "random", "re", "readline", "reprlib",
        "resource", "rlcompleter", "runpy", "sched", "secrets", "select",
        "selectors", "shelve", "shlex", "shutil", "signal", "site",
        "smtpd", "smtplib", "sndhdr", "socket", "socketserver", "spwd",
        "sqlite3", "ssl", "stat", "statistics", "string", "stringprep",
        "struct", "subprocess", "sunau", "symtable", "sys", "sysconfig",
        "syslog", "tabnanny", "tarfile", "telnetlib", "tempfile", "termios",
        "test", "textwrap", "threading", "time", "timeit", "tkinter",
        "token", "tokenize", "trace", "traceback", "tracemalloc", "tty",
        "turtle", "turtledemo", "types", "typing", "unicodedata", "unittest",
        "urllib", "uu", "uuid", "venv", "warnings", "wave", "weakref",
        "webbrowser", "winreg", "winsound", "wsgiref", "xdrlib", "xml",
        "xmlrpc", "zipapp", "zipfile", "zipimport", "zlib", "zoneinfo",
    }
    return module_name in stdlib_modules


@tool
def analyze_code_structure(
    directory: str,
    file_extensions: Optional[List[str]] = None,
    max_files: int = 100,
) -> Dict[str, Any]:
    """
    功能描述: 分析目录的代码结构，提取模块、类、函数的层次关系
    
    Args:
        directory: 目录路径
        file_extensions: 要分析的文件扩展名列表
        max_files: 最大分析文件数
    
    Returns:
        包含代码结构信息的字典
    """
    try:
        if file_extensions is None:
            file_extensions = [".py"]  # 默认只分析Python文件
        
        # 收集代码文件
        code_files = []
        for root, dirs, files in os.walk(directory):
            # 跳过常见的非代码目录
            dirs[:] = [d for d in dirs if d not in {
                ".git", "node_modules", "__pycache__", ".venv", "venv",
                "dist", "build", ".idea", ".vscode", "vendor", ".tox",
                "eggs", "*.egg-info",
            }]
            
            for file in files:
                if any(file.endswith(ext) for ext in file_extensions):
                    code_files.append(os.path.join(root, file))
        
        # 限制文件数量
        code_files = code_files[:max_files]
        
        # 分析每个文件
        modules = []
        all_classes = []
        all_functions = []
        all_imports = []
        
        for file_path in code_files:
            rel_path = os.path.relpath(file_path, directory)
            language = _get_language(file_path)
            
            if language == "python":
                result = analyze_python_file.invoke({"file_path": file_path})
                
                if "error" not in result:
                    # 模块信息
                    module_name = rel_path.replace(os.sep, ".").replace(".py", "")
                    modules.append({
                        "name": module_name,
                        "path": rel_path,
                        "classes": [c["name"] for c in result.get("classes", [])],
                        "functions": [f["name"] for f in result.get("functions", [])],
                        "import_count": result.get("stats", {}).get("import_count", 0),
                    })
                    
                    # 类信息
                    for cls in result.get("classes", []):
                        all_classes.append({
                            "name": cls["name"],
                            "module": module_name,
                            "path": rel_path,
                            "bases": cls.get("bases", []),
                            "method_count": cls.get("method_count", 0),
                            "line": cls.get("line"),
                        })
                    
                    # 函数信息
                    for func in result.get("functions", []):
                        all_functions.append({
                            "name": func["name"],
                            "module": module_name,
                            "path": rel_path,
                            "is_async": func.get("is_async", False),
                            "arg_count": func.get("arg_count", 0),
                            "has_docstring": func.get("has_docstring", False),
                            "line": func.get("line"),
                        })
                    
                    # 导入信息
                    for imp in result.get("imports", []) + result.get("from_imports", []):
                        all_imports.append({
                            "module": module_name,
                            "imported": imp.get("module", imp.get("name", "")),
                        })
        
        # 构建模块依赖图
        module_dependencies = defaultdict(set)
        for imp in all_imports:
            from_module = imp["module"]
            to_module = imp["imported"].split(".")[0]
            if from_module != to_module:
                module_dependencies[from_module].add(to_module)
        
        # 计算统计信息
        stats = {
            "total_files": len(code_files),
            "total_modules": len(modules),
            "total_classes": len(all_classes),
            "total_functions": len(all_functions),
            "avg_methods_per_class": round(
                sum(c["method_count"] for c in all_classes) / len(all_classes), 2
            ) if all_classes else 0,
            "functions_with_docstring": sum(1 for f in all_functions if f["has_docstring"]),
            "async_functions": sum(1 for f in all_functions if f["is_async"]),
        }
        
        return {
            "directory": directory,
            "stats": stats,
            "modules": modules,
            "classes": all_classes[:100],  # 限制返回数量
            "functions": all_functions[:200],
            "module_dependencies": {k: list(v) for k, v in module_dependencies.items()},
        }
    
    except Exception as e:
        return {"error": str(e), "directory": directory}


@tool
def find_function_callers(
    directory: str,
    function_name: str,
    file_extensions: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    功能描述: 查找调用指定函数的所有位置
    
    Args:
        directory: 目录路径
        function_name: 要查找的函数名
        file_extensions: 要搜索的文件扩展名列表
    
    Returns:
        包含调用位置信息的字典
    """
    try:
        if file_extensions is None:
            file_extensions = list(LANGUAGE_EXTENSIONS.keys())
        
        callers = []
        
        for root, dirs, files in os.walk(directory):
            dirs[:] = [d for d in dirs if d not in {
                ".git", "node_modules", "__pycache__", ".venv", "venv",
                "dist", "build", ".idea", ".vscode", "vendor",
            }]
            
            for file in files:
                if any(file.endswith(ext) for ext in file_extensions):
                    file_path = os.path.join(root, file)
                    content = _read_file_content(file_path)
                    
                    if content is None:
                        continue
                    
                    rel_path = os.path.relpath(file_path, directory)
                    language = _get_language(file_path)
                    
                    # 使用正则表达式查找函数调用
                    # 匹配 function_name( 或 .function_name(
                    pattern = rf'(?:^|[^\w.])({re.escape(function_name)})\s*\('
                    
                    for i, line in enumerate(content.split("\n")):
                        if re.search(pattern, line):
                            # 获取上下文
                            lines = content.split("\n")
                            start = max(0, i - 2)
                            end = min(len(lines), i + 3)
                            context = "\n".join(lines[start:end])
                            
                            callers.append({
                                "file": rel_path,
                                "line": i + 1,
                                "language": language,
                                "code": line.strip(),
                                "context": context,
                            })
        
        return {
            "function_name": function_name,
            "caller_count": len(callers),
            "callers": callers[:100],  # 限制返回数量
        }
    
    except Exception as e:
        return {"error": str(e), "function_name": function_name}


@tool
def find_class_hierarchy(
    directory: str,
    class_name: Optional[str] = None,
) -> Dict[str, Any]:
    """
    功能描述: 分析类的继承层次结构
    
    Args:
        directory: 目录路径
        class_name: 可选，指定要分析的类名，不指定则分析所有类
    
    Returns:
        包含类继承关系的字典
    """
    try:
        # 收集所有Python文件
        code_files = []
        for root, dirs, files in os.walk(directory):
            dirs[:] = [d for d in dirs if d not in {
                ".git", "node_modules", "__pycache__", ".venv", "venv",
                "dist", "build", ".idea", ".vscode", "vendor",
            }]
            
            for file in files:
                if file.endswith(".py"):
                    code_files.append(os.path.join(root, file))
        
        # 收集所有类信息
        all_classes = {}
        
        for file_path in code_files:
            content = _read_file_content(file_path)
            if content is None:
                continue
            
            rel_path = os.path.relpath(file_path, directory)
            
            try:
                tree = ast.parse(content)
                
                for node in ast.walk(tree):
                    if isinstance(node, ast.ClassDef):
                        # 获取基类
                        bases = []
                        for base in node.bases:
                            if isinstance(base, ast.Name):
                                bases.append(base.id)
                            elif isinstance(base, ast.Attribute):
                                parts = []
                                current = base
                                while isinstance(current, ast.Attribute):
                                    parts.append(current.attr)
                                    current = current.value
                                if isinstance(current, ast.Name):
                                    parts.append(current.id)
                                bases.append(".".join(reversed(parts)))
                        
                        all_classes[node.name] = {
                            "name": node.name,
                            "file": rel_path,
                            "line": node.lineno,
                            "bases": bases,
                            "children": [],
                        }
            except SyntaxError:
                continue
        
        # 构建继承关系
        for cls_name, cls_info in all_classes.items():
            for base in cls_info["bases"]:
                if base in all_classes:
                    all_classes[base]["children"].append(cls_name)
        
        # 如果指定了类名，只返回相关的层次结构
        if class_name:
            if class_name not in all_classes:
                return {
                    "error": f"Class '{class_name}' not found",
                    "available_classes": list(all_classes.keys())[:50],
                }
            
            # 获取祖先
            ancestors = []
            current = class_name
            visited = set()
            while current in all_classes and current not in visited:
                visited.add(current)
                for base in all_classes[current]["bases"]:
                    if base in all_classes:
                        ancestors.append(base)
                        current = base
                        break
                else:
                    break
            
            # 获取后代
            def get_descendants(name: str, depth: int = 0) -> List[Dict]:
                if depth > 10:  # 防止无限递归
                    return []
                result = []
                for child in all_classes.get(name, {}).get("children", []):
                    result.append({
                        "name": child,
                        "depth": depth + 1,
                        "children": get_descendants(child, depth + 1),
                    })
                return result
            
            descendants = get_descendants(class_name)
            
            return {
                "class_name": class_name,
                "file": all_classes[class_name]["file"],
                "line": all_classes[class_name]["line"],
                "bases": all_classes[class_name]["bases"],
                "ancestors": ancestors,
                "descendants": descendants,
                "children": all_classes[class_name]["children"],
            }
        
        # 返回所有类的层次结构
        # 找出根类（没有在项目中定义的基类）
        root_classes = []
        for cls_name, cls_info in all_classes.items():
            has_internal_base = any(base in all_classes for base in cls_info["bases"])
            if not has_internal_base:
                root_classes.append(cls_name)
        
        return {
            "total_classes": len(all_classes),
            "root_classes": root_classes,
            "classes": list(all_classes.values())[:100],
        }
    
    except Exception as e:
        return {"error": str(e), "directory": directory}


@tool
def get_function_signature(
    file_path: str,
    function_name: str,
) -> Dict[str, Any]:
    """
    功能描述: 获取函数的详细签名信息
    
    Args:
        file_path: 文件路径
        function_name: 函数名
    
    Returns:
        包含函数签名信息的字典
    """
    try:
        content = _read_file_content(file_path)
        if content is None:
            return {"error": f"Cannot read file: {file_path}"}
        
        language = _get_language(file_path)
        
        if language == "python":
            try:
                tree = ast.parse(content)
                
                for node in ast.walk(tree):
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        if node.name == function_name:
                            # 获取参数
                            args = []
                            defaults = node.args.defaults
                            num_defaults = len(defaults)
                            num_args = len(node.args.args)
                            
                            for i, arg in enumerate(node.args.args):
                                default_index = i - (num_args - num_defaults)
                                has_default = default_index >= 0
                                
                                arg_info = {
                                    "name": arg.arg,
                                    "annotation": None,
                                    "has_default": has_default,
                                }
                                
                                if arg.annotation:
                                    if hasattr(ast, 'unparse'):
                                        arg_info["annotation"] = ast.unparse(arg.annotation)
                                    elif isinstance(arg.annotation, ast.Name):
                                        arg_info["annotation"] = arg.annotation.id
                                
                                if has_default:
                                    default = defaults[default_index]
                                    if hasattr(ast, 'unparse'):
                                        arg_info["default"] = ast.unparse(default)
                                    elif isinstance(default, ast.Constant):
                                        arg_info["default"] = repr(default.value)
                                
                                args.append(arg_info)
                            
                            # *args
                            if node.args.vararg:
                                args.append({
                                    "name": f"*{node.args.vararg.arg}",
                                    "is_vararg": True,
                                })
                            
                            # **kwargs
                            if node.args.kwarg:
                                args.append({
                                    "name": f"**{node.args.kwarg.arg}",
                                    "is_kwarg": True,
                                })
                            
                            # 返回类型
                            return_annotation = None
                            if node.returns:
                                if hasattr(ast, 'unparse'):
                                    return_annotation = ast.unparse(node.returns)
                                elif isinstance(node.returns, ast.Name):
                                    return_annotation = node.returns.id
                            
                            # 装饰器
                            decorators = []
                            for dec in node.decorator_list:
                                if hasattr(ast, 'unparse'):
                                    decorators.append(ast.unparse(dec))
                                elif isinstance(dec, ast.Name):
                                    decorators.append(dec.id)
                            
                            # 文档字符串
                            docstring = ast.get_docstring(node)
                            
                            # 获取源代码
                            lines = content.split("\n")
                            source_lines = lines[node.lineno - 1:node.end_lineno]
                            source = "\n".join(source_lines)
                            
                            return {
                                "name": function_name,
                                "file_path": file_path,
                                "line": node.lineno,
                                "end_line": node.end_lineno,
                                "is_async": isinstance(node, ast.AsyncFunctionDef),
                                "args": args,
                                "return_annotation": return_annotation,
                                "decorators": decorators,
                                "docstring": docstring,
                                "source": source[:2000],  # 限制源代码长度
                            }
                
                return {"error": f"Function '{function_name}' not found in {file_path}"}
            
            except SyntaxError as e:
                return {"error": f"Syntax error: {e}"}
        
        else:
            return {"error": f"Language '{language}' not supported for signature extraction"}
    
    except Exception as e:
        return {"error": str(e), "file_path": file_path, "function_name": function_name}