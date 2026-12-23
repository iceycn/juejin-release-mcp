"""pytest 公共配置：让仓库源码（src/user_juejin）可直接被测试导入，无需先安装。"""

import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))
