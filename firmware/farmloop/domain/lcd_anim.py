"""Pre-baked 5x8 glyphs: two-plant startup logo, leaf/star sparkles, fade tiles."""

# Ordered-dither density glyphs 1..8 (slot 0 lightest .. slot 7 solid).
FADE_GLYPHS = bytes((
    17, 0, 4, 0, 17, 0, 0, 0,
    21, 0, 20, 0, 21, 0, 5, 0,
    21, 8, 21, 2, 21, 8, 21, 0,
    21, 10, 21, 10, 21, 10, 21, 10,
    31, 10, 23, 10, 29, 10, 23, 10,
    31, 26, 31, 10, 31, 11, 31, 10,
    31, 31, 31, 14, 31, 27, 31, 14,
    31, 31, 31, 31, 31, 31, 31, 31,
))

# Two pixel plants (6 unique glyphs, shared pots) + leaf/star sparkle glyphs.
# Slots: 0..5 plant tiles, 6 leaf, 7 star.
STARTUP_GLYPHS = bytes((
    2, 6, 14, 15, 7, 3, 1, 1,
    8, 12, 14, 30, 28, 24, 16, 16,
    1, 3, 7, 14, 12, 1, 1, 1,
    16, 24, 28, 14, 6, 16, 16, 16,
    1, 1, 1, 1, 15, 15, 7, 7,
    16, 16, 16, 16, 30, 30, 28, 28,
    0, 6, 15, 14, 12, 0, 0, 0,
    4, 4, 31, 4, 4, 0, 0, 0,
))

# Startup frames: (duration_ms, top_codes_16, bottom_codes_16).
STARTUP_FRAMES = [
    (350, b'                ', b'     \x04\x05  \x04\x05     '),
    (400, b'     \x00\x01  \x02\x03     ', b'     \x04\x05  \x04\x05     '),
    (220, b'  \x07  \x00\x01  \x02\x03  \x07 \x06', b'   \x06 \x04\x05  \x04\x05 \x06   '),
    (220, b'   \x06 \x00\x01  \x02\x03 \x07   ', b' \x07   \x04\x05  \x04\x05\x07  \x06 '),
    (220, b' \x06   \x00\x01  \x02\x03   \x06 ', b'  \x07  \x04\x05  \x04\x05  \x07  '),
    (220, b'\x07   \x06\x00\x01  \x02\x03    \x06', b' \x06 \x07 \x04\x05  \x04\x05   \x07 '),
    (220, b'  \x07  \x00\x01  \x02\x03  \x07 \x06', b'   \x06 \x04\x05  \x04\x05 \x06   '),
    (220, b'   \x06 \x00\x01  \x02\x03 \x07   ', b' \x07   \x04\x05  \x04\x05\x07  \x06 '),
]
