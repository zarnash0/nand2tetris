// Multiplies R0 and R1 and stores the result in R2.
// (R0, R1, R2 refer to RAM[0], RAM[1], and RAM[2], respectively.)
// Assumes R0 >= 0, R1 >= 0, and R0 * R1 < 32768.

    // Initialize R2 = 0 and counter i = 0
    @R2
    M=0
    @i
    M=0

(LOOP)
    // If (i - R1) == 0, jump to END
    @i
    D=M
    @R1
    D=D-M
    @END
    D;JEQ

    // R2 = R2 + R0
    @R0
    D=M
    @R2
    M=D+M

    // i = i + 1
    @i
    M=M+1

    // Repeat loop
    @LOOP
    0;JMP

(END)
    @END
    0;JMP
