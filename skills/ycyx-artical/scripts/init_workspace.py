"""为独立使用的玉柴研学技能准备写作目录。"""
import argparse
from pathlib import Path
from shutil import copytree, ignore_patterns

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("directory", type=Path)
target = parser.parse_args().directory.resolve()
source = Path(__file__).resolve().parents[1]
if target == source or source in target.parents:
    parser.error("请选择技能包以外的写作目录")
if target.is_dir() and any(target.iterdir()):
    target = target / "玉柴研学文案"
if target.exists() and (not target.is_dir() or any(target.iterdir())):
    parser.error("目标目录已有内容，请指定新的写作目录或使用已有项目")
copytree(source, target, dirs_exist_ok=True,
         ignore=ignore_patterns(".git", "__pycache__", "*.pyc", "agents", "PUSH.md"))
print(target)
