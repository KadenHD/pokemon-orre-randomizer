import hashlib
import json
import struct
import unittest
from dataclasses import replace
from unittest.mock import patch

from orre_randomizer.engine.analyze_game import FormatError, u32
from orre_randomizer.engine.capture_rules import BASE_RATE_OFFSETS, apply_capture_rules
from orre_randomizer.engine.dol_regions import PAL
from orre_randomizer.options import Options
from orre_randomizer.presets import recommended_preset, species_preset
from orre_randomizer.profiles import (
    PREVIOUS_STARTER_SHINY_ENGINE, PREVIOUS_XD_STARTER_SHINY_ENGINE,
    _canonical, configuration_data, parse_profile, parse_xd_profile,
)
from orre_randomizer.xd import XDOptions
from orre_randomizer.xd_battle_rules import ARENA
from tests.test_xd_shadow_shinies import WrapperMachine


def _dol(game):
    xd = game.startswith('GXX')
    offset = BASE_RATE_OFFSETS[game]
    base = 0x800030A0 if xd else 0x80003000
    _, setter, store = ARENA[game] if xd else (PAL.section_ram, PAL.set_arena_lo, PAL.arena_lo_store)
    dol = bytearray(offset + 17)  # Deliberately unaligned end.
    for pos, word in ((4, 0x100), (0x4C, base + 0x100), (0x94, len(dol) - 0x100),
                      (0xE0, base + 0x100), (setter - base, store)):
        struct.pack_into('>I', dol, pos, word)
    dol[offset - 12:offset + 16] = bytes.fromhex(
        '4082000c3b8000044800015857a3063e5780063e7cc301d638a0000a' if xd else
        '4082000c3b6000044800015857c3063e5760063e7cc301d638a0000a')
    return bytes(dol), offset, base


class CaptureRuleTests(unittest.TestCase):
    def test_off_by_default_and_selectable_in_both_games(self):
        for options in (Options.none(), recommended_preset(), species_preset(),
                        XDOptions.unchanged(), XDOptions.recommended(), XDOptions.species_only()):
            self.assertFalse(options.guaranteed_capture)
        for options, parser, previous_engine in (
            (Options.none(), parse_profile, PREVIOUS_STARTER_SHINY_ENGINE),
            (XDOptions.unchanged(), parse_xd_profile, PREVIOUS_XD_STARTER_SHINY_ENGINE),
        ):
            payload = configuration_data('capture-test', replace(options, guaranteed_capture=True))
            self.assertTrue(parser(json.dumps(payload).encode()).options.guaranteed_capture)
            del payload['configuration_sha256']
            del payload['options']['guaranteed_capture']
            payload['engine_version'] = previous_engine
            if 'app_version' in payload:
                payload['app_version'] = '2.1.10'
            payload['configuration_sha256'] = hashlib.sha256(_canonical(payload)).hexdigest()
            self.assertFalse(parser(json.dumps(payload).encode()).options.guaranteed_capture)

    def test_guaranteed_throw_takes_the_native_success_path(self):
        options = replace(Options.none(), guaranteed_capture=True, minimum_catch_rate=200)
        for game in BASE_RATE_OFFSETS:
            with self.subTest(game=game):
                original, offset, base = _dol(game)
                self.assertIs(apply_capture_rules(original, original, game, Options.none())[0], original)
                result, _ = apply_capture_rules(original, original, game, options)
                self.assertEqual(result[:offset], original[:offset])
                self.assertEqual(result[offset + 4:], original[offset + 4:])
                machine = WrapperMachine(b'')
                machine.pc = offset + base
                machine.memory.update({base + i: result[i] for i in range(offset - 12, offset + 4)})
                machine.store(base + offset + 0x154, 0x4E800020, 4)
                before = machine.reg.copy()
                before[28 if game.startswith('GXX') else 27] = 4
                machine.run()
                self.assertEqual(machine.reg, before)
                changed = bytearray(original)
                changed[offset - 8] ^= 0x01
                with self.assertRaises(FormatError):
                    apply_capture_rules(original, changed, game, options)

    def test_base_rate_lookup_applies_minimum_and_clamps_before_native_math(self):
        for game in ('GC6P01', 'GXXP01'):
            original, offset, base = _dol(game)
            for multiplier, minimum, cases in (
                (5, 0, {3: 15, 45: 225, 51: 255, 52: 255, 255: 255}),
                (2.25, 80, {3: 80, 36: 81, 50: 113, 255: 255}),
                (5, 255, {0: 255, 3: 255, 255: 255}),
            ):
                options = replace(Options.none(), capture_rate_multiplier=multiplier, minimum_catch_rate=minimum)
                with patch('orre_randomizer.engine.dol_text.dol_layout', return_value=PAL):
                    result, _ = apply_capture_rules(original, original, game, options)
                text, ram = u32(result, 8), u32(result, 0x50)
                for rate, expected in cases.items():
                    with self.subTest(game=game, multiplier=multiplier, minimum=minimum, rate=rate):
                        machine = WrapperMachine(b'')
                        machine.pc = base + offset
                        machine.memory.update({ram + i: value for i, value in enumerate(result[text:])})
                        machine.store(machine.pc, u32(result, offset), 4)
                        machine.store(machine.pc + 4, 0x4E800020, 4)
                        machine.reg[29 if game.startswith('GXX') else 30] = 0x12340000 | rate
                        before = machine.reg.copy()
                        machine.run()
                        self.assertEqual(machine.reg[3], expected)
                        self.assertEqual(machine.reg[4:], before[4:])
