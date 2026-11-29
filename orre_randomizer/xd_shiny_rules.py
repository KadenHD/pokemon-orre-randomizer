"""Seeded PID policies for XD's starter and seven ordinary rewards."""
from __future__ import annotations

from dataclasses import dataclass
import struct

from .engine.analyze_game import FormatError, check_range, u32
from .engine.gift_move_hooks import branch
from .engine.shiny_rules import _Code, chance_threshold, rolls_starter_shiny, seeded_status
from .xd_battle_rules import TEXT1_TO_RAM, append_xd_dol_text
from .xd_gifts import GIFT_BASELINES
from .xd_poke_spot_shinies import qualified_native_rng

VERSION = "xd-seeded-shiny-status-v1"
GIFT_KEYS = tuple(row[0] for row in GIFT_BASELINES)


@dataclass(frozen=True)
class _Layout:
    starter_policy: int
    gift_setup: int
    hero_policy: int
    pid_call: int
    gift_dispatch: int
    tutorial_setup: int = 0
    tutorial_templates: int = 0


_LAYOUTS = {
    "GXXP01": _Layout(0x1CD784, 0x1C7324, 0x15143C, 0x4BFEE925, 0x1C702C, 0x1CD5B8, 0x2F7608),
    "GXXE01": _Layout(0x1CBCB0, 0x1C5A28, 0x14FB78, 0x4BFEE925, 0x1C5730, 0x1CBAE4, 0x2F5770),
    "GXXJ01": _Layout(0x1C6B54, 0x1C0EBC, 0x14AEA0, 0x4BFEEA09, 0x1C0C40),
}


def encounter_shiny(seed: str, options, key: str) -> bool | None:
    if not options.custom_shinies or key not in ("starter", *GIFT_KEYS) or rolls_starter_shiny(options, key):
        return None
    return seeded_status(seed, f"{VERSION}:{key}", options.shiny_chance_percent)


def _gift_policy_stub(address: int, owner_getter: int, mask: int) -> bytes:
    code = _Code(address)
    code.emit(0x381EFFF8, 0x28000006)  # addi r0,r30,-8; cmplwi r0,6
    code.conditional(0x41810000, "native_owner")  # only ordinary gift indices 8..14
    code.emit(0x38000000 | mask, 0x7C00F430, 0x540007FE,  # li; srw; clrlwi
              0xB0010028)  # sth r0,0x28(sp): high half of the catch-floor word
    code.label("native_owner")
    code.emit(branch(address + 4 * len(code.words), owner_getter))
    return code.finish()


def _starter_coin(address, continuation, rng, threshold):
    code = _Code(address)
    code.emit(0x9421FFE0, 0x90010008, 0x9061000C, 0x90810010,
              0x7C0802A6, 0x90010024, 0x7C000026, 0x90010014)
    code.call(rng)
    code.emit(0x5463801E, 0x90610018)
    code.call(rng)
    code.emit(0x5463043E, 0x80810018, 0x7C632378,
              0x3C800000 | (threshold >> 16), 0x60840000 | (threshold & 0xFFFF),
              0x7C032040, 0x38C00000)
    code.conditional(0x40800000, "ready")
    code.emit(0x3CC00001)  # lis r6,1: shiny mode in the high half of the starter argument
    code.label("ready")
    code.emit(0x80010014, 0x7C0FF120, 0x80010024, 0x7C0803A6,
              0x80010008, 0x8061000C, 0x80810010, 0x38210020)
    code.emit(branch(address + 4 * len(code.words), continuation))
    return code.finish()


