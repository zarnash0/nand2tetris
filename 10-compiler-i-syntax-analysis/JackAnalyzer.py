#!/usr/bin/env python3
"""Jack Syntax Analyzer (Nand2Tetris Project 10).
Tokenizes .jack files and outputs parsed XML matching the reference format.
"""

import glob
import os
import re
import sys

KEYWORDS = {
    "class", "constructor", "function", "method", "field", "static", "var",
    "int", "char", "boolean", "void", "true", "false", "null", "this",
    "let", "do", "if", "else", "while", "return",
}

SYMBOLS = set("{}()[].,;+-*/&|<>=~")
OPS = set("+-*/&|<>=")
UNARY_OPS = set("-~")

XML_ESCAPE = {
    "<": "&lt;",
    ">": "&gt;",
    "&": "&amp;",
    '"': "&quot;",
}

TOKEN_REGEX = re.compile(
    r'"[^"\n]*"'          # stringConstant
    r'|\d+'               # integerConstant
    r'|[A-Za-z_]\w*'      # keyword or identifier
    r'|[{}()\[\].,;+\-*/&|<>=~]'  # symbol
)


def strip_comments(source: str) -> str:
    """Remove // line comments and /* ... */ block comments while preserving strings."""
    pattern = re.compile(r'//.*?$|/\*.*?\*/|"(?:\\.|[^"\\])*"', re.DOTALL | re.MULTILINE)
    return pattern.sub(lambda m: m.group(0) if m.group(0).startswith('"') else " ", source)


class JackTokenizer:
    def __init__(self, jack_path: str):
        with open(jack_path, "r", encoding="utf-8") as f:
            clean = strip_comments(f.read())
        self.tokens = []
        for match in TOKEN_REGEX.findall(clean):
            if match.startswith('"'):
                self.tokens.append(("stringConstant", match[1:-1]))
            elif match.isdigit():
                self.tokens.append(("integerConstant", match))
            elif match in KEYWORDS:
                self.tokens.append(("keyword", match))
            elif match in SYMBOLS:
                self.tokens.append(("symbol", match))
            else:
                self.tokens.append(("identifier", match))
        self.pos = 0

    def has_more_tokens(self) -> bool:
        return self.pos < len(self.tokens)

    def peek(self, offset: int = 0) -> tuple[str, str]:
        return self.tokens[self.pos + offset]

    def advance(self) -> tuple[str, str]:
        tok = self.tokens[self.pos]
        self.pos += 1
        return tok


