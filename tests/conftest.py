import ast
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "streamlit_app.py"


@pytest.fixture(scope="session")
def app_src():
    return APP.read_text(encoding="utf-8")


@pytest.fixture(scope="session")
def helpers(app_src):
    """num и pval из приложения без запуска Streamlit: компилируем только эти функции."""
    tree = ast.parse(app_src)
    funcs = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in ("num", "pval")]
    ns = {}
    exec(compile(ast.Module(body=funcs, type_ignores=[]), str(APP), "exec"), ns)
    return ns
