OUTPUT_FORMAT("elf64-littleaarch64")
OUTPUT_ARCH(aarch64)

SECTIONS {
    . = 0x412C8000;
    .hdr : ALIGN(64) {
        KEEP(*(.hdr))
        . = ALIGN(64);
    }
    .text : ALIGN(16) {
        *(.text.entry)
        *(.text .text.*)
        . = ALIGN(8);
    }
    .rodata : ALIGN(8) {
        *(.rodata .rodata.*)
        . = ALIGN(8);
    }
    _anam_cave_end = .;
    ASSERT(_anam_cave_end <= 0x412CC000, "zf-anamorphic Slice 5 cave overflow (> 16 KiB)")
    /DISCARD/ : {
        *(.comment)
        *(.note.*)
        *(.eh_frame*)
        *(.ARM.*)
    }
}
