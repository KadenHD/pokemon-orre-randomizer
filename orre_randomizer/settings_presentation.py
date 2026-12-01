"""Search and effective configuration summaries without ROM reads or RNG."""
from dataclasses import fields, replace
from functools import lru_cache
import re
import unicodedata

from .detail_texts import detail_text
from .i18n import LANGUAGES, translate
from .locales.selection_names import SPECIES_NAMES
from .options import Options
from .workspace_copy import CATEGORY_ORDER

_FIELDS = {item.name: item for item in fields(Options)}
_SHINY_WORDS = ("chromatiques", "chromatique", "shinies", "shiny", "schillernde", "schillernd",
                "variocolor", "cromatici", "cromatico", "色違い", "いろちがい")
XD_TO_COMMON = {
    'randomize_starter': 'starter_umbreon', 'starter_species': 'starter_umbreon_species',
    'unique_shadow_families': 'unique_shadows', 'randomize_gifts': 'gift_plusle',
    'accessible_evolutions': 'evolve_trade', 'stone_shops': 'stones_phenac',
}


def presentation_fields(options_type):
    """Keep common controls in the same order without changing stored schemas."""
    common_order = {name: index for index, name in enumerate(_FIELDS)}
    items = tuple(item for item in fields(options_type) if not item.metadata.get('retired'))
    order = {item.name: index for index, item in enumerate(items)}
    return tuple(sorted(items, key=lambda item: (
        CATEGORY_ORDER.index(item.metadata['group']),
        common_order.get(XD_TO_COMMON.get(item.name, item.name), len(common_order) + order[item.name]))))


def search_text(value):
    value = ''.join(character for character in unicodedata.normalize('NFKD', str(value)).casefold()
                    if not unicodedata.combining(character))
    for alias in _SHINY_WORDS:
        value = value.replace(alias, 'shiny')
    return ' '.join(re.sub(r'[^\w]+', ' ', value.replace('_', ' '), flags=re.UNICODE).split())


@lru_cache(maxsize=12)
def _search_rows(language, options_type):
    rows = []
    for ordinal, item in enumerate(presentation_fields(options_type)):
        meta = item.metadata
        translated = {key: translate(meta[key], language) for key in ('label', 'group', 'description')}
        all_text = []
        for code in LANGUAGES:
            all_text.extend(translate(meta[key], code) for key in ('label', 'group', 'description'))
            all_text.extend(translate(label, code) for _, label in meta.get('choices', ()))
        rows.append(dict(name=item.name, ordinal=ordinal, **translated,
                         indexed=search_text(' '.join(all_text)), title=search_text(translated['label'])))
    return rows


def search_settings(query, language='fr', *, options_type=Options):
    tokens = search_text(query).split()
    if not tokens:
        return []
    matches = [row for row in _search_rows(language, options_type) if all(token in row['indexed'] for token in tokens)]
    matches.sort(key=lambda row: (not all(token in row['title'] for token in tokens), row['ordinal']))
    return [{key: row[key] for key in ('name', 'label', 'group', 'description')} for row in matches]


