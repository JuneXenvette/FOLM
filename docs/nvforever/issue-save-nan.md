# NVForever issue draft: a NaN script float makes the save unloadable

**Seen:** 2026-12-10, NVForever 0.9.2. Every save after a while fails to load:
`the save could not be loaded: ... Save 6.nvfsave: invalid type: null, expected f64`, and the game falls back to
the main menu (looks like a crash to the player).

**Cause:** MCM 1.5.1's `MCMScaleScript` (quest MCMScale) runs `fmod fVTemp2 fVInc2` with `fVInc2` 0 when a setting
has fewer than three sliders, so `fVTemp2/3` and `fVTemp2Old/3Old` become NaN. The save writes them as
`{"num":null}` (JSON has no NaN) and the reader wants an f64. The original game saves the NaN and loads it back.

**Ask:** write non-finite floats in a form the reader takes back (or read null as NaN), so one script's bad maths
can't lose a save. Optionally a load-time note naming the script and variable.

**Workaround:** ~/FOLM-personal/tools/fix_nvf_save_nan.py sets those variables to 0 (MCM works them out again
when a slider opens).
