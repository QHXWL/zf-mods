# Windows fixes for Zf Firmware Studio

[Home](../README.md) &nbsp;·&nbsp; [Windows app](windows-app.md) &nbsp;·&nbsp; [All guides](README.md)

<p align="center"><img src="images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../README.md#read-before-you-start)**

This is the full list of faults that were found and fixed while testing the Windows app on a real Windows 11 PC with a real Nikon Zf. They are fixed in v0.5.6.

- The real camera was read many times and written **three times**. First 3 blocks, after which it started and worked normally. Then the way back to Nikon's original and a full installation of all mods, 341 blocks and about 10 minutes each. A new backup after each was correct, byte for byte. After the installation the camera started normally, with version 03.01.02 and the mod menus. It was not started with Nikon's original in between. The app's own USB tool made the writes, not the window.
- "Test" means that an automated test failed before the fix and passes now.
- "Also macOS" means that the fault is in code that macOS uses too. Some other rows also change shared code, but their fault only shows on Windows.
- The review of these fixes found gaps in some of the earlier ones. They are listed too.

## 1. Safety of a write

| Fault | Fix | Proof |
|---|---|---|
| After a lost connection, a write could go on in a **second camera** with the same firmware, for example when the cable was plugged into the other camera. Both cameras then held a mix of old and new firmware. Also macOS. | Before the next block is written, the settings and calibration area and the bootloader are compared with the backup of this job. Another camera is refused, and nothing is written to it. | Test |
| After a reconnect in another USB socket, the camera gets a new port (COM number), and the write could not go on. Also macOS. | The new port is used only if exactly one camera is connected, its port was not there before the write, and it is provably the same camera. Reads never change to another port. | Test |
| If the cable stayed out, the app asked the missing port again and again: about 63 seconds until the final message (calculated from the measured 5 seconds per question). Also macOS. | The job ends right after the 25 seconds in which the cable can be plugged in again. | Test |
| The bootloader was only checked at the end of a write that had lost its connection. Also macOS. | It is also checked right after the reconnect, before the next block. | Test |
| After a lost connection, a recovery without a backup could go on in an unknown camera if the settings area was empty, because nothing was left to compare. Also macOS. | The app stops and says that it cannot tell whether this is the same camera. | Test |
| A recovery that also restores settings could go on in a second camera after a lost connection, because it rewrites the blocks in which two cameras differ. Also macOS. | The app compares all settings blocks except the interrupted one with what this camera must hold now, then tries again a few times. Another camera gets nothing. | Test |
| A group of blocks was sent again after a silent camera, without a check that it was still the same camera. Also macOS. | A write is never repeated before the camera was recognised. | Test |
| A cable that moved for a moment during the last check ended a complete write without the bootloader check and the final comparison. This gap came from an earlier fix during the same work. | The app waits up to ten seconds for the cable. | Test |
| macOS only: following a new port, an earlier fix during the same work, could take any port for the reconnected camera if the system did not tell its USB identity. | Such a port is not used. | Test |
| When the app refused another camera, it did not say what to do if it was the same camera after all. Also macOS. | The message adds: if this is the same camera, leave it switched on and use Recovery. The log says whether the bootloader equals the backup. | Test |
| The camera was recognised first after a lost connection, and other checks followed. A cable that moved again during these checks could go into another camera, and the write went on there. Also macOS. | The camera is recognised once more directly before the next block is written. | Test |
| An empty settings area hid the warning about a changed bootloader. Also macOS. This gap came from an earlier fix during the same work. | The bootloader is checked in this case too, and the warning is shown. | Test |
| Windows ended the app without a question when the user signed out or shut down during a transfer or a build. | The app holds this back and asks, like it does for Alt+F4. | Windows message checked in the running app, no real sign-out |

## 2. USB connection

