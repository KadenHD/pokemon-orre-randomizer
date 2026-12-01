"""Small, versioned configuration files; never include ROMs or local paths."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field, fields
import hashlib
import json
from pathlib import Path
import re

from . import __version__
from . import xd
from .options import Options
from .service import ENGINE_VERSION, ISO_SHA256, UserError, validate_options
from .engine.regions import REGIONS, Region

PROFILE_FORMAT = "colosseum-randomizer-profile"
XD_PROFILE_FORMAT = "pokemon-xd-randomizer-profile"
LEGACY_XD_ENGINE = "xd-story-sha256-v3"
PREVIOUS_XD_ENGINE = "xd-story-sha256-v4"
PREVIOUS_XD_QOL_ENGINE = "xd-story-sha256-v5"
PREVIOUS_XD_SHUFFLE_ENGINE = "xd-story-sha256-v6"
PREVIOUS_XD_FULL_SPOT_ENGINE = "xd-story-sha256-v7"
PREVIOUS_XD_SHADOW_SHINY_ENGINE = "xd-story-sha256-v8"
PREVIOUS_XD_FIELD_ENGINE = "xd-story-sha256-v9"
PREVIOUS_XD_POKE_SPOT_SHINY_ENGINE = "xd-story-sha256-v10"
PREVIOUS_XD_IDENTITY_ENGINE = "xd-story-sha256-v11"
PREVIOUS_XD_LUGIA_ENGINE = "xd-story-sha256-v12"
PREVIOUS_LUGIA_ENGINE = "eagun-gift-and-mail-load-v23"
PREVIOUS_PROPERTIES_ENGINE = "shadow-lugia-appearance-v24"
PREVIOUS_XD_PROPERTIES_ENGINE = "xd-shadow-lugia-appearance-v13"
PREVIOUS_PRESERVED_ENGINE = "preserved-pokemon-properties-v25"
PREVIOUS_XD_PRESERVED_ENGINE = "xd-preserved-pokemon-properties-v14"
PREVIOUS_XD_WEATHER_ENGINE = "xd-castform-weather-portraits-v15"
PREVIOUS_MOVE_MODES_ENGINE = "castform-weather-portraits-v26"
PREVIOUS_XD_MOVE_MODES_ENGINE = "xd-fixed-rental-traits-v16"
PREVIOUS_NATURAL_MOVES_ENGINE = "natural-encounter-moves-v27"
PREVIOUS_XD_NATURAL_MOVES_ENGINE = "xd-natural-encounter-moves-v17"
PREVIOUS_XD_CAPTURE_ENGINE = "xd-native-capture-tutorial-v18"
PREVIOUS_DEOXYS_ENGINE = "saved-deoxys-forms-v29"
PREVIOUS_XD_DEOXYS_ENGINE = "xd-saved-deoxys-forms-v21"
PREVIOUS_XD_FAIRY_ENGINE = "xd-fairy-type-v22"
PREVIOUS_FAIRY_ENGINE = "fairy-type-v30"
PREVIOUS_XD_STARTER_SHINY_ENGINE = "xd-starter-shiny-roll-v23"
PREVIOUS_STARTER_SHINY_ENGINE = "starter-shiny-roll-v31"
LUGIA_APPEARANCE_APP_VERSION = "1.2.20"
# Both schemas were exported with the same engine version. Only the complete
# historical bundle may be absent; a partial bundle is a malformed profile.
SHADOW_POLICY_FIELDS = frozenset(("randomize_legendary_shadows", "postgame_randomize_team",
                                  "postgame_randomize_lugia"))
SHOP_POLICY_FIELDS = frozenset(("shop_keep_capture_items", "legacy_shop_scope"))
XD_POKE_SPOT_SHINY_FIELDS = frozenset(("custom_poke_spot_shinies", "poke_spot_shiny_chance_percent"))
XD_SPOT_MIGRATION = "Réglages XD chargés. Les Poké Places utilisent le nouveau tirage."
ENGINE_MIGRATION = ("Réglages chargés avec un moteur plus récent. Le tirage peut changer. "
                    "Pour retrouver la même partie, utilisez l’ancienne version du randomizer.")
SCHEMA_VERSION = 1
MAX_PROFILE_BYTES = 64 * 1024
MAX_REPORT_BYTES = 32 * 1024**2
# Legacy profiles predate the optional native stone-name correction. Import
# their exact signed payload first, then disable that new rule to preserve bytes.
LEGACY_APP_VERSIONS = frozenset(("0.5.0", "0.6.0", "0.6.1"))
LEGACY_ENGINE_VERSION = "starter-shadow-boss-rules-v7"
PREVIOUS_APP_VERSION = "0.7.0"
PREVIOUS_ENGINE_VERSION = "native-text-and-boss-rules-v8"
STAGE_APP_VERSION = "0.8.0"
STAGE_ENGINE_VERSION = "starter-evolution-stages-v9"
NEW_POLICY_FIELDS = frozenset(("trainer_theme_mode", "trainer_force_evolved", "trainer_evolution_level",
                               "excluded_species", "excluded_types"))
POLICY_APP_VERSION = "0.9.0"
POLICY_ENGINE_VERSION = "trainer-policies-and-exclusions-v10"
SHINY_FIELDS = frozenset(("custom_shinies", "shiny_chance_percent", "seeded_shinies"))
SHINY_APP_VERSION = "0.10.0"
NATIVE_SHINY_APP_VERSIONS = frozenset((SHINY_APP_VERSION, "0.10.1"))
NATIVE_SHINY_ENGINE_VERSION = "native-shiny-generation-v11"
SEEDED_SHINY_APP_VERSIONS = frozenset(("0.11.0", "0.12.0"))
SEEDED_SHINY_ENGINE_VERSION = "seeded-shiny-status-v12"
EVENT_GIFT_FIELDS = frozenset(("accessible_event_gifts", "event_pikachu_purifications",
                               "event_celebi_purifications", "event_pikachu_level", "event_celebi_level"))
PURIFICATION_APP_VERSION = "0.13.0"
PURIFICATION_ENGINE_VERSION = "purification-gifts-v13"
REGIONAL_APP_VERSION = "0.14.0"
REGIONAL_ENGINE_VERSION = "regional-purification-gifts-v14"
DETAILS_ENGINE_VERSION = "details-and-progression-v15"
DETAILS_APP_VERSIONS = frozenset(("0.15.0", "0.16.0", "0.16.1", "0.17.0", "0.17.1", "0.17.2", "0.17.3", "0.17.4"))
V15_FIELDS = frozenset(("starter_umbreon_species", "starter_espeon_species", "progressive_levels",
    "early_level_multiplier", "mid_level_multiplier", "late_level_multiplier", "experience_multiplier", "purification_multiplier"))
V16_ENGINE_VERSION = "story-family-diversity-v16"
V16_APP_VERSIONS = ("0.18.0", "0.18.1", "0.18.2", "0.18.3", "0.18.4", "0.19.0", "0.20.0",
    "0.21.0rc1", "0.21.0rc2", "1.0.0", "1.0.1", "1.1.0", "1.2.0", "1.2.1", "1.2.2", "1.2.3",
    "1.2.4", "1.2.5", "1.2.6", "1.2.7", "1.2.8")
V17_ENGINE_VERSION = "story-gift-scenes-v17"
V17_APP_VERSIONS = ("1.2.9", "1.2.10", "1.2.11", "1.2.12")
V18_APP_VERSION = "1.2.13"
V18_ENGINE_VERSION = "story-field-actors-v18"
V19_ENGINE_VERSION = "story-field-placement-v19"
V19_APP_VERSIONS = ("1.2.14", "1.2.15", "1.2.16", "1.2.17")
V20_ENGINE_VERSION = "story-field-placement-v20"
V20_APP_VERSIONS = ("1.2.18", "1.2.19")
CURRENT_APP_VERSIONS = (*V16_APP_VERSIONS, *V17_APP_VERSIONS, V18_APP_VERSION, *V19_APP_VERSIONS, *V20_APP_VERSIONS,
                        LUGIA_APPEARANCE_APP_VERSION, "1.2.21", "1.2.22", "1.2.23", "1.2.24", "1.2.25", "1.2.26",
                        "2.0.0", "2.0.1", "2.0.2", "2.0.3", "2.0.4", "2.0.5", "2.0.6", "2.1.0", "2.1.1", __version__)
COMPATIBLE_APP_VERSIONS = LEGACY_APP_VERSIONS | NATIVE_SHINY_APP_VERSIONS | SEEDED_SHINY_APP_VERSIONS | DETAILS_APP_VERSIONS | {PREVIOUS_APP_VERSION, STAGE_APP_VERSION, POLICY_APP_VERSION, PURIFICATION_APP_VERSION, REGIONAL_APP_VERSION, *CURRENT_APP_VERSIONS}
LEGACY_GAME = {"id": "GC6P01", "revision": 0, "iso_sha256": ISO_SHA256}
# Profiles describe portable settings. The creation report identifies the exact
# input region and ISO; reproducibility still requires that same source image.
GAME = {"id": "pokemon-colosseum", "roms": [region.profile_identity() for region in REGIONS]}


@dataclass(frozen=True)
class Profile:
    seed: str
    options: Options | xd.XDOptions
    xd_spot_migration: bool = False
    # Importing old settings is supported; it does not reproduce an old engine.
    # Metadata must not make otherwise identical portable settings unequal.
    source_engine_version: str | None = field(default=None, compare=False)

    @property
    def engine_migration(self) -> bool:
        current = xd.VERSION if isinstance(self.options, xd.XDOptions) else ENGINE_VERSION
        return self.source_engine_version is not None and self.source_engine_version != current


@dataclass(frozen=True)
class CreationReport:
    profile: Profile
    region: Region
    source_sha256: str


def validate_seed(seed: str) -> str:
    if not isinstance(seed, str):
        raise UserError("La seed du profil doit être du texte.")
    try:
        size = len(seed.encode("utf-8"))
    except UnicodeError as error:
        raise UserError("La seed du profil contient du texte UTF-8 invalide.") from error
    if not seed.strip() or not 1 <= size <= 256:
        raise UserError("La seed doit contenir de 1 à 256 octets UTF-8.")
    return seed


def _canonical(payload: dict) -> bytes:
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("utf-8")


def profile_data(seed: str, options: Options) -> dict:
    payload = {"format": PROFILE_FORMAT, "schema_version": SCHEMA_VERSION,
               "app_version": __version__, "engine_version": ENGINE_VERSION,
               "game": dict(GAME), "seed": validate_seed(seed),
               "options": asdict(validate_options(options))}
    payload["configuration_sha256"] = hashlib.sha256(_canonical(payload)).hexdigest()
    return payload


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Clé JSON répétée : {key}")
        result[key] = value
    return result


def _decode_json(data: bytes):
    return json.loads(data.decode("utf-8-sig"), object_pairs_hook=_unique_object,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))


def parse_profile(data: bytes) -> Profile:
    if len(data) > MAX_PROFILE_BYTES:
        raise UserError("Profil trop volumineux : la limite est de 64 Ko.")
    try:
        payload = _decode_json(data)
    except (ValueError, UnicodeError, RecursionError) as error:
        raise UserError("Profil JSON invalide. Sélectionnez un profil exporté par l’application.") from error
    required = {"format", "schema_version", "app_version", "engine_version", "game",
                "seed", "options", "configuration_sha256"}
    if type(payload) is not dict or set(payload) != required or payload["format"] != PROFILE_FORMAT:
        raise UserError("Ce fichier n’est pas un profil Colosseum Randomizer pris en charge.")
    if type(payload["schema_version"]) is not int or payload["schema_version"] != SCHEMA_VERSION:
        raise UserError("Format de profil incompatible. Utilisez la version de l’application ayant créé ce profil.")
    return _parse_configuration(payload)


def _parse_configuration(payload: dict, *, report_region: Region | None = None) -> Profile:
    legacy = (type(payload["app_version"]) is str and payload["app_version"] in LEGACY_APP_VERSIONS
              and payload["engine_version"] == LEGACY_ENGINE_VERSION)
    previous = (payload["app_version"] == PREVIOUS_APP_VERSION
                and payload["engine_version"] == PREVIOUS_ENGINE_VERSION)
    shiny_policy_engines = (ENGINE_VERSION, PREVIOUS_STARTER_SHINY_ENGINE)
    fairy_engines = (*shiny_policy_engines, PREVIOUS_FAIRY_ENGINE)
    current_engine = (payload["app_version"] in (LUGIA_APPEARANCE_APP_VERSION, "1.2.21", "1.2.22", "1.2.23",
                                               "1.2.24", "1.2.25", "1.2.26", "2.0.0", "2.0.1", "2.0.2", "2.0.3", "2.0.4", "2.0.5", "2.0.6",
                                               "2.1.0", "2.1.1", "2.1.2", "2.1.3", "2.1.4", "2.1.5", "2.1.6", "2.1.7", "2.1.8",
                                               "2.1.9", "2.1.10", __version__)
                      and payload["engine_version"] in (*fairy_engines, PREVIOUS_DEOXYS_ENGINE, PREVIOUS_NATURAL_MOVES_ENGINE, PREVIOUS_MOVE_MODES_ENGINE, PREVIOUS_PRESERVED_ENGINE,
                                                        PREVIOUS_PROPERTIES_ENGINE))
    previous_lugia = (payload["app_version"] in CURRENT_APP_VERSIONS
                      and payload["engine_version"] == PREVIOUS_LUGIA_ENGINE)
    postgame_fields = current_engine or previous_lugia
    current = (postgame_fields
               or (payload["app_version"] in V20_APP_VERSIONS and payload["engine_version"] == V20_ENGINE_VERSION)
               or (payload["app_version"] in V19_APP_VERSIONS and payload["engine_version"] == V19_ENGINE_VERSION)
               or (payload["app_version"] == V18_APP_VERSION and payload["engine_version"] == V18_ENGINE_VERSION)
               or (payload["app_version"] in V17_APP_VERSIONS and payload["engine_version"] == V17_ENGINE_VERSION)
               or (payload["app_version"] in V16_APP_VERSIONS and payload["engine_version"] == V16_ENGINE_VERSION))
    details = (type(payload["app_version"]) is str and payload["app_version"] in DETAILS_APP_VERSIONS
               and payload["engine_version"] == DETAILS_ENGINE_VERSION)
    current_fields = current or details
    purification = (payload["app_version"] == PURIFICATION_APP_VERSION
                    and payload["engine_version"] == PURIFICATION_ENGINE_VERSION)
    regional = payload["app_version"] == REGIONAL_APP_VERSION and payload["engine_version"] == REGIONAL_ENGINE_VERSION
    portable = current_fields or regional
    all_fields = current_fields or regional or purification
    seeded_shiny = (type(payload["app_version"]) is str and payload["app_version"] in SEEDED_SHINY_APP_VERSIONS
                    and payload["engine_version"] == SEEDED_SHINY_ENGINE_VERSION)
    native_shiny = (type(payload["app_version"]) is str and payload["app_version"] in NATIVE_SHINY_APP_VERSIONS
                    and payload["engine_version"] == NATIVE_SHINY_ENGINE_VERSION)
    stage = payload["app_version"] == STAGE_APP_VERSION and payload["engine_version"] == STAGE_ENGINE_VERSION
    policy = payload["app_version"] == POLICY_APP_VERSION and payload["engine_version"] == POLICY_ENGINE_VERSION
    if not (legacy or previous or stage or policy or native_shiny or seeded_shiny or purification or regional or details or current):
        if report_region is not None:
            raise UserError("Version du rapport incompatible. Utilisez la version du randomizer qui l’a créé.")
        raise UserError("Version du profil incompatible. Utilisez la même version du randomizer pour reproduire la partie.")
    expected_game = GAME if portable else LEGACY_GAME
    if report_region is not None:
        if not portable and report_region.game_id != LEGACY_GAME["id"]:
            raise UserError("La ROM indiquée dans le rapport ne correspond pas à une version prise en charge.")
    elif (type(payload["game"]) is not dict or payload["game"] != expected_game
          or not portable and type(payload["game"].get("revision")) is not int
          or portable and any(type(rom.get("revision")) is not int for rom in payload["game"]["roms"])):
        raise UserError("Ce profil ne correspond pas aux versions prises en charge de Colosseum.")
    values = payload["options"]
    expected_fields = {item.name for item in fields(Options)}
    if (payload["engine_version"] != ENGINE_VERSION
            and not (type(values) is dict and values.get("guaranteed_capture") is False)):
        expected_fields.remove("guaranteed_capture")
    current_shiny_policy = payload["engine_version"] in shiny_policy_engines
    legacy_properties = payload["engine_version"] not in (*fairy_engines, PREVIOUS_DEOXYS_ENGINE, PREVIOUS_NATURAL_MOVES_ENGINE, PREVIOUS_MOVE_MODES_ENGINE, PREVIOUS_PRESERVED_ENGINE)
    legacy_fairy = payload["engine_version"] not in fairy_engines
    if not current_shiny_policy and not (type(values) is dict and values.get("roll_starter_shiny_in_game") is False):
        expected_fields.remove("roll_starter_shiny_in_game")
    if legacy_fairy:
        if type(values) is dict and "enable_fairy_type" in values:
            if values["enable_fairy_type"] is not False:
                raise UserError("Paramètres du profil incomplets ou inconnus. Réexportez-le avec la même version.")
        else:
            expected_fields.remove("enable_fairy_type")
    if legacy_properties:
        expected_fields.remove("randomize_preserved_properties")
    # The shop-only safeguard was added without changing the engine version.
    # Accept the complete preceding schema, never a partially missing bundle.
    legacy_shop_policy = (not current_engine or type(values) is dict
                          and not SHOP_POLICY_FIELDS.intersection(values))
    if legacy_shop_policy:
        expected_fields.difference_update(SHOP_POLICY_FIELDS)
    legacy_shadow_policy = not current_engine
    if (current_engine and legacy_shop_policy and type(values) is dict
            and set(values) == expected_fields - SHADOW_POLICY_FIELDS):
        legacy_shadow_policy = True
    if legacy_shadow_policy:
        expected_fields.difference_update(SHADOW_POLICY_FIELDS)
    if not current_engine:
        expected_fields.remove("keep_shadow_lugia_after_purification")
    if not postgame_fields:
        expected_fields.remove("postgame_shadow_lugia")
    if not current:
        expected_fields.remove("diverse_story_families")
    if not current_fields:
        expected_fields.difference_update(V15_FIELDS)
    if not all_fields:
        expected_fields.difference_update(EVENT_GIFT_FIELDS)
    if legacy or previous or stage or policy:
        expected_fields.difference_update(SHINY_FIELDS)
    elif native_shiny:
        expected_fields.remove("seeded_shinies")
    if legacy or previous or stage:
        expected_fields.difference_update(NEW_POLICY_FIELDS)
    if legacy or previous:
        expected_fields.difference_update(("starter_stage", "starter_three_stage_families"))
        expected_fields.add("starter_base_forms")
    if legacy:
        expected_fields.remove("readable_stone_names")
    if type(values) is not dict or set(values) != expected_fields:
        if report_region is not None:
            raise UserError("Réglages du rapport incomplets ou inconnus. Sélectionnez le rapport d’origine.")
        raise UserError("Paramètres du profil incomplets ou inconnus. Réexportez-le avec la même version.")
    seed = validate_seed(payload["seed"])
    if report_region is None:
        digest = payload["configuration_sha256"]
        canonical = {key: value for key, value in payload.items() if key != "configuration_sha256"}
        try:
            expected = hashlib.sha256(_canonical(canonical)).hexdigest()
        except (ValueError, UnicodeError) as error:
            raise UserError("Profil JSON invalide. Sélectionnez un profil exporté par l’application.") from error
        if type(digest) is not str or digest != expected:
            raise UserError("L’empreinte du profil ne correspond pas à son contenu. Réexportez le profil d’origine.")
    values = dict(values)
    if not current_shiny_policy:
        values["roll_starter_shiny_in_game"] = False
    if legacy_fairy:
        values["enable_fairy_type"] = False
    if legacy_properties:
        values["randomize_preserved_properties"] = True
    if legacy_shop_policy:
        values["shop_keep_capture_items"] = False
        values["legacy_shop_scope"] = True
    if legacy_shadow_policy:
        values.update(randomize_legendary_shadows=True,
                      postgame_randomize_team=values["randomize_trainers"],
                      postgame_randomize_lugia=False)
    if not current_engine:
        values["keep_shadow_lugia_after_purification"] = False
    if not postgame_fields:
        values["postgame_shadow_lugia"] = False
    if not current_fields:
        defaults = Options()
        values.update({name: getattr(defaults, name) for name in V15_FIELDS})
    if legacy or previous or stage or policy:
        values.update(custom_shinies=False, shiny_chance_percent=Options().shiny_chance_percent)
    if not (all_fields or seeded_shiny):
        values["seeded_shinies"] = False
    if not all_fields:
        defaults = Options()
        values.update({name: getattr(defaults, name) for name in EVENT_GIFT_FIELDS})
        values["accessible_event_gifts"] = False
    if legacy or previous or stage:
        defaults = Options()
        values.update({name: getattr(defaults, name) for name in NEW_POLICY_FIELDS})
    if legacy or previous:
        base = values.pop("starter_base_forms")
        if type(base) is not bool:
            raise UserError("Paramètres du profil incomplets ou inconnus. Réexportez-le avec la même version.")
        values.update(starter_stage="base" if base else "any", starter_three_stage_families=False)
    if legacy:
        values["readable_stone_names"] = False
    options = validate_options(Options(**values))
    return Profile(seed, options, source_engine_version=payload["engine_version"])


def load_profile(path: Path, *, is_xd=False) -> Profile:
    with Path(path).open("rb") as stream:
        data = stream.read(MAX_PROFILE_BYTES + 1)
    return parse_xd_profile(data) if is_xd else parse_profile(data)


def parse_xd_profile(data: bytes, *, report=False) -> Profile:
    if len(data) > (MAX_REPORT_BYTES if report else MAX_PROFILE_BYTES):
        raise UserError("Profil trop volumineux : la limite est de 64 Ko." if not report
                        else "Rapport trop volumineux : la limite est de 32 Mio.")
    invalid = "Ce fichier ne contient pas de réglages Pokémon XD compatibles."
    shiny_policy_engines = (xd.VERSION, PREVIOUS_XD_STARTER_SHINY_ENGINE)
    fairy_engines = (*shiny_policy_engines, PREVIOUS_XD_FAIRY_ENGINE)
    property_engines = (*fairy_engines, PREVIOUS_XD_DEOXYS_ENGINE, PREVIOUS_XD_CAPTURE_ENGINE, PREVIOUS_XD_NATURAL_MOVES_ENGINE,
                        PREVIOUS_XD_MOVE_MODES_ENGINE, PREVIOUS_XD_WEATHER_ENGINE, PREVIOUS_XD_PRESERVED_ENGINE)
    recent_engines = (*property_engines, PREVIOUS_XD_PROPERTIES_ENGINE)
    try:
        payload = _decode_json(data)
        if type(payload) is not dict or payload.get("engine_version") not in (
            *recent_engines, PREVIOUS_XD_LUGIA_ENGINE, PREVIOUS_XD_IDENTITY_ENGINE, PREVIOUS_XD_POKE_SPOT_SHINY_ENGINE, PREVIOUS_XD_FIELD_ENGINE, PREVIOUS_XD_SHADOW_SHINY_ENGINE,
            PREVIOUS_XD_FULL_SPOT_ENGINE, PREVIOUS_XD_SHUFFLE_ENGINE,
            PREVIOUS_XD_QOL_ENGINE, PREVIOUS_XD_ENGINE, LEGACY_XD_ENGINE,
        ):
            raise ValueError
        legacy = payload["engine_version"] == LEGACY_XD_ENGINE
        if report:
            region = xd.REGIONS.get(payload["game_id"])
            if (region is None or payload["source_iso_sha256"] != region.iso_sha256
                    or type(payload["revision"]) is not int or payload["revision"] != region.revision):
                raise ValueError
        else:
            if (payload.get("format") != XD_PROFILE_FORMAT
                    or type(payload.get("schema_version")) is not int or payload["schema_version"] != SCHEMA_VERSION):
                raise ValueError
            digest = payload.pop("configuration_sha256")
            if digest != hashlib.sha256(_canonical(payload)).hexdigest():
                raise ValueError
        options = payload["options"]
        seed = payload["seed"]
        expected = {item.name for item in fields(xd.XDOptions)}
        if (payload["engine_version"] != xd.VERSION
                and not (type(options) is dict and options.get("guaranteed_capture") is False)):
            expected.remove("guaranteed_capture")
        current_shiny_policy = payload["engine_version"] in shiny_policy_engines
        if not current_shiny_policy and not (type(options) is dict and options.get("roll_starter_shiny_in_game") is False):
            expected.remove("roll_starter_shiny_in_game")
        legacy_fairy = payload["engine_version"] not in fairy_engines
        if legacy_fairy:
            if type(options) is dict and "enable_fairy_type" in options:
                if options["enable_fairy_type"] is not False:
                    raise ValueError
            else:
                expected.remove("enable_fairy_type")
        legacy_properties = payload["engine_version"] not in property_engines
        recent_engine = payload["engine_version"] in recent_engines
        if legacy_properties:
            expected.remove("randomize_preserved_properties")
        legacy_shop_policy = (not recent_engine or type(options) is dict
                              and "shop_keep_capture_items" not in options)
        if legacy_shop_policy:
            expected.remove("shop_keep_capture_items")
        legacy_shadow_policy = not recent_engine
        if (recent_engine and legacy_shop_policy and type(options) is dict
                and set(options) == expected - {"randomize_legendary_shadows"}):
            legacy_shadow_policy = True
        if legacy_shadow_policy:
            expected.remove("randomize_legendary_shadows")
        if not recent_engine:
            expected.remove("keep_shadow_lugia_after_purification")
        if payload["engine_version"] not in (*recent_engines, PREVIOUS_XD_LUGIA_ENGINE, PREVIOUS_XD_IDENTITY_ENGINE, PREVIOUS_XD_POKE_SPOT_SHINY_ENGINE):
            expected -= XD_POKE_SPOT_SHINY_FIELDS
        if payload["engine_version"] not in (*recent_engines, PREVIOUS_XD_LUGIA_ENGINE, PREVIOUS_XD_IDENTITY_ENGINE, PREVIOUS_XD_POKE_SPOT_SHINY_ENGINE,
                                             PREVIOUS_XD_FIELD_ENGINE, PREVIOUS_XD_SHADOW_SHINY_ENGINE):
            expected.remove("custom_shadow_shinies")
        if payload["engine_version"] not in (*recent_engines, PREVIOUS_XD_LUGIA_ENGINE, PREVIOUS_XD_IDENTITY_ENGINE, PREVIOUS_XD_POKE_SPOT_SHINY_ENGINE, PREVIOUS_XD_FIELD_ENGINE,
                                             PREVIOUS_XD_SHADOW_SHINY_ENGINE, PREVIOUS_XD_FULL_SPOT_ENGINE):
            expected.remove("poke_spots_full_pokedex")
        if payload["engine_version"] in (PREVIOUS_XD_ENGINE, LEGACY_XD_ENGINE):
            expected.remove("randomize_hordel_gift")
        if legacy:
            expected.remove("randomize_tutorial_shadow")
        if type(options) is not dict or set(options) != expected:
            raise ValueError
        options = dict(options)
        if not current_shiny_policy:
            options["roll_starter_shiny_in_game"] = False
        if legacy_fairy:
            options["enable_fairy_type"] = False
        if legacy_properties:
            options["randomize_preserved_properties"] = True
        if legacy_shop_policy:
            options["shop_keep_capture_items"] = False
        if legacy_shadow_policy:
            options["randomize_legendary_shadows"] = True
    except (ValueError, TypeError, KeyError, UnicodeError, RecursionError) as error:
        raise UserError(invalid) from error
    return Profile(validate_seed(seed), xd.validate_options(xd.XDOptions(**options)),
                   xd_spot_migration=legacy and options["randomize_poke_spots"] is True,
                   source_engine_version=payload["engine_version"])


def load_xd_creation_report(path: Path) -> Profile:
    with Path(path).open("rb") as stream:
        return parse_xd_profile(stream.read(MAX_REPORT_BYTES + 1), report=True)


def parse_creation_report(data: bytes, *, is_xd=False) -> CreationReport:
    if len(data) > MAX_REPORT_BYTES:
        raise UserError("Rapport trop volumineux : la limite est de 32 Mio.")
    invalid = "Rapport JSON invalide. Sélectionnez le fichier .iso.json, .gcm.json ou .rvz.json créé avec la ROM."
    try:
        payload = _decode_json(data)
    except (ValueError, UnicodeError, RecursionError) as error:
        raise UserError(invalid) from error
    required = {"application_version", "engine_version", "game_id", "revision",
                "source_sha256", "source_iso_sha256", "seed", "options"}
    if type(payload) is not dict or not required <= payload.keys():
        raise UserError(invalid)
    regions = xd.REGIONS.values() if is_xd else REGIONS
    region = next((item for item in regions if item.game_id == payload["game_id"]), None)
    digest = payload["source_sha256"]
    if (region is None or type(payload["revision"]) is not int or payload["revision"] != region.revision
            or payload["source_iso_sha256"] != region.iso_sha256
            or not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)):
        raise UserError("La ROM indiquée dans le rapport ne correspond pas à une version prise en charge.")
    profile = parse_xd_profile(data, report=True) if is_xd else _parse_configuration(dict(app_version=payload["application_version"],
                                        engine_version=payload["engine_version"],
                                        seed=payload["seed"], options=payload["options"]), report_region=region)
    return CreationReport(profile, region, digest)


def load_creation_report(path: Path, *, is_xd=False) -> CreationReport:
    with Path(path).open("rb") as stream:
        return parse_creation_report(stream.read(MAX_REPORT_BYTES + 1), is_xd=is_xd)


def configuration_data(seed: str, options: Options | xd.XDOptions) -> dict:
    if isinstance(options, xd.XDOptions):
        payload = {"format": XD_PROFILE_FORMAT, "schema_version": SCHEMA_VERSION, "engine_version": xd.VERSION,
                   "seed": validate_seed(seed), "options": asdict(xd.validate_options(options))}
        payload["configuration_sha256"] = hashlib.sha256(_canonical(payload)).hexdigest()
    else:
        payload = profile_data(seed, options)
    return payload


def save_profile(path: Path, seed: str, options: Options | xd.XDOptions) -> dict:
    path = Path(path)
    if path.suffix.lower() != ".json":
        raise UserError("Enregistrez le profil dans un fichier .json.")
    payload = configuration_data(seed, options)
    content = (json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")
    try:
        with path.open("xb") as stream:
            stream.write(content)
    except FileExistsError as error:
        raise UserError("Ce fichier existe déjà. Choisissez un nouveau nom de profil.") from error
    return payload
