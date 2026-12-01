"""Use the live catch calculation for both Shadow and wild encounters."""
import math
import struct

from .analyze_game import FormatError, check_range, parse_dol
from .dol_text import reserve_dol_text
from .gift_move_hooks import _arena_guard, branch


# File offsets of the base-rate read, just after the native Master Ball and
# story exceptions. The same code then handles Ball, HP and status bonuses.
BASE_RATE_OFFSETS = {
    'GC6P01': 0x215C20, 'GC6E01': 0x21117C, 'GC6J01': 0x20C97C,
    'GXXP01': 0x218224, 'GXXE01': 0x2163E0, 'GXXJ01': 0x210D88,
}


def _rate_table(multiplier, minimum):
    return bytes(min(255, max(1, minimum, math.floor(rate * multiplier + 0.5)))
                 for rate in range(256))


def apply_capture_rules(original, current, game_id, options):
    guaranteed = options.guaranteed_capture
    multiplier = options.capture_rate_multiplier
    minimum = options.minimum_catch_rate
    report = {'guaranteed_capture': guaranteed, 'base_rate_multiplier': multiplier,
              'minimum_base_rate': minimum}
    if not guaranteed and multiplier == 1 and minimum == 0:
        return current, report

    xd = game_id.startswith('GXX')
    offset = BASE_RATE_OFFSETS[game_id]
    text_base = 0x800030A0 if xd else 0x80003000
    address = offset + text_base
    success = 0x3B800004 if xd else 0x3B600004  # li r28/r27,4
    read_rate = 0x57A3063E if xd else 0x57C3063E  # clrlwi r3,r29/r30,24
    read_ball = 0x5780063E if xd else 0x5760063E
    signature = struct.pack('>7I', 0x4082000C, success, 0x48000158,
                            read_rate, read_ball, 0x7CC301D6, 0x38A0000A)
    for data in (original, current):
        check_range(data, offset - 12, len(signature), 'native capture calculation')
        if data[offset - 12:offset + 16] != signature:
            raise FormatError('unexpected native capture calculation')

    output = bytearray(current)
    if guaranteed:
        # Enter the same four-shake path as the Master Ball. This sequence
        # runs after target selection and keeps the original Ball and item use.
        struct.pack_into('>I', output, offset, branch(address, address - 8))
        return bytes(output), report

    section_offset, ram, setter, store, code = reserve_dol_text(original, current, game_id)
    stub = ram + len(code)
    table = stub + 32
    # r0 is scratch here: the next native instruction loads the Ball bonus
    # into it. Keep LR/CR intact and return the new base rate in r3.
    code.extend(struct.pack('>5I',
        read_rate & ~(3 << 16),               # clrlwi r0,r29/r30,24
        0x3C600000 | (table >> 16),            # lis r3,table@h
        0x60630000 | (table & 0xFFFF),         # ori r3,r3,table@l
        0x7C6300AE,                           # lbzx r3,r3,r0
        branch(stub + 16, address + 4)))
    code.extend(bytes(12))
    code.extend(_rate_table(multiplier, minimum))
    end = ram + len(code)
    if end >= 0x81700000:
        raise FormatError('capture rules exceed the reserved arena')
    code[:32] = _arena_guard(end, store)
    if len(output) < section_offset:
        output.extend(bytes(section_offset - len(output)))
    output[section_offset:] = code
    for position, word in ((8, section_offset), (0x50, ram), (0x98, len(code)),
                           (setter - text_base, branch(setter, ram)),
                           (offset, branch(address, stub))):
        struct.pack_into('>I', output, position, word)
    result = bytes(output)
    parse_dol(result)
    return result, report