class CompilationEngine:
    def __init__(self, tokenizer: JackTokenizer, out_path: str):
        self.tok = tokenizer
        self.out = open(out_path, "w", encoding="utf-8")
        self.indent = 0

    def _write_line(self, text: str):
        self.out.write("  " * self.indent + text + "\n")

    def _open_tag(self, tag: str):
        self._write_line(f"<{tag}>")
        self.indent += 1

    def _close_tag(self, tag: str):
        self.indent -= 1
        self._write_line(f"</{tag}>")

    def _eat(self, expected: str | set[str] | None = None) -> tuple[str, str]:
        ttype, val = self.tok.advance()
        if expected is not None:
            valid = {expected} if isinstance(expected, str) else expected
            if val not in valid:
                raise SyntaxError(f"Expected {valid}, got {val!r} ({ttype})")
        escaped = "".join(XML_ESCAPE.get(ch, ch) for ch in val)
        self._write_line(f"<{ttype}> {escaped} </{ttype}>")
        return ttype, val

    def _eat_type(self):
        ttype, val = self.tok.peek()
        if val in ("int", "char", "boolean") or ttype == "identifier":
            self._eat()
        else:
            raise SyntaxError(f"Expected type, got {val!r}")

    def compile_class(self):
        self._open_tag("class")
        self._eat("class")
        self._eat()  # className
        self._eat("{")
        while self.tok.peek()[1] in ("static", "field"):
            self.compile_class_var_dec()
        while self.tok.peek()[1] in ("constructor", "function", "method"):
            self.compile_subroutine()
        self._eat("}")
        self._close_tag("class")
        self.out.close()

    def compile_class_var_dec(self):
        self._open_tag("classVarDec")
        self._eat({"static", "field"})
        self._eat_type()
        self._eat()  # varName
        while self.tok.peek()[1] == ",":
            self._eat(",")
            self._eat()
        self._eat(";")
        self._close_tag("classVarDec")

    def compile_subroutine(self):
        self._open_tag("subroutineDec")
        self._eat({"constructor", "function", "method"})
        if self.tok.peek()[1] == "void":
            self._eat("void")
        else:
            self._eat_type()
        self._eat()  # subroutineName
        self._eat("(")
        self.compile_parameter_list()
        self._eat(")")
        self.compile_subroutine_body()
        self._close_tag("subroutineDec")

    def compile_parameter_list(self):
        self._open_tag("parameterList")
        if self.tok.peek()[1] != ")":
            self._eat_type()
            self._eat()
            while self.tok.peek()[1] == ",":
                self._eat(",")
                self._eat_type()
                self._eat()
        self._close_tag("parameterList")

    def compile_subroutine_body(self):
        self._open_tag("subroutineBody")
        self._eat("{")
        while self.tok.peek()[1] == "var":
            self.compile_var_dec()
        self.compile_statements()
        self._eat("}")
        self._close_tag("subroutineBody")

    def compile_var_dec(self):
        self._open_tag("varDec")
        self._eat("var")
        self._eat_type()
        self._eat()
        while self.tok.peek()[1] == ",":
            self._eat(",")
            self._eat()
        self._eat(";")
        self._close_tag("varDec")

    def compile_statements(self):
        self._open_tag("statements")
        while self.tok.peek()[1] in ("let", "if", "while", "do", "return"):
            kw = self.tok.peek()[1]
            if kw == "let":
                self.compile_let()
            elif kw == "if":
                self.compile_if()
            elif kw == "while":
                self.compile_while()
            elif kw == "do":
                self.compile_do()
            elif kw == "return":
                self.compile_return()
        self._close_tag("statements")

    def compile_let(self):
        self._open_tag("letStatement")
        self._eat("let")
        self._eat()  # varName
        if self.tok.peek()[1] == "[":
            self._eat("[")
            self.compile_expression()
            self._eat("]")
        self._eat("=")
        self.compile_expression()
        self._eat(";")
        self._close_tag("letStatement")

    def compile_if(self):
        self._open_tag("ifStatement")
        self._eat("if")
        self._eat("(")
        self.compile_expression()
        self._eat(")")
        self._eat("{")
        self.compile_statements()
        self._eat("}")
        if self.tok.peek()[1] == "else":
            self._eat("else")
            self._eat("{")
            self.compile_statements()
            self._eat("}")
        self._close_tag("ifStatement")

    def compile_while(self):
        self._open_tag("whileStatement")
        self._eat("while")
        self._eat("(")
        self.compile_expression()
        self._eat(")")
        self._eat("{")
        self.compile_statements()
        self._eat("}")
        self._close_tag("whileStatement")

    def compile_do(self):
        self._open_tag("doStatement")
        self._eat("do")
        self._compile_subroutine_call()
        self._eat(";")
        self._close_tag("doStatement")

    def compile_return(self):
        self._open_tag("returnStatement")
        self._eat("return")
        if self.tok.peek()[1] != ";":
            self.compile_expression()
        self._eat(";")
        self._close_tag("returnStatement")

    def _compile_subroutine_call(self):
        self._eat()  # subroutineName | className | varName
        if self.tok.peek()[1] == ".":
            self._eat(".")
            self._eat()  # subroutineName
        self._eat("(")
        self.compile_expression_list()
        self._eat(")")

    def compile_expression(self):
        self._open_tag("expression")
        self.compile_term()
        while self.tok.peek()[1] in OPS:
            self._eat()
            self.compile_term()
        self._close_tag("expression")

    def compile_term(self):
        self._open_tag("term")
        ttype, val = self.tok.peek()
        if ttype in ("integerConstant", "stringConstant", "keyword"):
            self._eat()
        elif val == "(":
            self._eat("(")
            self.compile_expression()
            self._eat(")")
        elif val in UNARY_OPS:
            self._eat()
            self.compile_term()
        elif ttype == "identifier":
            next_val = self.tok.peek(1)[1]
            if next_val == "[":
                self._eat()
                self._eat("[")
                self.compile_expression()
                self._eat("]")
            elif next_val in ("(", "."):
                self._compile_subroutine_call()
            else:
                self._eat()
        else:
            raise SyntaxError(f"Unexpected token in term: {val!r} ({ttype})")
        self._close_tag("term")

    def compile_expression_list(self):
        self._open_tag("expressionList")
        if self.tok.peek()[1] != ")":
            self.compile_expression()
            while self.tok.peek()[1] == ",":
                self._eat(",")
                self.compile_expression()
        self._close_tag("expressionList")


def analyze(target_path: str):
    if os.path.isdir(target_path):
        jack_files = sorted(glob.glob(os.path.join(target_path, "*.jack")))
    else:
        jack_files = [target_path]

    for jack_file in jack_files:
        out_path = os.path.splitext(jack_file)[0] + ".my.xml"
        tokenizer = JackTokenizer(jack_file)
        engine = CompilationEngine(tokenizer, out_path)
        engine.compile_class()
        print(f"Analyzed -> {out_path}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python3 JackAnalyzer.py <file.jack | directory>")
        sys.exit(1)
    analyze(sys.argv[1])
