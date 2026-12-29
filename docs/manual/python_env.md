# Python 环境与依赖缺失排查

## 现象
运行脚本时提示 `ModuleNotFoundError: No module named xxx`，或 `pip install` 后仍然报错。

## 排查步骤
1. 确认当前使用的解释器：在项目目录执行 `python -c "import sys; print(sys.executable)"`，核对是否指向虚拟环境（.venv）目录。
2. 查看是否处于虚拟环境：命令行前缀出现 `(venv)` 或 `.venv`，否则先执行激活脚本（Windows：`.venv\Scripts\activate`）。
3. 在同一解释器下安装依赖：`python -m pip install -r requirements.txt`，避免 pip 与解释器不一致。
4. 核对依赖是否安装成功：`python -m pip show 包名`，看不到即未安装到当前环境。
5. 多版本 Python 冲突时，用 `py -0` 列出已安装版本，用 `py -3.12 -m pip install 包名` 指定版本安装。

## 建议
- 项目固定使用虚拟环境，并在 README 记录 Python 版本。
- 依赖变更后重新生成 requirements.txt 并及时同步团队。
