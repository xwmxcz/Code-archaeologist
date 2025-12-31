#!/usr/bin/env python
"""
代码考古学家 - 运行入口
功能描述: 提供命令行入口点
"""

import sys
from pathlib import Path

# 添加src目录到路径
src_path = Path(__file__).parent / "src"
sys.path.insert(0, str(src_path))

from src.main import main

if __name__ == "__main__":
    main()