| Fault | Fix | Proof |
|---|---|---|
| **Data was lost on a busy or slow processor.** Windows throws received USB data away if a program fetches it too late. With one processor core, 7 of 12 reads of 16 MiB ended some bytes short, and a complete backup failed. | `sapp.exe` runs with high priority. After that, 0 of 12 reads failed with one core, and two complete backups with one core were identical to the others. | Real camera, test |
| The app reserved a network port (28917) as its lock. Windows can reserve such ports for Hyper-V, WSL or Docker. The app then said that another copy was using the camera. | A named Windows lock (mutex). It is released when the program ends or crashes. Older versions do not see this lock. Do not run two versions at the same time. | Test |
| The search for the camera also used devices that Windows only remembered. A different device could be taken for the camera after it had received the old COM number. | Only devices that are connected now, with the USB identity of SAPP (1209:0001), count. | Test, real camera |
| A port held by another program gave a raw error text. Also macOS. | "Another program, or a write that still runs in the background, is using the camera's USB port ..." | Test, held port |
| With the older SAPP protocol, a camera that did not answer was called "disconnected", and a pulled cable gave a raw system error. Also macOS. | Each case has its own message. | Test, simulated port only |
| Older SAPP protocol: the receive queue was small. During a full read, a pulled cable was hidden behind a file error. A write that Windows cancelled said only "0 bytes". | Larger queue, a clear message, and no leftover file. | Test, simulated port only. No test covers the queue size. |
| If the window was closed by force during a backup, the helper and `sapp.exe` could wait for each other forever and keep the camera locked. Also macOS. | The helper keeps reading the output of `sapp.exe`. | Test |
| On a very busy PC, reads still lost some bytes in spite of the high priority: 18 of 40 reads of 16 MiB while a heavy test program ran. The loss was always noticed, but after three losses in a row the job gave up and blamed the cable. | A read with missing bytes is repeated. After three losses it goes on in pieces of 4 MiB, then of 1 MiB. If even eight tries for one small piece are not enough, the app says that the computer was too busy and that other programs should be closed. | Real camera under very heavy load: the old version gave up once, the new one passed 4 of 4 comparisons with every byte identical. Test |
| When the cable moved to another USB socket during a backup or a comparison, the app gave up after about 14 seconds and told the user to take the battery out, although the camera was fine. Also macOS. | A read waits up to 25 seconds for the cable, like a write. | Fault seen with a real cable, fix by test |
| Texts of `sapp.exe` were read with the system code page. The helper could crash on Chinese Windows when it was started by hand. | They are always read as UTF-8. | Test |

## 3. Files and folders

| Fault | Fix | Proof |
|---|---|---|
| A virus scanner that held a file for a moment stopped a backup or a write. | The app tries again for up to three seconds, only after "in use" and "access denied". | Test |
| A leftover temporary file made a finished read fail, also the final check after a write. | A leftover file is ignored. | Test |
| If `sapp.exe` could not rename its file, the reason was not shown, and the read was not repeated. Also macOS. | The read is repeated, and the reason is shown. | Test |
| With a very long folder name, one call for 64 blocks was longer than Windows allows. | Fewer blocks per call in such folders. The longest call now has 30,024 of 32,767 characters. | Test |
| Text files of a backup had Windows line endings. | They are the same on Windows and macOS. | Test |
| A folder without write access gave a raw error. Also macOS. | "The app cannot write to this folder. Choose another one." This comes before the backup starts. | Test |
| When `sapp.exe` failed after a transfer had begun, the progress lines could hide the reason, for example a full disk. Also macOS. | The message always contains the reason. | Test |
| Settings were not saved in folders with 243 characters or more. | They are saved. | Test |
| Choosing the same folder again threw the finished backup away and asked for a new one. | The backup stays. | Test |
| The root of a memory card was called a system folder. | It is called a memory card. It is still refused. | Test |
| **A write could stop halfway** if the backup folder disappeared and the app itself was in a write-protected folder, for example Program Files. `sapp.exe` could not use its lock file then. | Only in this case, `sapp.exe` puts an empty lock file into your Windows temporary folder. It deletes itself. | Test |
| Windows has its own error numbers for a removed drive. A drive that disappeared during a backup gave only a raw error. | "The app cannot reach the backup folder ..." | Test |
| A receipt with a wrong entry in a backup folder gave a raw Python error. Nothing was written. Also macOS. | "The backup is damaged. Choose another backup." | Test |
| A folder with a comma in its name was passed to Explorer without quotes. | It is passed in one piece. | Test of the call, not watched in Explorer |

## 4. Memory cards and drives

| Fault | Fix | Proof |
|---|---|---|
| A card that Windows cannot read, for example one without a file system, was missing from the list. | It is shown as unreadable, so that it can be formatted. Built-in drives are never shown this way. | Own virtual disk |
| "Open Disk Management" did nothing, because it needs administrator rights. | It is opened through the Windows shell, which asks for them. | The failure is proven, the fix was not tried in the running app |
| Built-in storage of small PCs (eMMC) could be shown as an SD card and offered for formatting. | A drive counts as a card only if Windows also calls it removable. The app refuses to format a built-in drive. | Test, not tried on such a PC |
| The Windows format window could be opened for a built-in hard drive, after the warnings. | It never opens for a built-in drive. | Test |
| An unreadable card was recognised only by its size, so a swapped card of the same size kept the approval. | The serial number counts too, if the reader gives it. | Code only |

## 5. Window

| Fault | Fix | Proof |
|---|---|---|
| Typing text that is not a port, for example Chinese, into the port field ended the app. | It is treated as an unknown port. | Test |
| **The pages were cut off in small windows.** The app is made for 1024x720. A smaller window, or a move to a screen with larger text, hid the right and lower parts. Also macOS. | Everything is drawn smaller as soon as the window is too small, and grows back with it. Ctrl + and Ctrl - still work as far as there is room. The smallest window is 640x450. | Test with seven small sizes in four languages, looked at in the running app |
| The first window was larger than a small screen with large scaling, for example 1366x768 at 150 %. | The window fits the screen. | Test |
| Long lists did not show that they go on. The list of drives showed 5 of 13 entries without a scroll bar. Also macOS. | The scroll bar is always visible. | Test in four languages |
| On small screens, the newest line of the transfer log was below the page. Also macOS. | The log is smaller there, and its newest line is always visible. | Test |
| Japanese text was higher than the Latin text next to it. | Both are on the same line. | Test |

