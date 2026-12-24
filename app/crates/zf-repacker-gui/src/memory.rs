//! macOS keeps large freed blocks for the process, and a block that was shrunk is never used again.
//! The window would grow by a whole backup with every check. Large blocks therefore come straight
//! from the system and go back as soon as they are freed. Windows does this by itself.

use std::{
    alloc::{GlobalAlloc, Layout, System},
    ffi::{c_int, c_void},
    ptr,
};

const LARGE: usize = 4 << 20;
/// The smallest page size of a Mac. A mapping starts at a page.
const PAGE: usize = 4096;

unsafe extern "C" {
    fn mmap(addr: *mut c_void, len: usize, prot: c_int, flags: c_int, fd: c_int, offset: i64) -> *mut c_void;
    fn munmap(addr: *mut c_void, len: usize) -> c_int;
}

struct ReturnLargeBlocks;

fn large(layout: &Layout) -> bool {
    layout.size() >= LARGE && layout.align() <= PAGE
}

#[global_allocator]
static ALLOCATOR: ReturnLargeBlocks = ReturnLargeBlocks;

// SAFETY: the layout alone decides where a block comes from, so it always goes back to the same place.
unsafe impl GlobalAlloc for ReturnLargeBlocks {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        if !large(&layout) {
            return unsafe { System.alloc(layout) };
        }
        // PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANON. The pages are zero.
        let block = unsafe { mmap(ptr::null_mut(), layout.size(), 0x1 | 0x2, 0x0002 | 0x1000, -1, 0) };
        // MAP_FAILED is -1.
        if block.addr() == usize::MAX { ptr::null_mut() } else { block.cast() }
    }

    unsafe fn alloc_zeroed(&self, layout: Layout) -> *mut u8 {
        unsafe { if large(&layout) { self.alloc(layout) } else { System.alloc_zeroed(layout) } }
    }

    unsafe fn dealloc(&self, block: *mut u8, layout: Layout) {
        if large(&layout) {
            unsafe { munmap(block.cast(), layout.size()) };
        } else {
            unsafe { System.dealloc(block, layout) };
        }
    }

    unsafe fn realloc(&self, block: *mut u8, layout: Layout, size: usize) -> *mut u8 {
        // SAFETY: the caller guarantees a valid new size for this alignment.
        let new = unsafe { Layout::from_size_align_unchecked(size, layout.align()) };
        if !large(&layout) && !large(&new) {
            return unsafe { System.realloc(block, layout, size) };
        }
        unsafe {
            let moved = self.alloc(new);
            if !moved.is_null() {
                ptr::copy_nonoverlapping(block, moved, layout.size().min(size));
                self.dealloc(block, layout);
            }
            moved
        }
    }
}

#[cfg(test)]
mod tests {
    fn in_use() -> u64 {
        let out = std::process::Command::new("/usr/bin/footprint")
            .args(["-f", "bytes", &std::process::id().to_string()])
            .output()
            .unwrap();
        let text = String::from_utf8_lossy(&out.stdout).into_owned();
        let line = text.lines().find(|l| l.trim_start().starts_with("phys_footprint:")).unwrap();
        line.split_whitespace().nth(1).unwrap().parse().unwrap()
    }

    #[test]
    fn a_backup_leaves_no_memory_behind() {
        let before = in_use();
        for round in 0..5_u8 {
            // Like the settings taken from a full backup: 128 MiB, of which the end is kept.
            let mut image = vec![round + 1; 128 << 20];
            image.drain(..90 << 20);
            image.shrink_to_fit();
            assert!(image.len() == 38 << 20 && image.iter().all(|&b| b == round + 1));
            // Grow over the limit and back.
            let mut small = vec![round; 1000];
            small.resize(9 << 20, 7);
            small.truncate(1000);
            small.shrink_to_fit();
            assert!(small.iter().all(|&b| b == round));
        }
        // Other tests run at the same time. Without the fix this is over 600 MB.
        let left = in_use().saturating_sub(before);
        assert!(left < 300 << 20, "{left} bytes are still in use");
    }
}
