
MEMORY {
    CAVE_A (rx) : ORIGIN = 0x408d7000, LENGTH = 0x3000
    CAVE_B (rx) : ORIGIN = 0x408da000, LENGTH = 0x3000
    ASSETS (r) : ORIGIN = 0x408df000, LENGTH = 0x4000
}
SECTIONS {
    .cave_a 0x408d7000 : ALIGN(8) {
        KEEP(*(.text.head))
        entry.o(.text .text.* .rodata .rodata.*)
        entry_native.o(.text .text.* .rodata .rodata.*)
        hsfc.o(.text .text.* .rodata .rodata.*)
        native_runtime.o(.text .text.* .rodata .rodata.*)
        . = ALIGN(8);
    } > CAVE_A
    .cave_b 0x408da000 : ALIGN(8) {
        nef.o(.text .text.* .rodata .rodata.*)
        *(.cave_b .cave_b.*)
        . = ALIGN(8);
    } > CAVE_B
    .assets 0x408df000 : ALIGN(8) { icons.o(.rodata .rodata.*) } > ASSETS
    .bad_rw (NOLOAD) : {
        *(.data .data.* .bss .bss.* COMMON .got .got.* .plt .plt.* .iplt .igot.plt .rela.*)
    }
    ASSERT(SIZEOF(.bad_rw) == 0, "writable or dynamic sections forbidden")
    /DISCARD/ : { *(.comment .comment.* .note.* .eh_frame* .ARM.attributes) }
}
