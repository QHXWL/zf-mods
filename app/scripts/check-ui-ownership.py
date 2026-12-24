"""Reject duplicate GUI entry points at the workflow boundaries in APP-AUDIT.md."""
from pathlib import Path
import re

src = Path(__file__).resolve().parents[1] / "crates/zf-repacker-gui/src"
# One direct call site per external operation, one definition per shared control.
calls = {
    "app.rs": ("classify_path", "resolve_bank_selection", "resolve_current_banks",
               "build_banks",
               "repack_package", "stage_package_to_sd_with_progress", "save_prefs",
               "SappBackgroundJob::spawn", "widgets::install_mode_switcher"),
    "theme/locale.rs": ("set_fonts",),
    "views/build_fw.rs": ("widgets::hold_to_confirm_sd_button",),
}
definitions = {
    "app.rs": ("start_build", "set_tab", "spawn_sapp_cmd", "flush_prefs"),
    "views/shared.rs": ("render_build_destination", "render_build_result",
                        "sd_target_picker", "drive_choices"),
    "widgets.rs": ("hold_to_confirm_sd_button", "theme_toggle_compact"),
}

sources = {}
for path in src.rglob("*.rs"):
    if path.name.startswith("._") or path.name.endswith("_tests.rs") or not path.is_file():
        continue
    production = path.read_text(encoding="utf-8").split("#[cfg(test)]", 1)[0]
    sources[path.relative_to(src).as_posix()] = re.sub(r"//[^\n]*", "", production)

errors = []
for group, prefix in [(calls, r"(?<!fn )\b"), (definitions, r"\bfn\s+")]:
    for owner, names in group.items():
        for name in names:
            pattern = re.compile(prefix + re.escape(name) + r"\s*\(")
            sites = [file for file, code in sources.items() for _ in pattern.finditer(code)]
            if sites != [owner]:
                errors.append(f"{name} expected once in {owner}, found {sites}")
if any(re.search(r"\bstage_package_to_sd\s*\(", code) for code in sources.values()):
    errors.append("GUI staging must report progress")
if errors:
    raise SystemExit("\n".join(errors))
print("GUI ownership checks passed")