## 6. Memory, processor and graphics

No special graphics card is needed: the app also runs with the software graphics of Windows. No advanced processor instructions such as AVX are needed; faster instructions are only used after a check at run time. With one processor core and software graphics, a transfer uses 39 % of the core for a 1366x720 window, and the window answers within 0.02 seconds. According to the program files, the oldest possible system is Windows 10 version 1607. This was not tried on such a PC.

| Change | Before | After |
|---|---|---|
| Window during a transfer, normal graphics (share of one core, real camera: 1.1 %) | 31 % | 1 % |
| Window during a transfer, without a graphics card (share of one core, 2586x1727 window) | 568 % | 198 % |
| Connection check on one processor core without a graphics card. Its moving bar used the whole core. | over 44 s | 2 s |
| Window, private memory | 493 MB | about 200 MB |
| Comparing a backup, peak memory | 191 MB | 62 MB |
| Backup, older SAPP protocol, peak memory | 275 MB | 162 MB |
| Recovery with settings (SNOR), peak memory | 402 MB | 276 MB |
| Loading settings from a full backup, peak memory | 168 MB | 129 MB |
| Checking a firmware image (EG) | 202 ms | 62 ms |
| Checking the body of a package | 507 ms | 170 ms |
| Window after a backup of a real camera, peak memory. The whole backup file was loaded to check it. | 624 MB | 422 MB |
| Finding Nikon's original AF models | 175 ms | 14 ms |

Every byte and every checksum is still checked. The second read of a backup must now always have the same SHA-256 as the backup itself. During a transfer, a build or the connection check, the window draws four pictures a second and shows no animations, so progress bars move in small steps. Two smaller savings were not measured: a finished package frees the parts that were already compared earlier, and an unreadable card is asked once instead of several times. All of these changes except the graphics memory also affect macOS.

## 7. Tests

| Change |
|---|
| Two window tests failed on every Windows PC because they named a `sapp.exe` that did not exist. |
| The test with a builder that writes the wrong Wi-Fi region also runs on Windows. The app refuses that build. |
| New tests: every list in four languages, small screens, text without single Windows font files, the ways to plug the cable in again. |
| The test of the transfer page checks the progress bar and the log that are really drawn, not only the values behind them. |
| The tests can run while the app itself uses the camera. |
| The USB tests run several at a time. The full build script now takes 8 minutes instead of 27, with the same tests. |
| The long recovery test may take up to 15 minutes. The old limit of 3 minutes was too short for a slow PC. |
| The package script called every clean end of the app a failure, because Windows PowerShell 5.1 had lost the exit code. |

## 8. Checked, no fault found

- **Speed:** a full read takes 43.3 seconds (Mac: 41 seconds). A complete backup takes 46.5 to 49.1 seconds.
- **Repeated backups:** 14 backups of the unchanged camera were identical.
- **Pulled cable:** after a real pull and reconnect in the same socket, the comparison went on after 6.7 seconds and found every byte identical. In another USB socket, the camera is found and read as well. That a read goes on by itself after such a move was fixed later and only tested with a simulation.
- **Sleep:** Windows accepts the request to stay awake during a transfer.
- **Closing by force during a write:** the helper finishes the write and the final check, and the next start of the app points to it. This was tested with the simulated camera.
- **Idle:** the window uses about 0 % of the processor.
- **Memory after use:** the window gives its memory back. It held 223 to 224 MB after each of three rounds with Nikon's file and a full backup.
- **Backup folder gone during a write:** the write and the final check still finish, because everything needed is in memory before the first write. This was tested with the simulated camera.
- **Same firmware as v0.5.5:** 21 builds (7 selections in 3 versions) were identical to those of the published app.
- **Wi-Fi region list:** all nine entries are there, in the right order.
- **Folders:** spaces, Chinese characters, a path of 201 characters and exFAT work. A full disk gives a clear message before the backup starts.

## 9. Not tested

- A write through the app's window, a write with a pulled cable, and the recovery of settings on a real camera.
- A memory card that was formatted in the camera, a locked BitLocker drive, a sleeping hard drive, and an empty card reader.
- OneDrive, network folders and Controlled Folder Access.
- Remote Desktop, two screens with different scaling, and a PC with 4 GB of memory.
- The older SAPP protocol with a real camera.
- A real sign-out or shutdown during a transfer.
- A PC with built-in eMMC storage, and a real SD card in a built-in reader.
- Building the update file from Nikon's file with `build-windows.ps1`.
- Writing with the new version from a Mac. There, the real camera was only read: 12 full reads on a busy Mac without a repeat, and one read that continued after the cable was out for 5.6 seconds.
