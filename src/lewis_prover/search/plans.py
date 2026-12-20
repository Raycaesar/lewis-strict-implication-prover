"""Finite structural proposals. Every proposal still needs a proof."""

from .. import kernel as k
from ..derived.modal import necessary
from ..errors import DefinitionConversionError
from ..syntax import And, Atom, EquivS, Neg, Or, Poss, StrictImp as I


def occurrences(tree):
    stack = [((), tree)]
    while stack:
        path, node = stack.pop()
        yield path, node
        if isinstance(node, (Neg, Poss)):
            stack.append((path + ("arg",), node.arg))
        elif not isinstance(node, Atom):
            stack.append((path + ("right",), node.right))
            stack.append((path + ("left",), node.left))


def size(tree):
    return sum(1 for _ in occurrences(tree))


def unbox(tree):
    if (isinstance(tree, Neg) and isinstance(tree.arg, Poss)
            and isinstance(tree.arg.arg, Neg)):
        return tree.arg.arg.arg


def successors(x):
    """Candidate right endpoints for direct edges out of x."""
    if isinstance(x, And):
        yield x.left
        yield x.right
    if isinstance(x, Poss):
        if isinstance(x.arg, Poss):
            yield x.arg
        if isinstance(x.arg, And):
            yield Poss(x.arg.left)
            yield Poss(x.arg.right)
    if isinstance(x, I):
        for op in (Poss, necessary):
            yield I(op(x.left), op(x.right))
    if isinstance(x, Neg) and isinstance(x.arg, Neg):
        yield x.arg.arg
    if (inner := unbox(x)) is not None:
        yield inner


def middles(x, z):
    if (inner := unbox(z)) is not None:
        yield inner
    if isinstance(z, I):
        if isinstance(z.left, Poss) and isinstance(z.right, Poss):
            yield I(z.left.arg, z.right.arg)
        a, b = unbox(z.left), unbox(z.right)
        if a is not None and b is not None:
            yield I(a, b)
    for y in successors(x):
        # Grow arrows only toward an existing modal target.
        if isinstance(x, I) and size(y) >= size(z):
            continue
        yield y


def conversions(goal, spec):
    """Both a candidate and the exact operation to return to goal."""
    for path, node in occurrences(goal):
        for kind, head in (("DEF_STRICT_IMP", I), ("DEF_EQUIV_S", EquivS), ("DEF_OR", Or)):
            if isinstance(node, head):
                direction, inverse = "expand", "contract"
            elif isinstance(node, (Neg, And)):
                direction, inverse = "contract", "expand"
            else:
                continue
            try:
                yield k.convert_definition(goal, kind, direction, path, spec), kind, inverse, path
            except DefinitionConversionError:
                continue


def reductions(node):
    if isinstance(node, Neg) and isinstance(node.arg, Neg):
        yield node.arg.arg
    if isinstance(node, Poss) and isinstance(node.arg, Poss):
        yield node.arg
    if isinstance(node, And):
        if node.left == node.right:
            yield node.left
        else:
            yield And(node.right, node.left)
        if isinstance(node.left, And):
            yield And(node.left.left, And(node.left.right, node.right))
        if isinstance(node.right, And):
            yield And(And(node.left, node.right.left), node.right.right)