def apply_shiny_rules(original: bytes, current: bytes, game_id: str, seed: str, options) -> tuple[bytes, dict]:
    report = {"version": VERSION, "enabled": options.custom_shinies}
    if not options.custom_shinies:
        return current, report
    layout = _LAYOUTS[game_id]
    hero = layout.hero_policy - 0x138
    starter = layout.starter_policy
    gift = layout.gift_setup
    pid_call = layout.pid_call
    tutorial = layout.tutorial_setup
    if len(current) < len(original):
        raise FormatError("XD shiny rules received a truncated executable")

    # Hero::pokemonGet uses the lower half of param+0x1C as the catch floor.
    # Carry the shiny mode in the upper half, ignored by the retail routine.
    # The OT SID/TID at param+0x10 is both saved and passed to the PID generator.
    signatures = {
        hero + 0x54: (0x801D001C, 0x38610008, 0x5404043E),
        hero + 0x6A0: (0x8063002C, 0x4E800020),  # getHeroRnd reads a word, then returns.
        layout.hero_policy - 0x20: (0x38A0FFFF, 0x38C00000, pid_call + 0x1C, 0x4800001C,
                                   0x80FD0010, 0x38610008, 0x3880FFFF, 0x38A0FFFF, 0x38C0FFFF, pid_call),
        starter: (0x38C00000, 0x380004E2, 0x90610030, 0x7FE3FB78 if tutorial else 0x7FC3F378,
                  0x3881001C, 0x38A00001, 0x90C10038, 0x9001003C, branch(starter + 0x20, hero, link=True)),
        layout.gift_dispatch: (0x389EFFF9, 0x38000000, 0x28040007, 0x90610028, 0x9001002C),
        gift: (0x7FE3FB78, branch(gift + 4, hero + 0x6A0, link=True), 0x8001001C, 0x5466001E,
               0x7FE3FB78, 0x3881000C, 0x5400043E, 0x38A00001, 0x7C003378, 0x9001001C,
               branch(gift + 0x28, hero, link=True)),
    }
    if tutorial:
        signatures[tutorial] = (0x80DD0010, 0x3881001C, 0x801D0014, 0x38A00001, 0x90610030,
                                0x7FE3FB78, 0x3BBD001C, 0x90C10038, 0x9001003C,
                                branch(tutorial + 0x24, hero, link=True))
        for slot in range(4):
            signatures[layout.tutorial_templates + slot * 0x1C + 0x10] = (0,)
    for offset, words in signatures.items():
        check_range(original, offset, 4 * len(words), "XD shiny policy")
        if any(u32(data, offset + i * 4) != word for data in (original, current) for i, word in enumerate(words)):
            raise FormatError(f"unexpected XD shiny policy instructions at {offset:#x}")

    statuses = {key: encounter_shiny(seed, options, key) for key in ("starter", *GIFT_KEYS)}
    # Reward switch indices 8..14 correspond to Hordel, Duking's three
    # trades and the three Mt. Battle prizes. Their argument block starts at
    # sp+0x0C, so param+0x1C is sp+0x28. Keep the original owner update at
    # sp+0x1C (param+0x10), which the PID generator also reads.
    mask = sum(int(statuses[key]) << (8 + slot) for slot, key in enumerate(GIFT_KEYS))
    patches = {
        layout.hero_policy: 0xA8DD001C,  # lha r6,0x1c(r29)
    }
    if statuses["starter"] is not None:
        patches[starter] = 0x3CC00000 | int(statuses["starter"])
    if tutorial:
        patches[tutorial] = 0x3CC0FFFF  # lis r6,-1 keeps the native policy and the zero catch floor.
    output = bytearray(current)
    for offset, word in patches.items():
        struct.pack_into(">I", output, offset, word)
    owner_getter = hero + 0x6A0 + TEXT1_TO_RAM
    owner_call = gift + 4 + TEXT1_TO_RAM
    patched, report["hooks"] = append_xd_dol_text(original, output, game_id, (
        (owner_call, branch(owner_call, owner_getter, link=True),
         lambda address, _continuation: _gift_policy_stub(address, owner_getter, mask)),
    ), link=True)
    if statuses["starter"] is None:
        rng = qualified_native_rng(original, current, game_id)
        threshold = chance_threshold(options.shiny_chance_percent)
        patched, starter_hooks = append_xd_dol_text(original, patched, game_id, (
            (starter + TEXT1_TO_RAM, 0x38C00000, lambda address, continuation:
             _starter_coin(address, continuation, rng, threshold)),
        ))
        report["hooks"].extend(starter_hooks)
    report["chance_percent"] = options.shiny_chance_percent
    report["statuses"] = statuses
    return patched, report
