<p align="center">
  <img src="orre_randomizer/assets/app/logo.png" alt="Pokémon Orre Randomizer" width="360">
</p>

# Pokémon Orre Randomizer

A free, open-source randomizer for **Pokémon Colosseum** and **Pokémon XD: Gale of Darkness**,
with the Fairy type, Deoxys's Meteorite, and new Shadow forms. Pick a seed,
preview your team, and create a separate ISO, GCM, or RVZ.

**[Download for Windows](https://github.com/KadenHD/pokemon-orre-randomizer/releases/latest)** ·
[User guide](docs/USER_GUIDE.md) · [Supported ROMs](docs/COMPATIBILITY.md) · [Changelog](CHANGELOG.md)

![Game selection in Pokémon Orre Randomizer](docs/images/home.png)

## Shadow forms for Legendary and Mythical Pokémon

Both games give all 21 Legendary and Mythical Pokémon their own Shadow and
shiny Shadow appearances. The gallery includes all four Deoxys Formes.

[![All 24 Shadow forms, including Articuno and Moltres in game](docs/images/legendary-shadow-showcase.gif)](docs/images/legendary-shadow-roster.png)

Turn on **Keep legendary Shadow appearances** in **Advanced > Shinies** to keep
the models and portraits after purification.

Shadow Rayquaza is blue, and its shiny Shadow form is white. Both games use the
same HD textures for these two forms.

![Original and Shadow Rayquaza, including their shiny forms, in Colosseum and XD](docs/images/shadow-rayquaza-ingame.png)

[Mew in both games](docs/images/shadow-mew-ingame.png) ·
[Rayquaza and Mew portraits and DNA art](docs/images/shadow-rayquaza-mew-artwork.png) ·
[Articuno and Moltres after purification](docs/images/legendary-shadow-effects.png) ·
[Colosseum party portraits](docs/images/colosseum-legendary-shadow-party.png) ·
[XD party portraits](docs/images/xd-legendary-shadow-party.png) ·
[Shiny rates and purification](docs/SHINIES.md)

## Fairy type and TMs

Fairy brings its own type matchups to both games, including immunity to Dragon
moves. It updates 18 Pokémon and adds seven moves, including **Moonblast**,
**Play Rough**, and **Draining Kiss**. Learn them naturally or teach them with
**TM51-TM57**, available in shops and eligible randomized rewards.

[![Colosseum and XD show the same four Fairy moves on Gardevoir's in-game summary](docs/images/readme-fairy.png)](docs/images/readme-fairy.png)

Both randomized presets turn on Fairy. [Move list and learning rules](docs/FAIRY_TYPE.md)

## Deoxys forms

Use the reusable **Meteorite** from the Bag to switch Deoxys between Normal,
Attack, Defense, and Speed Forme in either game. It works on Shadow Deoxys and
preserves shiny status and purification progress. The seed sets the initial form,
and the chosen form stays with Deoxys in your save.

[![The Meteorite's menu offers the same four Deoxys Formes in Colosseum and XD](docs/images/readme-meteorite.png)](docs/images/readme-meteorite.png)

[Where to find the Meteorite and how to use it](docs/DEOXYS_FORMS.md)

## A new postgame battle in Colosseum

Snag and purify the original 48 Shadow Pokémon, then take a motorcycle trip
to receive Eagun's P★DA message. Head back to the Relic Stone for a new scene
and a battle against **Nascour and his level-70 Shadow Lugia**. You can challenge
Nascour again until you snag Lugia. Both randomized presets turn on the quest
with Nascour's fixed six-Pokémon team. Advanced settings let you randomize his team and
the final Shadow encounter separately.

| The Relic Stone | After the battle |
| --- | --- |
| ![Nascour and Shadow Lugia at the Relic Stone](docs/images/colosseum-shadow-lugia-event.gif) | ![Eagun after Shadow Lugia's capture](docs/images/colosseum-shadow-lugia-aftermath.png) |

[Quest and team settings](docs/USER_GUIDE.md#colosseums-optional-shadow-lugia-event)

## Build and preview a run

Preview starters, gifts, XD Poké Spots, and all 48 Colosseum or 83 XD Shadow
Pokémon. Kept Pokémon appear automatically. Click **Calculate preview** to
draw replacements, then click a row to see moves, abilities, and evolutions.

[![The Shadow Pokémon preview in Colosseum and XD](docs/images/readme-shadow-preview.png)](docs/images/readme-shadow-preview.png)

| Preset | What changes |
| --- | --- |
| **Pokémon only** | Species and abilities. Replacements use their own level-up moves at the encounter level. |
| **Pokémon + moves** | Species, abilities, moves, learnsets, TMs, and eligible items. |
| **Unchanged copy** | Keep original game data and choose an output format. |

Both presets keep original shop Poké Balls and Shadow legends. They make trade
evolutions possible in-game and add evolution stones to shops. In **Advanced**,
change trainer teams, moves, types, or progression, or allow Legendary and
Mythical Pokémon in random draws. [Preset and advanced settings](docs/USER_GUIDE.md)

| Colosseum | XD |
| --- | --- |
| ![Colosseum advanced settings](docs/images/colosseum-advanced.png) | ![XD advanced settings](docs/images/xd-advanced.png) |
| ![Colosseum Pokémon sheet with evolution requirements](docs/images/pokemon-sheet.png) | ![XD Pokémon sheet with evolution requirements](docs/images/xd-pokemon-sheet.png) |

### Shiny odds and story scenes

Both presets start at **5% shiny odds** for supported encounters. A Pokémon
keeps its shiny status after capture, evolution, and purification. Under
**Advanced > Shinies**, turn on **Roll starter shininess in-game** to roll
when you start a new game. You can still preview the starter's species,
types, and moves. XD Poké Spots roll on each encounter and show shiny colors
on the field before battle. [Shiny settings](docs/SHINIES.md)

![Duking gives a Poliwhirl in Colosseum and a shiny Marill appears at a Poké Spot in XD](docs/images/readme-story-scenes.png)

Supported scenes and dialogue follow your replacements, from the Plusle rescue
to Miror B.'s dancers. With event gifts turned on in Colosseum, Eagun offers
Pikachu after 10 purifications and Celebi after 25 by default. You can randomize
both gifts and change their thresholds. [Story scenes](docs/reverse-engineering/STORY_GIFT_SCENES.md) ·
[Purification rewards](docs/USER_GUIDE.md#colosseum-rewards)

| Colosseum | XD |
| --- | --- |
| ![Randomized Colosseum starting party](docs/images/colosseum-starters-ingame.png) | ![Randomized XD starter in the party summary](docs/images/xd-starter-ingame.png) |
| ![Miror B. dances with his randomized Pokémon](docs/images/colosseum-pyrite-dancers.gif) | ![Randomized Pokémon dance at Gateon Port's lighthouse](docs/images/xd-lighthouse-dancers.png) |

![Randomized starters arrive by motorcycle at Outskirt Stand](docs/images/colosseum-motorcycle-arrival.gif)

Castform changes its model and battle portrait with the weather. Its Sunny,
Rainy, and Snowy forms have shiny artwork too. [Castform in battle](docs/images/castform-live-portraits.png)

## Download and play

Install Dolphin separately. The randomizer converts between ISO, GCM, and RVZ
in either direction and writes a separate output file.

1. Get the setup EXE or portable ZIP from the [latest Windows release](https://github.com/KadenHD/pokemon-orre-randomizer/releases/latest).
   For the portable version, extract the whole ZIP and open `OrreRandomizer.exe`
   beside the `_internal` folder.
2. Choose your game, select your original ISO, GCM, or RVZ, and pick a preset.
3. Choose ISO, GCM, or RVZ and click **Create ROM**. Start a fresh save in Dolphin
   to play the run you previewed.

Version 2.1.10 updates Shadow Mew and Rayquaza and fixes the HD skin reference
for Spinda. [Release notes](CHANGELOG.md#2110---2026-11-30)

Home offers an update when a newer stable version is available. For an existing
game folder, use **Update a launcher...** to update its launcher and keep its
ROM and saves. [App updates](docs/USER_GUIDE.md#start-a-run) ·
[Launcher updates](docs/GAME_FOLDERS.md#update-an-existing-launcher)

The project provides no ROMs or ROM download links. Use game images you are
legally entitled to use. You are responsible for how you obtain, use, and share
them. [Rights and sources for game logos, artwork, and music](THIRD_PARTY_NOTICES.md#game-interface-pack)

## Launcher, saves, and HD packs

Turn on **Create a game folder with a launcher** to keep the ROM, saves, and
controls together. Open `Launcher.exe` to play in original 4:3 or corrected
16:9. Hold **Tab** to fast-forward, use **Ctrl + Tab** to toggle fast-forward,
or hold **Shift + Tab** to slow down. **Keep music at 100%** preserves gameplay
music speed on supported European discs. [Launcher setup](docs/GAME_FOLDERS.md)

| Colosseum launcher | XD launcher |
| --- | --- |
| ![Colosseum launcher with display, audio, and backup controls](docs/images/colosseum-launcher.png) | ![XD launcher with display, audio, and backup controls](docs/images/xd-launcher.png) |

Use **My games** to reopen a run or restore a memory-card backup. The launcher
can copy your cards before you play. To reproduce a run, keep its original disc,
seed, settings, and engine version. Share a challenge code or export a profile
to pass on the seed and settings. [Run library, backups, and sharing](docs/RUN_MANAGEMENT.md)

| My games | Save backups |
| --- | --- |
| ![Local run library](docs/images/run-library.png) | ![Memory-card backup history](docs/images/save-backups.png) |
| **Storage** | **Challenge code** |
| ![Storage and cleanup controls](docs/images/storage.png) | ![Challenge code and settings preview](docs/images/challenge-code.png) |

[Diagnostic export screenshot](docs/images/support-diagnostic.png)

Optional HD packs add menus, textures, and portraits. Each release pins the pack
versions, and runs share the installed files. XD uses both packs, including
Colosseum's portraits. The Colosseum pack credits Sephie and was published by
u/Bun-bun45. The XD/XG pack is by mikeyX. [HD coverage](docs/HD_COVERAGE.md) ·
[Pack credits and versions](docs/HD_SOURCES.md)

![HD pack manager](docs/images/hd-packs.png)

## Compatibility

Windows 10 and 11 (64-bit). Both games support unmodified revision 0 discs from
Europe, USA, and Japan. The interface supports English, French, German, Italian,
Spanish, and Japanese, with English as the fallback for other system languages.
The ROM determines the available in-game languages.
[Disc hashes and supported languages](docs/COMPATIBILITY.md)

## Run from source

Use Python 3.12 or later:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
python -m orre_randomizer
```

To add RVZ support and native LZSS in a source checkout, install Rust and the
Windows C/C++ toolchain, then run `python scripts/build_native.py`.

[Contributing](CONTRIBUTING.md) · [Windows build](docs/BUILD_WINDOWS.md) ·
[Release guide](docs/RELEASE.md) · [Validation reports](docs/VALIDATION.md) ·
[MIT license](LICENSE)