def effective_setting_names(options):
    """Select controls which the engine actually consults in this configuration."""
    actions = ('randomize_trainers','randomize_shadows','trainer_force_evolved',
        'starter_umbreon','starter_espeon','gift_plusle','gift_hooh','event_pikachu','event_celebi','diverse_story_families',
        'accessible_event_gifts','postgame_shadow_lugia','evolve_trade','evolve_trade_items','evolve_coquiperl',
        'evolve_day_night','evolve_beauty','stones_phenac','stones_pyrite','readable_stone_names',
        'randomize_trainer_moves','randomize_starter_moves','randomize_gift_moves','randomize_learnsets',
        'randomize_abilities','randomize_stats','enable_fairy_type','randomize_types','randomize_held_items',
        'randomize_tm_moves','randomize_field_items','randomize_shop_items','boss_stronger',
        'boss_team_variety','custom_shinies','keep_shadow_lugia_after_purification','guaranteed_capture')
    selected = {name for name in actions if getattr(options,name)}
    def add(names, condition=True):
        if condition:
            selected.update(names)
    add(('unique_shadows','randomize_legendary_shadows','boss_shadow_legendary_mode','boss_shadow_power_mode','boss_shadow_min_bst'), options.randomize_shadows)
    add(('postgame_randomize_team','postgame_randomize_lugia'), options.postgame_shadow_lugia)
    add(('trainer_theme_mode',), options.randomize_trainers)
    add(('trainer_evolution_level',), options.trainer_force_evolved)
    starters = options.starter_umbreon or options.starter_espeon
    add(('starter_balance_pair','starter_distinct_families','starter_complementary_types'), starters)
    random_starter = False
    for key in ('umbreon','espeon'):
        if getattr(options,'starter_'+key):
            add(('starter_'+key+'_species',))
            random_starter |= not getattr(options,'starter_'+key+'_species')
    add(('starter_stage','starter_three_stage_families'), random_starter)
    add(('event_pikachu_purifications','event_celebi_purifications','event_pikachu_level','event_celebi_level'), options.accessible_event_gifts)
    bonus_species_changes = options.postgame_shadow_lugia and (options.postgame_randomize_team or options.postgame_randomize_lugia)
    species_changes = bonus_species_changes or any(getattr(options,name) for name in ('randomize_trainers','randomize_shadows',
        'starter_umbreon','starter_espeon','gift_plusle','gift_hooh','event_pikachu','event_celebi','boss_team_variety','trainer_force_evolved'))
    add(('allow_gen1','allow_gen2','allow_gen3','allow_legendaries','excluded_species','excluded_types'), species_changes)
    add(('balance_species',), random_starter or any(getattr(options,name) for name in
        ('randomize_trainers','randomize_shadows','gift_plusle','gift_hooh','event_pikachu','event_celebi','boss_team_variety','trainer_force_evolved')))
    add(('ensure_damaging_move','ensure_stab_move','no_duplicate_moves','ban_self_destruct','ban_ohko','moves_mode'),
        any(getattr(options,name) for name in ('randomize_trainer_moves','randomize_starter_moves','randomize_gift_moves','randomize_learnsets')))
    add(('abilities_family_consistent',), options.randomize_abilities)
    add(('randomize_preserved_properties',), any(getattr(options, name) for name in (
        'randomize_abilities', 'randomize_types', 'randomize_stats', 'randomize_learnsets',
        'randomize_starter_moves', 'randomize_gift_moves', 'randomize_trainer_moves',
        'randomize_tm_moves', 'randomize_held_items')) or options.tm_compatibility_mode != 'original')
    add(('preserve_stat_totals',), options.randomize_stats)
    add(('types_family_consistent',), options.randomize_types)
    add(('useful_held_items_only',), options.randomize_held_items)
    add(('items_similar_value','keep_capture_items'), options.randomize_field_items or options.randomize_shop_items)
    add(('shop_keep_healing','shop_keep_capture_items'), options.randomize_shop_items)
    add(('tm_compatibility_mode',), options.randomize_tm_moves or options.tm_compatibility_mode!='original')
    add(('tm_ensure_offensive',), options.tm_compatibility_mode!='original')
    add(('shiny_chance_percent',), options.custom_shinies)
    add(('roll_starter_shiny_in_game',), options.custom_shinies and options.roll_starter_shiny_in_game)
    add(('progressive_levels','early_level_multiplier','mid_level_multiplier','late_level_multiplier'), options.progressive_levels)
    add(('trainer_level_multiplier',), not options.progressive_levels and options.trainer_level_multiplier!=1)
    for name, neutral in (('experience_multiplier',1),('purification_multiplier',1)):
        add((name,), getattr(options,name)!=neutral)
    if not options.guaranteed_capture:
        add(('capture_rate_multiplier',), options.capture_rate_multiplier != 1)
        add(('minimum_catch_rate',), options.minimum_catch_rate != 0)
    return [name for name in _FIELDS if name in selected]


