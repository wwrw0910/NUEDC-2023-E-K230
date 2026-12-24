# -*- coding: utf-8 -*-
"""
TF 卡部署一键打包脚本（在电脑端运行）

作用：
由于 K230 脱机运行时会将 TF 卡根目录下的全部 .py 文件直接平铺加载，
本脚本把 src/lib/ 中的公共驱动与红/绿各自业务代码分别打包合并到：
  - dist/red_sd/   （复制全部文件到红光 K230 的 TF 卡根目录）
  - dist/green_sd/ （复制全部文件到绿光 K230 的 TF 卡根目录）

运行命令：
    python src/export_sd.py
"""

from pathlib import Path
import shutil


ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
LIB_DIR = SRC / "lib"
DIST = ROOT / "dist"


def export_bundle(src_dir_name, out_dir_name):
    """将公共库与指定系统源码合并输出到扁平化目录。"""
    target = DIST / out_dir_name
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True, exist_ok=True)

    for folder in (LIB_DIR, SRC / src_dir_name):
        for py_file in sorted(folder.glob("*.py")):
            shutil.copy2(py_file, target / py_file.name)

    files = [p.name for p in sorted(target.glob("*.py"))]
    print("[OK] 已生成 {} -> {}".format(target, ", ".join(files)))


def main():
    export_bundle("red_target", "red_sd")
    export_bundle("green_tracker", "green_sd")
    print("\n下一步：请分别将 dist/red_sd/ 和 dist/green_sd/ 里的所有文件复制到两块 K230 的 TF 卡根目录。")


if __name__ == "__main__":
    main()
