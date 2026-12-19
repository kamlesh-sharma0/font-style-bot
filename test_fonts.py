#!/usr/bin/env python3
"""Token-free local tests for fonts.py"""
import fonts

SAMPLE = "Aa Bb Zz 0123 .!?"

fail = 0
assert len(fonts.STYLES) == 20, "20 styles expected"

for idx, (name, fn) in enumerate(fonts.STYLES):
    out = fn(SAMPLE)
    assert isinstance(out, str), name
    assert out, name
    if out == SAMPLE and name not in ("Wobble",):
        # styles that genuinely change nothing for this sample are suspicious
        print(f"WARN: {name} returned unchanged: {out!r}")
    print(f"{idx + 1:2}. {name:18} -> {out}")

# Specific known codepoints
assert fonts.bold_serif("A") == "\U0001d400"
assert fonts.bold_serif("a") == "\U0001d41a"
assert fonts.bold_serif("0") == "\U0001d7ce"
assert fonts.double_struck("R") == "\u211d"  # blackboard R special
assert fonts.fraktur("R") == "\u211c"
assert fonts.fullwidth("A") == "\uff21"
assert fonts.circled("A") == "\u24b6"
assert fonts.circled("0") == "\u24ea"
assert fonts.upside_down("abc") == "ɔqɐ"
assert fonts.small_caps("a") == "\u1d00"
assert fonts.superscript("2") == "\u00b2"
assert fonts.subscript("2") == "\u2082"

# all_styles shape
alls = fonts.all_styles("Test")
assert len(alls) == 20
assert alls[0][0] == "Bold Serif"

print("\nALL TESTS PASSED")