def effective_xd_setting_names(options):
    """Use the shared dependency rules, mapping only XD's native controls."""
    mapping = {
        'unique_shadows': 'unique_shadow_families',
        'starter_umbreon': 'randomize_starter', 'starter_umbreon_species': 'starter_species',
        'gift_plusle': 'randomize_gifts',
        **dict.fromkeys(('evolve_trade', 'evolve_trade_items', 'evolve_coquiperl',
                         'evolve_day_night', 'evolve_beauty'), 'accessible_evolutions'),
        'stones_phenac': 'stone_shops',
    }
    xd_fields = {item.name for item in fields(options)}
    values = {name: getattr(options, name) for name in _FIELDS.keys() & xd_fields}
    values.update({name: getattr(options, target) for name, target in mapping.items()})
    selected = {mapping.get(name, name) for name in
                effective_setting_names(replace(Options.none(), **values))} & xd_fields
    for name in ('randomize_tutorial_shadow', 'randomize_hordel_gift', 'randomize_poke_spots'):
        if getattr(options, name):
            selected.add(name)
    if options.randomize_poke_spots:
        selected.add('poke_spots_full_pokedex')
    if options.custom_poke_spot_shinies:
        selected.update(('custom_poke_spot_shinies', 'poke_spot_shiny_chance_percent'))
    if options.custom_shinies:
        selected.add('custom_shadow_shinies')
    # XD's tutorial, Hordel and wild slots also consult the species filters.
    if options.randomize_tutorial_shadow or options.randomize_hordel_gift or options.randomize_poke_spots:
        selected.update(('allow_gen1', 'allow_gen2', 'allow_gen3', 'allow_legendaries',
                         'excluded_species', 'excluded_types'))
    if options.randomize_hordel_gift or options.randomize_poke_spots and options.poke_spots_full_pokedex:
        selected.add('balance_species')
    return [item.name for item in presentation_fields(type(options)) if item.name in selected]


def _value(name, options, language, metadata):
    value, meta = getattr(options,name), metadata
    if meta.get('selector')=='species':
        if value<0:
            return translate('Choisissez un Pokémon de la liste pour {label}.',language).format(label=translate(meta['label'],language))
        return SPECIES_NAMES[language].get(value, translate('Tirage avec la seed',language))
    if meta['kind']=='choice':
        return next((translate(label,language) for identifier,label in meta['choices'] if identifier==value),str(value))
    if type(value) is bool:
        preserved = {
            'randomize_legendary_shadows': 'Désactivé - espèces d’origine conservées',
            'postgame_randomize_team': 'Désactivé - équipe prévue pour la quête',
            'postgame_randomize_lugia': 'Désactivé - Lugia obscur conservé',
        }
        if not value and name in preserved:
            return translate(preserved[name], language)
        return detail_text('enabled' if value else 'disabled',language)
    if meta['kind']=='species_set':
        return translate('{count} espèces exclues',language).format(count=len(value))
    if meta['kind']=='type_set':
        return translate('{count} types d’origine exclus',language).format(count=len(value))
    return format(value,'g') if isinstance(value,(float,int)) else str(value)


def configuration_review(options, language="fr"):
    metadata = {item.name: item.metadata for item in fields(options)}
    names = (effective_setting_names(options) if isinstance(options, Options)
             else effective_xd_setting_names(options))
    if not names or isinstance(options, Options) and not options.has_changes:
        return translate("Copie à l’identique : aucune donnée du jeu ne sera modifiée.", language)
    groups = {}
    for name in names:
        meta = metadata[name]
        label = translate(meta["label"], language)
        value = _value(name, options, language, meta)
        if name in ("shiny_chance_percent", "poke_spot_shiny_chance_percent"):
            value += " %"
        elif name.endswith("_multiplier"):
            value = "×" + value
        groups.setdefault(meta["group"], []).append(f"• {label} : {value}")
    if not options.custom_shinies:
        groups.setdefault("Chromatiques", []).append(translate("Chromatiques : règles du jeu d’origine.", language))
    return "\n\n".join(translate(group, language) + "\n" + "\n".join(groups[group])
                       for group in CATEGORY_ORDER if group in groups)
