/* SPDX-License-Identifier: MIT */
.section .text.start,"ax",%progbits
.global _start
.type _start,%function
_start:
    bl spyder_early_main
1:  b 1b
.size _start, .-_start
.section .note.GNU-stack,"",%progbits
