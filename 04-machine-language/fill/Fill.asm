// Runs an infinite loop that listens to the keyboard input.
// When a key is pressed (any key), the program blackens the screen
// by writing "black" (-1) in every pixel.
// When no key is pressed, the program clears the screen (0).

(RESTART)
    // Set addr pointer to start of SCREEN (RAM[16384])
    @SCREEN
    D=A
    @addr
    M=D

    // Check keyboard (RAM[24576])
    @KBD
    D=M
    @BLACK
    D;JNE       // If KBD != 0 (key pressed), fill black (-1)

(WHITE)
    @color
    M=0         // color = 0 (white)
    @DRAW_LOOP
    0;JMP

(BLACK)
    @color
    M=-1        // color = -1 (1111111111111111 in two's complement = black)

(DRAW_LOOP)
    // Check if addr reached KBD (24576 = end of 8192-word screen memory map)
    @addr
    D=M
    @KBD
    D=D-A
    @RESTART
    D;JEQ       // If addr == 24576, finished screen -> restart keyboard check

    // Write current color to RAM[addr]
    @color
    D=M
    @addr
    A=M
    M=D

    // Increment addr = addr + 1
    @addr
    M=M+1

    @DRAW_LOOP
    0;JMP
