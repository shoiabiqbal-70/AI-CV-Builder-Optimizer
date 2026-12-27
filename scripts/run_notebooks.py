"""Runs every notebook from top to bottom and saves what each cell printed: python -m scripts.run_notebooks

It uses the model set in .env, so the saved results are real. Give names to run only some, such as 05_fact_checker.
"""

import ast
import asyncio
import contextlib
import inspect
import io
import json
import os
import sys
from pathlib import Path

NOTEBOOKS = Path(__file__).parent.parent / "notebooks"


async def run_notebook(path: Path) -> str:
    """Run the cells in order. The file is saved only if every cell worked. Returns an error, or an empty string."""
    notebook = json.loads(path.read_text(encoding="utf-8"))
    names: dict = {"__name__": "__main__"}  # the variables that the cells share
    number = 0
    for cell in notebook["cells"]:
        if cell["cell_type"] != "code":
            continue
        number += 1
        printed = io.StringIO()
        # Notebooks allow "await" outside a function, so the compiler has to allow it too.
        code = compile("".join(cell["source"]), f"{path.stem}, cell {number}", "exec", flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
        try:
            with contextlib.redirect_stdout(printed):
                result = eval(code, names)
                if inspect.iscoroutine(result):
                    await result
        except Exception as error:  # one broken notebook must not stop the others
            return f"cell {number}: {type(error).__name__}: {error}"
        text = printed.getvalue()
        cell["execution_count"] = number
        cell["outputs"] = [{"name": "stdout", "output_type": "stream", "text": text.splitlines(keepends=True)}] if text else []
    if (client := names.get("llm")) and hasattr(client, "close"):
        await client.close()
    path.write_text(json.dumps(notebook, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    return ""


async def main() -> None:
    """Run the notebooks one after another, so a free key is not asked too much at once."""
    os.chdir(NOTEBOOKS.parent)
    failed = 0
    for path in sorted(NOTEBOOKS.glob("*.ipynb")):
        if len(sys.argv) > 1 and path.stem not in sys.argv[1:]:
            continue
        problem = await run_notebook(path)
        failed += bool(problem)
        print(f"{path.name}: {problem or 'saved'}", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    asyncio.run(main())
