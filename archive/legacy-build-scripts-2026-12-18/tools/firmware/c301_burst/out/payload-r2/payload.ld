
MEMORY {
    CAVE_A (rx) : ORIGIN = 0x408d5000, LENGTH = 0x3000
    CAVE_B (rx) : ORIGIN = 0x408d8000, LENGTH = 0x3000
}
SECTIONS {
    .cave_a 0x408d5000 : ALIGN(8) {
        KEEP(*(.text.head))
        entry.o(.text .text.* .rodata .rodata.*)
        hsfc.o(.text .text.* .rodata .rodata.*)
        . = ALIGN(8);
    } > CAVE_A
    .cave_b 0x408d8000 : ALIGN(8) {
        nef.o(.text .text.* .rodata .rodata.*)
        *(.cave_b .cave_b.*)
        . = ALIGN(8);
    } > CAVE_B
    .bad_rw (NOLOAD) : {
        *(.data .data.* .bss .bss.* COMMON .got .got.* .plt .plt.* .iplt .igot.plt .rela.*)
    }
    ASSERT(SIZEOF(.bad_rw) == 0, "writable or dynamic sections forbidden")
    /DISCARD/ : { *(.comment .comment.* .note.* .eh_frame* .ARM.attributes) }
}
