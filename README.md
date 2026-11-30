<p align="center">
  <img src="orre_randomizer/assets/app/logo.png" alt="Pokémon Orre Randomizer" width="360">
</p>

# Pokémon Orre Randomizer

A free, open-source randomizer for **Pokémon Colosseum** and **Pokémon XD: Gale of Darkness**,
with the [Fairy type](#fairy-type-and-tms) and [Deoxys's Meteorite](#deoxys-forms).

**[Download for Windows](https://github.com/KadenHD/pokemon-orre-randomizer/releases/latest)** ·
[User guide](docs/USER_GUIDE.md) · [Supported ROMs](docs/COMPATIBILITY.md) · [Changelog](CHANGELOG.md)

## Shadow forms for Legendary and Mythical Pokémon

Both games give all 21 Legendary and Mythical Pokémon their own Shadow and
shiny Shadow appearances. The gallery includes all four Deoxys Formes.

[![Animated gallery of all 24 Shadow forms, with an in-game look at Articuno and Moltres](docs/images/legendary-shadow-showcase.gif)](docs/images/legendary-shadow-roster.png)

Turn on **Keep legendary Shadow appearances** in **Advanced > Shinies** to keep
the models and portraits after purification.

[Full roster as a still image](docs/images/legendary-shadow-roster.png) ·
[Articuno and Moltres after purification](docs/images/legendary-shadow-effects.png) ·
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
preserves shiny status and purification progress.

[![The Meteorite's menu offers the same four Deoxys Formes in Colosseum and XD](docs/images/readme-meteorite.png)](docs/images/readme-meteorite.png)

[Where to find the Meteorite and how to use it](docs/DEOXYS_FORMS.md)

## A new postgame battle in Colosseum

Snag and purify the original 48 Shadow Pokémon, then take a motorcycle trip
to receive Eagun's P★DA message. Head back to the Relic Stone for a new scene
and a battle against **Nascour and his level-70 Shadow Lugia**. You can challenge
Nascour again until you snag Lugia.

[![Nascour and Shadow Lugia at the Relic Stone, followed by Eagun after the battle](docs/images/readme-lugia-quest.png)](docs/images/colosseum-shadow-lugia-event.gif)

[Watch the scene](docs/images/colosseum-shadow-lugia-event.gif) · [Quest and team settings](docs/USER_GUIDE.md#colosseums-optional-shadow-lugia-event)

## Build and preview a run

Preview starters, Shadow Pokémon, gifts, and XD Poké Spots before creating the
ROM. Open a Pokémon sheet to see its moves, abilities, and evolution requirements.

[![The Shadow Pokémon preview in Colosseum and XD](docs/images/readme-shadow-preview.png)](docs/images/readme-shadow-preview.png)

| Preset | What changes |
| --- | --- |
| **Pokémon only** | Species and abilities. Replacements use their own level-up moves. |
| **Pokémon + moves** | Species, abilities, moves, learnsets, TMs, and eligible items. |
| **Unchanged copy** | Keep original game data and choose an output format. |

Both randomized presets start at **5% shiny odds** for supported encounters,
make trade evolutions possible in-game, and keep original shop Poké Balls.
Allow Legendary and Mythical Pokémon in the draw under **Advanced**.
[Preset and advanced settings](docs/USER_GUIDE.md)

The seed determines starter shininess by default. Select **Roll starter
shininess in-game** to roll when you start a new game while still previewing
the starter's species, types, and moves. XD Poké Spots roll on each encounter
and show shiny colors on the field before battle. [Shiny settings](docs/SHINIES.md)

![Duking gives a Poliwhirl in Colosseum and a shiny Marill appears at a Poké Spot in XD](docs/images/readme-story-scenes.png)

Supported scenes use your replacements, from the Plusle rescue to Miror B.'s
dancers. Eagun's purification gifts and evolution stones give you more ways to
complete your team. [Story scenes](docs/reverse-engineering/STORY_GIFT_SCENES.md) ·
[Purification rewards](docs/USER_GUIDE.md#colosseum-rewards)

Castform changes its model and battle portrait with the weather. Its Sunny,
Rainy, and Snowy forms have shiny artwork too. [Castform in battle](docs/images/castform-live-portraits.png)

## Download and play

Install Dolphin separately. The randomizer includes RVZ conversion.

1. Get the setup EXE or portable ZIP from the [latest Windows release](https://github.com/KadenHD/pokemon-orre-randomizer/releases/latest).
   For the portable version, extract the whole ZIP and open `OrreRandomizer.exe`
   beside the `_internal` folder.
2. Choose your game, select your original ISO, GCM, or RVZ, and pick a preset.
3. Choose ISO, GCM, or RVZ and click **Create ROM**. Start a fresh save in Dolphin
   to play the run you previewed.

Use **Create a game folder with a launcher** to keep the ROM, saves, and
controls in one folder. Run `Launcher.exe` to reopen it with your chosen
display mode and fast-forward settings. [Launcher setup](docs/GAME_FOLDERS.md)

Optional packs add HD menus, textures, and portraits using artwork from
Bun-bun45's Colosseum pack and mikeyX's XD/XG pack. [HD coverage](docs/HD_COVERAGE.md) · [Pack credits](docs/HD_SOURCES.md)

The project provides no ROMs or ROM download links. Use game images you are
legally entitled to use. You are responsible for how you obtain, use, and share
them. [Rights and sources for game logos, artwork, and music](THIRD_PARTY_NOTICES.md#game-interface-pack)

## Compatibility

Windows 10 and 11 (64-bit). Both games support unmodified revision 0 discs from
Europe, USA, and Japan. The interface supports English, French, German, Italian,
Spanish, and Japanese. [Disc hashes and supported languages](docs/COMPATIBILITY.md)

Share a challenge code or export a profile to reproduce a run with the same
original disc and engine version. [Profiles and run management](docs/RUN_MANAGEMENT.md)

## Run from source

Use Python 3.12 or later:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
python -m orre_randomizer
```

[Contributing](CONTRIBUTING.md) · [Windows build](docs/BUILD_WINDOWS.md) ·
[Validation reports](docs/VALIDATION.md) · [MIT license](LICENSE)
