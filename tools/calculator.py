import ast
import math
import operator

from pydantic import BaseModel, Field

from tools.base import BaseTool


class CalculatorArgs(BaseModel):
    expression: str = Field(
        max_length=200,
        description=(
            "Arithmetic expression, e.g. '(120 - 80) / 80 * 100'. "
            "Supports + - * / // % **, parentheses and sqrt, log, log10, "
            "exp, abs, round, min, max."
        ),
    )


_BINARY = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}

_UNARY = {ast.UAdd: operator.pos, ast.USub: operator.neg}

_FUNCTIONS = {
    "sqrt": math.sqrt,
    "log": math.log,
    "log10": math.log10,
    "exp": math.exp,
    "abs": abs,
    "round": round,
    "min": min,
    "max": max,
}

_CONSTANTS = {"pi": math.pi, "e": math.e}

# Keeps 9**9**9-style inputs from freezing the process.
_MAX_EXPONENT = 1000
_MAX_MAGNITUDE = 1e100


class CalculatorError(ValueError):
    pass


def _check(value):

    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise CalculatorError("Only numbers are allowed.")

    if abs(value) > _MAX_MAGNITUDE:
        raise CalculatorError("Result is too large.")

    return value


def _evaluate(node):

    if isinstance(node, ast.Expression):
        return _evaluate(node.body)

    if isinstance(node, ast.Constant):
        return _check(node.value)

    if isinstance(node, ast.Name) and node.id in _CONSTANTS:
        return _CONSTANTS[node.id]

    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY:
        return _check(_UNARY[type(node.op)](_evaluate(node.operand)))

    if isinstance(node, ast.BinOp) and type(node.op) in _BINARY:

        left = _evaluate(node.left)
        right = _evaluate(node.right)

        if isinstance(node.op, ast.Pow) and abs(right) > _MAX_EXPONENT:
            raise CalculatorError("Exponent is too large.")

        return _check(_BINARY[type(node.op)](left, right))

    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in _FUNCTIONS
        and not node.keywords
    ):
        args = [_evaluate(arg) for arg in node.args]
        return _check(_FUNCTIONS[node.func.id](*args))

    raise CalculatorError(
        f"Unsupported expression element: {type(node).__name__}."
    )


def calculate(expression: str) -> float | int:

    try:
        tree = ast.parse(expression.strip(), mode="eval")
    except SyntaxError as error:
        raise CalculatorError(f"Invalid expression: {error.msg}.") from error

    try:
        return _evaluate(tree)
    except ZeroDivisionError as error:
        raise CalculatorError("Division by zero.") from error
    except OverflowError as error:
        raise CalculatorError("Result is too large.") from error


class CalculatorTool(BaseTool):

    name = "calculator"
    description = (
        "Evaluate an arithmetic expression exactly. Use it for any "
        "percentage, ratio, growth rate or other number you state or check."
    )
    args_schema = CalculatorArgs
    timeout_seconds = 2.0

    def run(self, args: CalculatorArgs) -> str:

        value = calculate(args.expression)

        if isinstance(value, float):
            value = round(value, 6)

        return f"{args.expression} = {value}"
