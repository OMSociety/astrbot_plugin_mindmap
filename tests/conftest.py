import json
import sys
from pathlib import Path

import pytest

_REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_REPO_ROOT.parent))  # 使 astrbot_plugin_mindmap 以包形式可导入


@pytest.fixture
def plugin_config() -> dict:
    """按宿主加载逻辑，用 _conf_schema.json 声明的默认值填充插件配置。"""
    schema = json.loads((_REPO_ROOT / "_conf_schema.json").read_text(encoding="utf-8"))
    return {key: spec["default"] for key, spec in schema.items()}
