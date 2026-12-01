"""Reserve the shared, arena-guarded text section for runtime hooks."""

from .analyze_game import FormatError, parse_dol, u32
from .dol_regions import dol_layout
from .gift_move_hooks import TEXT_TO_RAM, _arena_guard, branch


def reserve_dol_text(original, current, game_id):
    text_base = 0x800030A0 if game_id.startswith("GXX") else TEXT_TO_RAM
    if game_id.startswith("GC6"):
        region = dol_layout(original)
        ram, setter, store = region.section_ram, region.set_arena_lo, region.arena_lo_store
    else:
        from ..xd_battle_rules import ARENA
        ram, setter, store = ARENA[game_id]
    offset = (len(original) + 31) & ~31
    size = u32(current, 0x98)
    header = (8, 0x50, 0x98)
    if (len(current) < len(original) or any(u32(original, p) for p in header)
            or any(current[p:p + 4] != original[p:p + 4]
                   for p in range(0, 0x100, 4) if p not in header)
            or u32(original, setter - text_base) != store):
        raise FormatError("unexpected DOL text reservation")
    if size:
        if ((u32(current, 8), u32(current, 0x50)) != (offset, ram)
                or size % 32 or offset + size != len(current)
                or current[offset:offset + 32] != _arena_guard(ram + size, store)
                or u32(current, setter - text_base) != branch(setter, ram)):
            raise FormatError("invalid existing DOL text reservation")
        code = bytearray(current[offset:])
    else:
        if (len(current) != len(original) or u32(current, 8) or u32(current, 0x50)
                or u32(current, setter - text_base) != store):
            raise FormatError("invalid initial DOL text reservation")
        code = bytearray(32)
    descriptor = parse_dol(original)
    if (descriptor["bss_ram_address"] + descriptor["bss_size"] > ram
            or any(s["ram_address"] + s["size"] > ram for s in descriptor["sections"])):
        raise FormatError("reserved DOL text overlaps native memory")
    return offset, ram, setter, store, code
