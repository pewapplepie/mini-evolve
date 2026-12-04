"""Bug generator: one small, plausible mistake at a time, inside the EVOLVE block.

After SWE-smith's procedural modifications (arXiv 2504.21798), cut down to text-level
operators that need no parser. They are written for Rust as rustfmt lays it out (spaces
around binary operators, none inside generics) and are careful rather than clever: an
operator that cannot tell an operator from punctuation leaves the text alone.

A mutant is only a candidate. Many do not compile and some change nothing that can be
observed: gym.validate decides which are tasks.
"""
import re
from dataclasses import dataclass

from evolve import _split_block, fingerprint      # one definition of where the block is


@dataclass(frozen=True)
class Mutant:
    operator: str
    line: int            # 1-based line of the file where the change starts
    description: str     # what was changed: the answer, never shown to a solver
    source: str          # the whole file with the bug in it


def _swap(pattern: str, swaps: dict):
    """An operator that replaces each match of `pattern` by each of its alternatives."""
    regex = re.compile(pattern)

    def operator(block: str):
        for m in regex.finditer(block):
            for new in swaps[m.group()]:
                yield m.start(), m.end(), new, f"`{m.group()}` became `{new}`"
    return operator


# Comparisons and arithmetic are only touched with whitespace on both sides, which is
# what separates `a < b` from `Vec<u64>`, `->` and `=>`.
relational = _swap(r"(?<=\s)(<=|>=|==|!=|<|>)(?=\s)",
                   {"<": ["<="], "<=": ["<"], ">": [">="], ">=": [">"], "==": ["!="], "!=": ["=="]})
logical = _swap(r"(?<=\s)(&&|\|\|)(?=\s)", {"&&": ["||"], "||": ["&&"]})
arithmetic = _swap(r"(?<=\s)(\+=|-=|\+|-)(?=\s)",
                   {"+": ["-"], "-": ["+"], "+=": ["-="], "-=": ["+="]})
method = _swap(r"\.(min|max|is_some|is_none|first|last|pop_front|pop_back|push_front|push_back"
               r"|saturating_add|saturating_sub)(?=\()",
               {".min": [".max"], ".max": [".min"], ".is_some": [".is_none"],
                ".is_none": [".is_some"], ".first": [".last"], ".last": [".first"],
                ".pop_front": [".pop_back"], ".pop_back": [".pop_front"],
                ".push_front": [".push_back"], ".push_back": [".push_front"],
                ".saturating_add": [".saturating_sub"], ".saturating_sub": [".saturating_add"]})


def literal(block: str):
    """An integer constant is off by one. Not part of a name (u64) or a float (0.5)."""
    for m in re.finditer(r"(?<![\w.])\d+(?![\w.])", block):
        value = int(m.group())
        for new in ([value + 1] + ([value - 1] if value > 0 else [])):
            yield m.start(), m.end(), str(new), f"`{value}` became `{new}`"


def loop_once(block: str):
    """A loop runs at most once: `while` became `if` (and `while let`, `if let`)."""
    for m in re.finditer(r"\bwhile\b", block):
        yield m.start(), m.end(), "if", "`while` became `if`"


def negate(block: str):
    """A condition is inverted. `if let` and `while let` are patterns, not conditions."""
    for m in re.finditer(r"\b(if|while) (?!let\b)([^\n{;]+?) \{", block):
        yield m.start(2), m.end(2), f"!({m.group(2)})", f"condition `{m.group(2)}` was negated"


KEEP = ("let ", "use ", "pub ", "return", "const ", "static ", "type ", "break", "continue")


def drop_statement(block: str):
    """One statement is missing. Declarations are kept: dropping one is a compile error,
    not a bug."""
    pos = 0
    for line in block.splitlines(keepends=True):
        code = line.split("//", 1)[0].strip()
        if code.endswith(";") and not code.startswith(KEEP):
            yield pos, pos + len(line), "", f"statement `{code}` was removed"
        pos += len(line)


GUARD = re.compile(r"^[ \t]*if [^\n{]*\{[ \t]*(?://[^\n]*)?\n?[ \t]*return\b[^\n}]*;[^\n}]*\n?"
                   r"[ \t]*\}[ \t]*(?://[^\n]*)?\n", re.M)


def drop_guard(block: str):
    """An early return is missing: the `if ... { return ...; }` in front of the real work."""
    for m in GUARD.finditer(block):
        cond = m.group().strip().split("{", 1)[0].strip()
        yield m.start(), m.end(), "", f"guard `{cond}` was removed"


OPERATORS = {"relational": relational, "logical": logical, "arithmetic": arithmetic,
             "literal": literal, "method": method, "loop_once": loop_once, "negate": negate,
             "drop_statement": drop_statement, "drop_guard": drop_guard}


def _in_comment(block: str, pos: int) -> bool:
    start = block.rfind("\n", 0, pos) + 1
    comment = block.find("//", start, block.find("\n", pos) if "\n" in block[pos:] else len(block))
    return comment != -1 and comment <= pos


def mutants(source: str, operators=None, lang: str = "rust") -> list[Mutant]:
    """Every single-change mutant of the program's EVOLVE block, in a fixed order, with
    programs that differ only in layout or comments counted once."""
    parts = _split_block(source)
    if parts is None:
        raise ValueError("no EVOLVE-BLOCK markers: nothing may be changed")
    head, block, tail = parts
    first_line = head.count("\n") + 1
    seen, out = {fingerprint(source, lang)}, []
    for name in (operators or OPERATORS):
        for start, end, new, what in OPERATORS[name](block):
            if _in_comment(block, start):
                continue
            mutated = head + block[:start] + new + block[end:] + tail
            key = fingerprint(mutated, lang)
            if key in seen:
                continue
            seen.add(key)
            line = first_line + block.count("\n", 0, start)
            out.append(Mutant(name, line, f"{what} on line {line}", mutated))
    return out
