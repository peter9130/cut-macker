"""Named parameters and small numeric expressions.

A parameter is stored as either a number or an expression string such as
``"width - 2 * wall"``.  Expressions may reference other parameters, ``pi`` and
a whitelist of maths functions — nothing else is evaluated, so a model file can
never execute arbitrary code.

    params = ParameterSet({"width": 60, "wall": 2, "inner": "width - 2*wall"})
    params.value("inner")      # 56.0
    params.number("width-10")  # 50.0
"""

from __future__ import annotations

import ast
import math
import operator
from typing import Any

FUNCTIONS = {
    "abs": abs,
    "min": min,
    "max": max,
    "round": round,
    "sqrt": math.sqrt,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "asin": math.asin,
    "acos": math.acos,
    "atan": math.atan,
    "atan2": math.atan2,
    "radians": math.radians,
    "degrees": math.degrees,
    "floor": math.floor,
    "ceil": math.ceil,
}

CONSTANTS = {
    "pi": math.pi,
    "tau": math.tau,
    "e": math.e,
}

_BIN_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}

_UNARY_OPS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

MAX_DEPTH = 32


class ParameterError(ValueError):
    """Raised for bad expressions, unknown names or dependency cycles."""


def _check_name(name: str) -> None:
    if not name or not name.replace("_", "").isalnum() or name[0].isdigit():
        raise ParameterError(f"参数名不合法：{name}")


def _eval_node(node: ast.AST, lookup, depth: int) -> float:
    if depth > MAX_DEPTH:
        raise ParameterError("表达式嵌套过深")
    if isinstance(node, ast.Expression):
        return _eval_node(node.body, lookup, depth + 1)
    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
            raise ParameterError("表达式里只允许数字")
        return float(node.value)
    if isinstance(node, ast.Name):
        if node.id in CONSTANTS:
            return CONSTANTS[node.id]
        return lookup(node.id)
    if isinstance(node, ast.BinOp):
        op = _BIN_OPS.get(type(node.op))
        if op is None:
            raise ParameterError("不支持的运算符")
        left = _eval_node(node.left, lookup, depth + 1)
        right = _eval_node(node.right, lookup, depth + 1)
        if op in (operator.truediv, operator.floordiv, operator.mod) and abs(right) < 1e-12:
            raise ParameterError("除数不能为 0")
        return float(op(left, right))
    if isinstance(node, ast.UnaryOp):
        op = _UNARY_OPS.get(type(node.op))
        if op is None:
            raise ParameterError("不支持的一元运算符")
        return float(op(_eval_node(node.operand, lookup, depth + 1)))
    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name) or node.func.id not in FUNCTIONS:
            raise ParameterError("不支持的函数")
        if node.keywords:
            raise ParameterError("函数不支持关键字参数")
        args = [_eval_node(arg, lookup, depth + 1) for arg in node.args]
        if node.func.id == "round" and len(args) > 1:
            args[1] = int(args[1])  # round(x, digits) needs an int
        return float(FUNCTIONS[node.func.id](*args))
    raise ParameterError("表达式包含不允许的语法")


class ParameterSet:
    """A small ordered name → expression table with lazy evaluation."""

    def __init__(self, values: dict[str, Any] | None = None) -> None:
        self._raw: dict[str, Any] = {}
        self._cache: dict[str, float] = {}
        for name, value in (values or {}).items():
            self.set(name, value)

    # -- storage -------------------------------------------------------
    def set(self, name: str, value: Any) -> None:
        if isinstance(name, (int, float)):
            raise ParameterError("参数名必须是字符串")
        name = str(name).strip()
        _check_name(name)
        if isinstance(value, str):
            text = value.strip()
            if not text:
                raise ParameterError(f"参数 {name} 的表达式为空")
            self._raw[name] = text
        elif isinstance(value, (int, float)) and not isinstance(value, bool):
            self._raw[name] = float(value)
        else:
            raise ParameterError(f"参数 {name} 必须是数字或表达式")
        self._cache.clear()

    def delete(self, name: str) -> bool:
        existed = name in self._raw
        self._raw.pop(name, None)
        self._cache.clear()
        return existed

    def update(self, values: dict[str, Any]) -> None:
        for name, value in values.items():
            self.set(name, value)

    def clear(self) -> None:
        self._raw.clear()
        self._cache.clear()

    def raw(self) -> dict[str, Any]:
        return dict(self._raw)

    def __contains__(self, name: object) -> bool:
        return name in self._raw

    def __len__(self) -> int:
        return len(self._raw)

    def names(self) -> list[str]:
        return list(self._raw)

    # -- evaluation ----------------------------------------------------
    def value(self, name: str, _seen: tuple[str, ...] = ()) -> float:
        if name in self._cache:
            return self._cache[name]
        if name not in self._raw:
            raise ParameterError(f"未定义的参数：{name}")
        if name in _seen:
            raise ParameterError("参数存在循环引用：" + " → ".join((*_seen, name)))
        raw = self._raw[name]
        if isinstance(raw, float):
            result = raw
        else:
            result = self.number(raw, _seen + (name,))
        self._cache[name] = result
        return result

    def number(self, value: Any, _seen: tuple[str, ...] = ()) -> float:
        """Evaluate a number or an expression string."""
        if isinstance(value, bool):
            raise ParameterError("这里需要数字，不是布尔值")
        if isinstance(value, (int, float)):
            return float(value)
        if not isinstance(value, str):
            raise ParameterError("这里需要数字或表达式字符串")
        text = value.strip()
        if not text:
            raise ParameterError("表达式为空")
        try:
            tree = ast.parse(text, mode="eval")
        except SyntaxError as exc:
            raise ParameterError(f"表达式语法错误：{exc.msg}") from exc
        return _eval_node(tree, lambda n: self.value(n, _seen), 0)

    def resolve(self, value: Any) -> float:
        """Alias used by the build layer for numeric feature arguments."""
        return self.number(value)

    def table(self) -> list[dict]:
        """Human/agent friendly listing with the evaluated value when possible."""
        rows = []
        for name, raw in self._raw.items():
            row = {"name": name, "expression": raw if isinstance(raw, str) else None, "value": None, "error": None}
            try:
                row["value"] = round(self.value(name), 6)
            except ParameterError as exc:
                row["error"] = str(exc)
            rows.append(row)
        return rows
