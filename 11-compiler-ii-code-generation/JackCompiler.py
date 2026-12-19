#!/usr/bin/env python3
"""Complete Jack Compiler (Nand2Tetris Project 11).
Compiles .jack source files into executable Hack .vm bytecode.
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
OPS = {
    "+": "add",
    "-": "sub",
    "&": "and",
    "|": "or",
    "<": "lt",
    ">": "gt",
    "=": "eq",
    "*": "call Math.multiply 2",
    "/": "call Math.divide 2",
}
UNARY_OPS = {"-": "neg", "~": "not"}

TOKEN_REGEX = re.compile(
    r'"[^"\n]*"'
    r'|\d+'
    r'|[A-Za-z_]\w*'
    r'|[{}()\[\].,;+\-*/&|<>=~]'
)


def strip_comments(source: str) -> str:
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

    def peek(self, offset: int = 0) -> tuple[str, str]:
        return self.tokens[self.pos + offset]

    def advance(self) -> tuple[str, str]:
        tok = self.tokens[self.pos]
        self.pos += 1
        return tok


class SymbolTable:
    def __init__(self):
        self.class_scope: dict[str, tuple[str, str, int]] = {}
        self.sub_scope: dict[str, tuple[str, str, int]] = {}
        self.counts = {"static": 0, "field": 0, "arg": 0, "var": 0}

    def start_subroutine(self):
        self.sub_scope.clear()
        self.counts["arg"] = 0
        self.counts["var"] = 0

    def define(self, name: str, typ: str, kind: str):
        idx = self.counts[kind]
        self.counts[kind] += 1
        if kind in ("static", "field"):
            self.class_scope[name] = (typ, kind, idx)
        else:
            self.sub_scope[name] = (typ, kind, idx)

    def var_count(self, kind: str) -> int:
        return self.counts[kind]

    def lookup(self, name: str) -> tuple[str, str, int] | None:
        if name in self.sub_scope:
            return self.sub_scope[name]
        return self.class_scope.get(name)


def kind_to_segment(kind: str) -> str:
    return {"static": "static", "field": "this", "arg": "argument", "var": "local"}[kind]


class VMWriter:
    def __init__(self, out_path: str):
        self.out = open(out_path, "w", encoding="utf-8")

    def write_push(self, segment: str, index: int):
        self.out.write(f"push {segment} {index}\n")

    def write_pop(self, segment: str, index: int):
        self.out.write(f"pop {segment} {index}\n")

    def write_arithmetic(self, cmd: str):
        self.out.write(f"{cmd}\n")

    def write_label(self, label: str):
        self.out.write(f"label {label}\n")

    def write_goto(self, label: str):
        self.out.write(f"goto {label}\n")

    def write_if(self, label: str):
        self.out.write(f"if-goto {label}\n")

    def write_call(self, name: str, n_args: int):
        self.out.write(f"call {name} {n_args}\n")

    def write_function(self, name: str, n_locals: int):
        self.out.write(f"function {name} {n_locals}\n")

    def write_return(self):
        self.out.write("return\n")

    def close(self):
        self.out.close()


class CompilationEngine:
    def __init__(self, tokenizer: JackTokenizer, out_path: str):
        self.tok = tokenizer
        self.vm = VMWriter(out_path)
        self.sym = SymbolTable()
        self.class_name = ""
        self.label_idx = 0

    def _new_label(self, prefix: str) -> str:
        lbl = f"{prefix}_{self.label_idx}"
        self.label_idx += 1
        return lbl

    def _eat(self, expected: str | set[str] | None = None) -> tuple[str, str]:
        ttype, val = self.tok.advance()
        if expected is not None:
            valid = {expected} if isinstance(expected, str) else expected
            if val not in valid:
                raise SyntaxError(f"Expected {valid}, got {val!r} ({ttype})")
        return ttype, val

    def compile_class(self):
        self._eat("class")
        _, self.class_name = self._eat()
        self._eat("{")
        while self.tok.peek()[1] in ("static", "field"):
            self.compile_class_var_dec()
        while self.tok.peek()[1] in ("constructor", "function", "method"):
            self.compile_subroutine()
        self._eat("}")
        self.vm.close()

    def compile_class_var_dec(self):
        _, kind = self._eat({"static", "field"})
        _, typ = self._eat()
        _, name = self._eat()
        self.sym.define(name, typ, kind)
        while self.tok.peek()[1] == ",":
            self._eat(",")
            _, name = self._eat()
            self.sym.define(name, typ, kind)
        self._eat(";")

    def compile_subroutine(self):
        self.sym.start_subroutine()
        _, sub_kind = self._eat({"constructor", "function", "method"})
        self._eat()  # return type or void
        _, sub_name = self._eat()

        if sub_kind == "method":
            self.sym.define("this", self.class_name, "arg")

        self._eat("(")
        self.compile_parameter_list()
        self._eat(")")

        self._eat("{")
        while self.tok.peek()[1] == "var":
            self.compile_var_dec()

        n_locals = self.sym.var_count("var")
        self.vm.write_function(f"{self.class_name}.{sub_name}", n_locals)

        if sub_kind == "constructor":
            self.vm.write_push("constant", self.sym.var_count("field"))
            self.vm.write_call("Memory.alloc", 1)
            self.vm.write_pop("pointer", 0)
        elif sub_kind == "method":
            self.vm.write_push("argument", 0)
            self.vm.write_pop("pointer", 0)

        self.compile_statements()
        self._eat("}")

    def compile_parameter_list(self):
        if self.tok.peek()[1] != ")":
            _, typ = self._eat()
            _, name = self._eat()
            self.sym.define(name, typ, "arg")
            while self.tok.peek()[1] == ",":
                self._eat(",")
                _, typ = self._eat()
                _, name = self._eat()
                self.sym.define(name, typ, "arg")

    def compile_var_dec(self):
        self._eat("var")
        _, typ = self._eat()
        _, name = self._eat()
        self.sym.define(name, typ, "var")
        while self.tok.peek()[1] == ",":
            self._eat(",")
            _, name = self._eat()
            self.sym.define(name, typ, "var")
        self._eat(";")

    def compile_statements(self):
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

    def compile_let(self):
        self._eat("let")
        _, var_name = self._eat()
        entry = self.sym.lookup(var_name)
        if entry is None:
            raise NameError(f"Undefined variable: {var_name}")
        _, kind, idx = entry
        seg = kind_to_segment(kind)

        is_array = False
        if self.tok.peek()[1] == "[":
            is_array = True
            self.vm.write_push(seg, idx)
            self._eat("[")
            self.compile_expression()
            self._eat("]")
            self.vm.write_arithmetic("add")

        self._eat("=")
        self.compile_expression()
        self._eat(";")

        if is_array:
            self.vm.write_pop("temp", 0)
            self.vm.write_pop("pointer", 1)
            self.vm.write_push("temp", 0)
            self.vm.write_pop("that", 0)
        else:
            self.vm.write_pop(seg, idx)

    def compile_if(self):
        l_true = self._new_label("IF_TRUE")
        l_false = self._new_label("IF_FALSE")
        l_end = self._new_label("IF_END")

        self._eat("if")
        self._eat("(")
        self.compile_expression()
        self._eat(")")
        self.vm.write_if(l_true)
        self.vm.write_goto(l_false)
        self.vm.write_label(l_true)

        self._eat("{")
        self.compile_statements()
        self._eat("}")

        if self.tok.peek()[1] == "else":
            self.vm.write_goto(l_end)
            self.vm.write_label(l_false)
            self._eat("else")
            self._eat("{")
            self.compile_statements()
            self._eat("}")
            self.vm.write_label(l_end)
        else:
            self.vm.write_label(l_false)

    def compile_while(self):
        l_exp = self._new_label("WHILE_EXP")
        l_end = self._new_label("WHILE_END")

        self.vm.write_label(l_exp)
        self._eat("while")
        self._eat("(")
        self.compile_expression()
        self._eat(")")
        self.vm.write_arithmetic("not")
        self.vm.write_if(l_end)

        self._eat("{")
        self.compile_statements()
        self._eat("}")
        self.vm.write_goto(l_exp)
        self.vm.write_label(l_end)

    def compile_do(self):
        self._eat("do")
        self._compile_subroutine_call()
        self._eat(";")
        self.vm.write_pop("temp", 0)

    def compile_return(self):
        self._eat("return")
        if self.tok.peek()[1] != ";":
            self.compile_expression()
        else:
            self.vm.write_push("constant", 0)
        self._eat(";")
        self.vm.write_return()

    def _compile_subroutine_call(self):
        _, name = self._eat()
        n_args = 0
        if self.tok.peek()[1] == ".":
            self._eat(".")
            _, sub_name = self._eat()
            entry = self.sym.lookup(name)
            if entry is not None:
                typ, kind, idx = entry
                self.vm.write_push(kind_to_segment(kind), idx)
                call_name = f"{typ}.{sub_name}"
                n_args = 1
            else:
                call_name = f"{name}.{sub_name}"
        else:
            self.vm.write_push("pointer", 0)
            call_name = f"{self.class_name}.{name}"
            n_args = 1

        self._eat("(")
        n_args += self.compile_expression_list()
        self._eat(")")
        self.vm.write_call(call_name, n_args)

    def compile_expression(self):
        self.compile_term()
        while self.tok.peek()[1] in OPS:
            _, op = self._eat()
            self.compile_term()
            self.vm.write_arithmetic(OPS[op])

    def compile_term(self):
        ttype, val = self.tok.peek()
        if ttype == "integerConstant":
            self._eat()
            self.vm.write_push("constant", int(val))
        elif ttype == "stringConstant":
            self._eat()
            self.vm.write_push("constant", len(val))
            self.vm.write_call("String.new", 1)
            for ch in val:
                self.vm.write_push("constant", ord(ch))
                self.vm.write_call("String.appendChar", 2)
        elif ttype == "keyword":
            self._eat()
            if val == "true":
                self.vm.write_push("constant", 0)
                self.vm.write_arithmetic("not")
            elif val in ("false", "null"):
                self.vm.write_push("constant", 0)
            elif val == "this":
                self.vm.write_push("pointer", 0)
        elif val == "(":
            self._eat("(")
            self.compile_expression()
            self._eat(")")
        elif val in UNARY_OPS:
            _, op = self._eat()
            self.compile_term()
            self.vm.write_arithmetic(UNARY_OPS[op])
        elif ttype == "identifier":
            next_val = self.tok.peek(1)[1]
            if next_val == "[":
                _, var_name = self._eat()
                entry = self.sym.lookup(var_name)
                if entry is None:
                    raise NameError(f"Undefined array variable: {var_name}")
                _, kind, idx = entry
                self.vm.write_push(kind_to_segment(kind), idx)
                self._eat("[")
                self.compile_expression()
                self._eat("]")
                self.vm.write_arithmetic("add")
                self.vm.write_pop("pointer", 1)
                self.vm.write_push("that", 0)
            elif next_val in ("(", "."):
                self._compile_subroutine_call()
            else:
                _, var_name = self._eat()
                entry = self.sym.lookup(var_name)
                if entry is None:
                    raise NameError(f"Undefined variable: {var_name}")
                _, kind, idx = entry
                self.vm.write_push(kind_to_segment(kind), idx)
        else:
            raise SyntaxError(f"Unexpected token in term: {val!r} ({ttype})")

    def compile_expression_list(self) -> int:
        count = 0
        if self.tok.peek()[1] != ")":
            self.compile_expression()
            count += 1
            while self.tok.peek()[1] == ",":
                self._eat(",")
                self.compile_expression()
                count += 1
        return count


def compile_target(target_path: str):
    if os.path.isdir(target_path):
        jack_files = sorted(glob.glob(os.path.join(target_path, "*.jack")))
    else:
        jack_files = [target_path]

    for jack_file in jack_files:
        out_path = os.path.splitext(jack_file)[0] + ".vm"
        tokenizer = JackTokenizer(jack_file)
        engine = CompilationEngine(tokenizer, out_path)
        engine.compile_class()
        print(f"Compiled -> {out_path}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python3 JackCompiler.py <file.jack | directory>")
        sys.exit(1)
    compile_target(sys.argv[1])
