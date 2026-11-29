"""XD treasure safeguards and the starter/reward shiny preview contract."""

import struct
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from orre_randomizer.engine.analyze_game import u32
from orre_randomizer.engine.gift_move_hooks import branch
from orre_randomizer.engine.shop_stones import pack_shop_lists, read_shops
from orre_randomizer.xd_item_rules import (
    CASH_SHOPS, ITEM_COUNT, ITEM_SIZE, TREASURE_SIZE, apply_field_items, apply_shop_items,
)
from orre_randomizer.xd_shiny_rules import GIFT_KEYS, _gift_policy_stub, _starter_coin, encounter_shiny
from tests.test_hd_text_runtime import TextPPC


class XDItemRulesTests(unittest.TestCase):
    def setUp(self):
        self.treasure, self.items = 0x100, 0x1000
        self.rel = bytearray(self.items + ITEM_COUNT * ITEM_SIZE)
        for item, bag, effect, price in ((1, 1, 0, 0), (2, 1, 0, 1200), (3, 1, 0, 600),
                                         (13, 2, 1, 300), (14, 2, 2, 300), (93, 2, 48, 2100),
                                         (301, 4, 0, 3000), (312, 4, 0, 3000), (361, 2, 0, 300)):
            pos = self.items + item * ITEM_SIZE
            self.rel[pos], self.rel[pos + 4] = bag, effect
            struct.pack_into(">H", self.rel, pos + 6, price)
            struct.pack_into(">2I", self.rel, pos + 0x10, item + 5000, item + 6000)
        self.options = SimpleNamespace(randomize_field_items=True, randomize_shop_items=True,
                                       items_similar_value=True, keep_capture_items=True, shop_keep_healing=True,
                                       shop_keep_capture_items=False)

    def test_treasures_change_only_item_ids_and_keep_progression(self):
        original = (1, 2, 13, 93, 508, 511, 538)
        for index, item in enumerate(original):
            pos = self.treasure + index * TREASURE_SIZE
            struct.pack_into(">BB5HI3I", self.rel, pos, 0x24, 3, 4, 5, 6, 7, 0, item, 9, 10, 11)
        with patch("orre_randomizer.xd_item_rules._table_offsets", return_value=(self.treasure, self.items)):
            result, report = apply_field_items(self.rel, self.rel, "seed", self.options)
            self.options.keep_capture_items = False
            unrestricted, _ = apply_field_items(self.rel, self.rel, "seed", self.options)
        healing = self.treasure + 2 * TREASURE_SIZE + 0xC
        expected = self.rel.copy()
        struct.pack_into(">I", expected, healing, 14)
        self.assertEqual(result, expected)
        self.assertEqual(report["changed_records"], 1)
        self.assertEqual(u32(unrestricted, self.treasure + TREASURE_SIZE + 0xC), 3)
        self.assertEqual(u32(unrestricted, self.treasure + 0xC), 1)

    def test_cash_items_preserve_stones_special_stock_and_shared_suffixes(self):
        layout = {"item_offset": 0x300, "item_count": 184, "shop_offset": 0x1C8, "shop_count": 21}
        stocks = [[2, 13, 301, 93, 511] if index in CASH_SHOPS else [301, 538] for index in range(21)]
        array, starts, _ = pack_shop_lists(stocks, layout["item_count"])
        shop = bytearray(0x300 + 2 * len(array))
        struct.pack_into(f">{len(array)}H", shop, 0x300, *array)
        for index, start in enumerate(starts):
            struct.pack_into(">BBH", shop, 0x1C8 + 4 * index, 0 if index in CASH_SHOPS else 1, 0, start)
        with (patch("orre_randomizer.xd_item_rules._table_offsets", return_value=(self.treasure, self.items)),
              patch("orre_randomizer.xd_item_rules.shop_layout", return_value=layout)):
            result, report = apply_shop_items(self.rel, shop, "GXXE01", "seed", self.options)
        self.assertEqual(report["changed_records"], len(CASH_SHOPS))
        self.assertEqual(result[:0x300], shop[:0x300])
        self.assertEqual([row["items"] for row in read_shops(result, layout)], [
            [2, 13, 312, 93, 511] if index in CASH_SHOPS else stocks[index] for index in range(21)
        ])

    def test_unrestricted_treasures_use_the_seed_across_safe_item_categories(self):
        self.rel[self.treasure + 1] = 1
        struct.pack_into(">I", self.rel, self.treasure + 0xC, 13)
        self.options.items_similar_value = False
        outputs = set()
        with patch("orre_randomizer.xd_item_rules._table_offsets", return_value=(self.treasure, self.items)):
            for seed in range(20):
                result, _ = apply_field_items(self.rel, self.rel, str(seed), self.options)
                repeated, _ = apply_field_items(self.rel, self.rel, str(seed), self.options)
                self.assertEqual(result, repeated)
                chosen = u32(result, self.treasure + 0xC)
                self.assertNotIn(chosen, (1, 13, 93, 361))
                outputs.add(chosen)
        self.assertGreater(len(outputs), 1)
        self.assertTrue(outputs & {2, 3})  # A healing chest can now contain a Ball.
        self.assertTrue(outputs & {301, 312})  # Or a TM, without any progression item.


