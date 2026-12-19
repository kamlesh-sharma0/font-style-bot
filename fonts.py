#!/usr/bin/env python3
"""
fonts.py - Unicode "font style" converters for the Telegram font bot.

Har converter ek function hai: str -> str.
Yeh mathematical alphanumeric symbols aur Unicode ke other blocks ka istemal
karke normal text ko alag-alag "fonts" me badalta hai (sirf Unicode, koi
image nahi - isliye yeh har client me copy-paste hota hai).
"""

from __future__ import annotations


# ---------------------------------------------------------------------------
# Range-based mapper (A-Z, a-z, 0-9 ko alag Unicode blocks se map karta hai)
# ---------------------------------------------------------------------------
def _mapper(up: int, low: int, digit: int | None = None, overrides: dict | None = None):
    ov = overrides or {}

    def conv(text: str) -> str:
        out = []
        for ch in text:
            if ch in ov:
                out.append(ov[ch])
                continue
            o = ord(ch)
            if "A" <= ch <= "Z":
                out.append(chr(up + o - 65))
            elif "a" <= ch <= "z":
                out.append(chr(low + o - 97))
            elif "0" <= ch <= "9" and digit is not None:
                out.append(chr(digit + o - 48))
            else:
                out.append(ch)
        return "".join(out)

    return conv


# Unicode Mathematical Alphanumeric Symbols blocks
bold_serif = _mapper(0x1D400, 0x1D41A, 0x1D7CE)
italic_serif = _mapper(0x1D434, 0x1D44E, 0x1D7CE, {"h": "\u210e"})
bold_italic_serif = _mapper(0x1D468, 0x1D482, 0x1D7CE)
script = _mapper(0x1D49C, 0x1D4B6)
bold_script = _mapper(0x1D4D0, 0x1D4EA)
fraktur = _mapper(0x1D504, 0x1D51E, None, {
    "C": "\u212d", "H": "\u210c", "I": "\u2111", "R": "\u211c", "Z": "\u2128",
})
bold_fraktur = _mapper(0x1D56C, 0x1D586)
double_struck = _mapper(0x1D538, 0x1D552, 0x1D7D8, {
    "C": "\u2102", "H": "\u210d", "N": "\u2115", "P": "\u2119",
    "Q": "\u211a", "R": "\u211d", "Z": "\u2124",
})
sans_bold = _mapper(0x1D5D4, 0x1D5EE, 0x1D7EC)
sans_italic = _mapper(0x1D608, 0x1D622, 0x1D7E2)
sans_bold_italic = _mapper(0x1D63C, 0x1D656, 0x1D7EC)
monospace = _mapper(0x1D670, 0x1D68A, 0x1D7F6)


# ---------------------------------------------------------------------------
# Other fancy Unicode styles
# ---------------------------------------------------------------------------
_SMALL_CAPS = dict(zip(
    "abcdefghijklmnopqrstuvwxyz",
    "ᴀʙᴄᴅᴇꜰɢʜɪᴊᴋʟᴍɴᴏᴘQʀꜱᴛᴜᴠᴡxʏᴢ",
))


def small_caps(text: str) -> str:
    return "".join(_SMALL_CAPS.get(c, c) for c in text)


_UPSIDE_DOWN = dict(zip(
    "abcdefghijklmnopqrstuvwxyz"
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    "0123456789"
    ".,?!'\"()[]{}<>_&;:",
    "ɐqɔpǝɟƃɥᴉɾʞlɯuodbɹsʇnʌʍxʎz"      # a-z
    "∀ᙠƆᗡƎℲ⅁HIſʞ˥WNOԀΌᴚS⊥∩ΛMX⅄Z"      # A-Z
    "0ᄅƐƐhᔭ9L86"                       # 0-9
    "⋅,¿¡‘”)(][}{><‾⅋；:",               # punctuation
))


def upside_down(text: str) -> str:
    return "".join(_UPSIDE_DOWN.get(c, c) for c in reversed(text))


def fullwidth(text: str) -> str:
    out = []
    for c in text:
        o = ord(c)
        if 0x21 <= o <= 0x7E:
            out.append(chr(o + 0xFEE0))
        elif c == " ":
            out.append("\u3000")
        else:
            out.append(c)
    return "".join(out)


def circled(text: str) -> str:
    out = []
    for c in text:
        o = ord(c)
        if "A" <= c <= "Z":
            out.append(chr(0x24B6 + o - 65))
        elif "a" <= c <= "z":
            out.append(chr(0x24D0 + o - 97))
        elif c == "0":
            out.append("\u24EA")
        elif "1" <= c <= "9":
            out.append(chr(0x245F + o - 48))
        else:
            out.append(c)
    return "".join(out)


def squared(text: str) -> str:
    out = []
    for c in text:
        o = ord(c)
        if "A" <= c <= "Z":
            out.append(chr(0x1F150 + o - 65))
        elif "a" <= c <= "z":
            out.append(chr(0x1F150 + o - 97))
        elif "0" <= c <= "9":
            out.append(chr(0x24FF - o + 48) if c == "0" else chr(0x2775 + o - 48))
        else:
            out.append(c)
    return "".join(out)


_SUPER = dict(zip(
    "abcdefghijklmnopqrstuvwxyz0123456789+-=()",
    "ᵃᵇᶜᵈᵉᶠᵍʰⁱʲᵏˡᵐⁿᵒᵖqʳˢᵗᵘᵛʷˣʸᶻ⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾",
))
_SUB = dict(zip(
    "abcdefghijklmnopqrstuvwxyz0123456789+-=()",
    "ₐᵦ𝒸𝒹ₑ𝒻𝓰ₕᵢⱼₖₗₘₙₒₚqᵣₛₜᵤᵥ𝓌ₓᵧ𝓏₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎",
))


def superscript(text: str) -> str:
    return "".join(_SUPER.get(c, c) for c in text)


def subscript(text: str) -> str:
    return "".join(_SUB.get(c, c) for c in text)


def wobble(text: str) -> str:
    """Alternate normal/bold letters - thoda playful 'wavy' effect."""
    out = []
    for i, c in enumerate(text):
        if i % 2 == 1 and ("A" <= c <= "Z" or "a" <= c <= "z"):
            out.append(bold_serif(c))
        else:
            out.append(c)
    return "".join(out)


# ---------------------------------------------------------------------------
# Style catalogue - order hi keyboard me dikhta hai
# ---------------------------------------------------------------------------
STYLES: list[tuple[str, object]] = [
    ("Bold Serif", bold_serif),
    ("Italic Serif", italic_serif),
    ("Bold Italic", bold_italic_serif),
    ("Elegant Script", script),
    ("Bold Script", bold_script),
    ("Fraktur", fraktur),
    ("Bold Fraktur", bold_fraktur),
    ("Double-struck", double_struck),
    ("Sans Bold", sans_bold),
    ("Sans Italic", sans_italic),
    ("Sans Bold Italic", sans_bold_italic),
    ("Monospace", monospace),
    ("Small Caps", small_caps),
    ("Upside Down", upside_down),
    ("Fullwidth", fullwidth),
    ("Circled", circled),
    ("Squared", squared),
    ("Superscript", superscript),
    ("Subscript", subscript),
    ("Wobble", wobble),
]


def render(text: str, index: int) -> str:
    """Ek style ka converted text return karta hai."""
    return STYLES[index][1](text)


def all_styles(text: str) -> list[tuple[str, str]]:
    return [(name, fn(text)) for name, fn in STYLES]
