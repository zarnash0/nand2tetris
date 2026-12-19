#!/usr/bin/env python3
"""Two-pass Hack Assembler (Nand2Tetris Project 06)."""

import os
import sys

PREDEFINED_SYMBOLS = {
    "SP": 0, "LCL": 1, "ARG": 2, "THIS": 3, "THAT": 4,
    "R0": 0, "R1": 1, "R2": 2, "R3": 3, "R4": 4, "R5": 5, "R6": 6, "R7": 7,
    "R8": 8, "R9": 9, "R10": 10, "R11": 11, "R12": 12, "R13": 13, "R14": 14, "R15": 15,
    "SCREEN": 16384, "KBD": 24576,
}

COMP_TABLE = {
    # a = 0 (uses A)
    "0":   "0101010",
    "1":   "0111111",
    "-1":  "0111010",
    "D":   "0001100",
    "A":   "0110000",
    "!D":  "0001101",
    "!A":  "0110001",
    "-D":  "0001111",
    "-A":  "0110011",
    "D+1": "0011111",
    "A+1": "0110111",
    "D-1": "0001110",
    "A-1": "0110010",
    "D+A": "0000010",
    "D-A": "0010011",
    "A-D": "0000111",
    "D&A": "0000000",
    "D|A": "0010101",
    # a = 1 (uses M)
    "M":   "1110000",
    "!M":  "1110001",
    "-M":  "1110011",
    "M+1": "1110111",
    "M-1": "1110010",
    "D+M": "1000010",
    "D-M": "1010011",
    "M-D": "1000111",
    "D&M": "1000000",
    "D|M": "1010101",
}

DEST_TABLE = {
    "":    "000",
    "M":   "001",
    "D":   "010",
    "MD":  "011",
    "A":   "100",
    "AM":  "101",
    "AD":  "110",
    "AMD": "111",
}

JUMP_TABLE = {
    "":    "000",
    "JGT": "001",
    "JEQ": "010",
    "JGE": "011",
    "JLT": "100",
    "JNE": "101",
    "JLE": "110",
    "JMP": "111",
}


def clean_lines(raw_lines: list[str]) -> list[str]:
    """Strip inline comments and whitespace, returning non-empty instructions."""
    cleaned = []
    for line in raw_lines:
        code = line.split("//", 1)[0].strip()
        if code:
            cleaned.append(code)
    return cleaned


def assemble(asm_path: str) -> str:
    with open(asm_path, "r", encoding="utf-8") as f:
        lines = clean_lines(f.readlines())

    symbols = dict(PREDEFINED_SYMBOLS)

    # Pass 1: Record (LABEL) ROM addresses without incrementing ROM counter on labels
    rom_addr = 0
    instructions = []
    for line in lines:
        if line.startswith("(") and line.endswith(")"):
            label = line[1:-1].strip()
            symbols[label] = rom_addr
        else:
            instructions.append(line)
            rom_addr += 1

    # Pass 2: Translate A-instructions and C-instructions into 16-bit binary
    next_var_addr = 16
    binary_lines = []

    for inst in instructions:
        if inst.startswith("@"):
            symbol = inst[1:].strip()
            if symbol.isdigit():
                value = int(symbol)
            else:
                if symbol not in symbols:
                    symbols[symbol] = next_var_addr
                    next_var_addr += 1
                value = symbols[symbol]
            binary_lines.append(f"0{value:015b}")
        else:
            dest, comp, jump = "", inst, ""
            if "=" in comp:
                dest, comp = comp.split("=", 1)
            if ";" in comp:
                comp, jump = comp.split(";", 1)

            dest = dest.strip()
            comp = comp.strip()
            jump = jump.strip()

            c_bits = COMP_TABLE[comp]
            d_bits = DEST_TABLE[dest]
            j_bits = JUMP_TABLE[jump]
            binary_lines.append(f"111{c_bits}{d_bits}{j_bits}")

    out_path = os.path.splitext(asm_path)[0] + ".hack"
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(binary_lines) + "\n")
    return out_path


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python3 assembler.py <file.asm>")
        sys.exit(1)
    output = assemble(sys.argv[1])
    print(f"Assembled -> {output}")