class XDShinyRulesTests(unittest.TestCase):
    def test_starter_coin_uses_two_native_draws_and_preserves_the_constructor(self):
        address, continuation, rng = 0x80540000, 0x801CFC28, 0x8025DD44
        for draws, policy in (((0x7FFF, 0xFFFF), 1), ((0x8000, 0), 0)):
            with self.subTest(draws=draws):
                machine = TextPPC()
                previous = machine.reg[:]
                cr, lr = machine.cr, machine.lr
                pending = iter(draws)

                def native_random(state):
                    state.calls.append(state.pc)
                    state.reg[0], state.reg[3], state.reg[4] = 12, next(pending), 0x80402000
                    state.pc = state.lr

                machine.external[rng] = native_random
                machine.load_code(address, _starter_coin(address, continuation, rng, 0x80000000))
                machine.pc = address
                machine.run(continuation)
                previous[6] = policy << 16
                self.assertEqual(machine.reg, previous)
                self.assertEqual((machine.cr, machine.lr), (cr, lr))
                self.assertEqual(machine.calls, [rng, rng])

    def test_midrate_starter_shininess_is_unknown_while_reward_shininess_is_seeded(self):
        options = SimpleNamespace(custom_shinies=True, shiny_chance_percent=50,
                                  roll_starter_shiny_in_game=True)
        self.assertIsNone(encounter_shiny("shiny-test", options, "starter"))
        self.assertIs(encounter_shiny("shiny-test", options, GIFT_KEYS[0]), True)
        for rate in (0, 100):
            options.shiny_chance_percent = rate
            self.assertIs(encounter_shiny("shiny-test", options, "starter"), rate == 100)

    def test_reward_policy_preserves_owner_and_writes_to_catch_floor(self):
        address, getter = 0x80530000, 0x80154A44
        mask = (1 << 8) | (1 << 12) | (1 << 14)
        self.assertEqual(struct.unpack(">8I", _gift_policy_stub(address, getter, mask)), (
            0x381EFFF8,  # Index 8 becomes zero.
            0x28000006,  # The last supported index is 14.
            0x41810014,  # Unsupported indices jump straight to the owner getter.
            0x38000000 | mask,
            0x7C00F430,  # Shift by the original gift index.
            0x540007FE,  # Keep the requested policy bit.
            0xB0010028,  # Store at sp+0x28, leaving the OT word at sp+0x1C intact.
            branch(address + 0x1C, getter),
        ))

    def test_preview_is_deterministic_and_scoped_to_ordinary_rewards(self):
        keys = ("starter", *GIFT_KEYS)
        options = SimpleNamespace(custom_shinies=True, shiny_chance_percent=0)
        self.assertEqual([encounter_shiny("seed", options, key) for key in keys], [False] * len(keys))
        options.shiny_chance_percent = 100
        self.assertEqual([encounter_shiny("seed", options, key) for key in keys], [True] * len(keys))
        self.assertIsNone(encounter_shiny("seed", options, "shadow-togepi"))
        options.shiny_chance_percent = 50
        roll = [encounter_shiny("shiny-test", options, key) for key in keys]
        self.assertEqual(roll, [False, True, True, False, True, True, False, False])
        options.custom_shinies = False
        self.assertIsNone(encounter_shiny("seed", options, "starter"))
