#!/usr/bin/env python3
"""Complete VM Translator (Nand2Tetris Projects 07 & 08).
Supports arithmetic, memory access, branching, functions, call/return,
multi-file directories, and bootstrap code.
"""

import glob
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
        self.filename = ""
        self.current_function = ""
        self.label_count = 0
        self.ret_count = 0

    def set_file_name(self, vm_path: str):
        self.filename = os.path.splitext(os.path.basename(vm_path))[0]

    def _emit(self, *lines: str):
        for line in lines:
            self.out.write(line + "\n")

    def _push_d(self):
        self._emit("@SP", "A=M", "M=D", "@SP", "M=M+1")

    def _pop_to_d(self):
        self._emit("@SP", "AM=M-1", "D=M")

    def _scoped_label(self, label: str) -> str:
        if self.current_function:
            return f"{self.current_function}${label}"
        return label

    def write_init(self):
        self._emit("// Bootstrap code: SP=256; call Sys.init 0")
        self._emit("@256", "D=A", "@SP", "M=D")
        self.write_call("Sys.init", 0)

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

    def write_label(self, label: str):
        self._emit(f"// label {label}", f"({self._scoped_label(label)})")

    def write_goto(self, label: str):
        self._emit(f"// goto {label}", f"@{self._scoped_label(label)}", "0;JMP")

    def write_if(self, label: str):
        self._emit(f"// if-goto {label}")
        self._pop_to_d()
        self._emit(f"@{self._scoped_label(label)}", "D;JNE")

    def write_function(self, func_name: str, num_vars: int):
        self.current_function = func_name
        self._emit(f"// function {func_name} {num_vars}", f"({func_name})")
        for _ in range(num_vars):
            self._emit("@0", "D=A")
            self._push_d()

    def write_call(self, func_name: str, num_args: int):
        ret_label = f"{self.current_function or 'BOOTSTRAP'}$ret.{self.ret_count}"
        self.ret_count += 1
        self._emit(f"// call {func_name} {num_args}")

        # Push return address
        self._emit(f"@{ret_label}", "D=A")
        self._push_d()

        # Save caller's LCL, ARG, THIS, THAT
        for seg in ("LCL", "ARG", "THIS", "THAT"):
            self._emit(f"@{seg}", "D=M")
            self._push_d()

        # Reposition ARG = SP - 5 - num_args
        self._emit("@SP", "D=M", f"@{5 + num_args}", "D=D-A", "@ARG", "M=D")

        # Reposition LCL = SP
        self._emit("@SP", "D=M", "@LCL", "M=D")

        # Transfer control to callee and emit return label
        self._emit(f"@{func_name}", "0;JMP", f"({ret_label})")

    def write_return(self):
        self._emit("// return")
        # endFrame (R13) = LCL
        self._emit("@LCL", "D=M", "@R13", "M=D")
        # retAddr (R14) = *(endFrame - 5)
        self._emit("@5", "A=D-A", "D=M", "@R14", "M=D")
        # *ARG = pop()
        self._pop_to_d()
        self._emit("@ARG", "A=M", "M=D")
        # SP = ARG + 1
        self._emit("@ARG", "D=M+1", "@SP", "M=D")
        # Restore THAT, THIS, ARG, LCL from endFrame - 1..4
        for offset, seg in ((1, "THAT"), (2, "THIS"), (3, "ARG"), (4, "LCL")):
            self._emit("@R13", "D=M", f"@{offset}", "A=D-A", "D=M", f"@{seg}", "M=D")
        # Jump to retAddr
        self._emit("@R14", "A=M", "0;JMP")

    def close(self):
        self.out.close()


def translate(target_path: str) -> str:
    target_path = os.path.normpath(target_path)
    if os.path.isdir(target_path):
        dir_name = os.path.basename(target_path)
        out_path = os.path.join(target_path, f"{dir_name}.asm")
        vm_files = sorted(glob.glob(os.path.join(target_path, "*.vm")))
        needs_bootstrap = any(os.path.basename(f) == "Sys.vm" for f in vm_files)
    else:
        out_path = os.path.splitext(target_path)[0] + ".asm"
        vm_files = [target_path]
        needs_bootstrap = False

    writer = CodeWriter(out_path)
    if needs_bootstrap:
        writer.write_init()

    for vm_file in vm_files:
        writer.set_file_name(vm_file)
        with open(vm_file, "r", encoding="utf-8") as f:
            for raw in f:
                line = raw.split("//", 1)[0].strip()
                if not line:
                    continue
                parts = line.split()
                cmd = parts[0]
                if cmd in ("push", "pop"):
                    writer.write_push_pop(cmd, parts[1], int(parts[2]))
                elif cmd == "label":
                    writer.write_label(parts[1])
                elif cmd == "goto":
                    writer.write_goto(parts[1])
                elif cmd == "if-goto":
                    writer.write_if(parts[1])
                elif cmd == "function":
                    writer.write_function(parts[1], int(parts[2]))
                elif cmd == "call":
                    writer.write_call(parts[1], int(parts[2]))
                elif cmd == "return":
                    writer.write_return()
                else:
                    writer.write_arithmetic(cmd)

    writer.close()
    return out_path


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python3 VMTranslator.py <file.vm | directory>")
        sys.exit(1)
    result = translate(sys.argv[1])
    print(f"Translated -> {result}")
