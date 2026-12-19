#!/usr/bin/env python3
"""VM Translator - Part I (Nand2Tetris Project 07).
Translates stack arithmetic and memory access VM commands into Hack assembly.
"""

import os
import sys

SEGMENT_BASES = {
    "local": "LCL",
    "argument": "ARG",
    "this": "THIS",
    "that": "THAT",
}


class CodeWriter:
    def __init__(self, out_path: str):
        self.out = open(out_path, "w", encoding="utf-8")
        self.filename = os.path.splitext(os.path.basename(out_path))[0]
        self.label_count = 0

    def _emit(self, *lines: str):
        for line in lines:
            self.out.write(line + "\n")

    def _push_d(self):
        self._emit("@SP", "A=M", "M=D", "@SP", "M=M+1")

    def _pop_to_d(self):
        self._emit("@SP", "AM=M-1", "D=M")

    def write_arithmetic(self, cmd: str):
        self._emit(f"// {cmd}")
        if cmd in ("add", "sub", "and", "or"):
            op = {"add": "D+M", "sub": "M-D", "and": "D&M", "or": "D|M"}[cmd]
            self._pop_to_d()
            self._emit("A=A-1", f"M={op}")
        elif cmd in ("neg", "not"):
            op = {"neg": "-M", "not": "!M"}[cmd]
            self._emit("@SP", "A=M-1", f"M={op}")
        elif cmd in ("eq", "gt", "lt"):
            jmp = {"eq": "JEQ", "gt": "JGT", "lt": "JLT"}[cmd]
            true_lbl = f"TRUE_{self.label_count}"
            end_lbl = f"END_{self.label_count}"
            self.label_count += 1
            self._pop_to_d()
            self._emit(
                "A=A-1",
                "D=M-D",
                f"@{true_lbl}",
                f"D;{jmp}",
                "@SP",
                "A=M-1",
                "M=0",
                f"@{end_lbl}",
                "0;JMP",
                f"({true_lbl})",
                "@SP",
                "A=M-1",
                "M=-1",
                f"({end_lbl})",
            )
        else:
            raise ValueError(f"Unsupported arithmetic command: {cmd}")

    def write_push_pop(self, cmd: str, segment: str, index: int):
        self._emit(f"// {cmd} {segment} {index}")
        if cmd == "push":
            if segment == "constant":
                self._emit(f"@{index}", "D=A")
            elif segment in SEGMENT_BASES:
                self._emit(f"@{SEGMENT_BASES[segment]}", "D=M", f"@{index}", "A=D+A", "D=M")
            elif segment == "temp":
                self._emit(f"@{5 + index}", "D=M")
            elif segment == "pointer":
                reg = "THIS" if index == 0 else "THAT"
                self._emit(f"@{reg}", "D=M")
            elif segment == "static":
                self._emit(f"@{self.filename}.{index}", "D=M")
            else:
                raise ValueError(f"Unsupported push segment: {segment}")
            self._push_d()

        elif cmd == "pop":
            if segment in SEGMENT_BASES:
                self._emit(
                    f"@{SEGMENT_BASES[segment]}", "D=M",
                    f"@{index}", "D=D+A",
                    "@R13", "M=D",
                )
                self._pop_to_d()
                self._emit("@R13", "A=M", "M=D")
            elif segment == "temp":
                self._pop_to_d()
                self._emit(f"@{5 + index}", "M=D")
            elif segment == "pointer":
                reg = "THIS" if index == 0 else "THAT"
                self._pop_to_d()
                self._emit(f"@{reg}", "M=D")
            elif segment == "static":
                self._pop_to_d()
                self._emit(f"@{self.filename}.{index}", "M=D")
            else:
                raise ValueError(f"Unsupported pop segment: {segment}")

    def close(self):
        self.out.close()


def translate_file(vm_path: str) -> str:
    out_path = os.path.splitext(vm_path)[0] + ".asm"
    writer = CodeWriter(out_path)
    with open(vm_path, "r", encoding="utf-8") as f:
        for raw in f:
            line = raw.split("//", 1)[0].strip()
            if not line:
                continue
            parts = line.split()
            cmd = parts[0]
            if cmd in ("push", "pop"):
                writer.write_push_pop(cmd, parts[1], int(parts[2]))
            else:
                writer.write_arithmetic(cmd)
    writer.close()
    return out_path


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python3 VMTranslator.py <file.vm>")
        sys.exit(1)
    result = translate_file(sys.argv[1])
    print(f"Translated -> {result}")
