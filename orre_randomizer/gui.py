"""Native desktop wizard for Pokémon Orre Randomizer.

THESIS: Three steps make a verified ROM without exposing every switch first.
OWN-WORLD: Colosseum's forest panels, clipped silver frames, cyan selection;
bundled title texture and 42px portraits, readable system text and Qt controls.
STORY: Choose the original ROM, select rules and seed, create a separate file.
FIRST VIEWPORT: Compact title and language above three stages; one central
framed task panel; back and continue anchored below, including at 680x540.
FORM: User-selected C, assistant compact; the approved image is
.impeccable/mocks/c-assistant-compact.png. Approved refinement: configuration
and preview share the seed; one content scroll, compact category selector.
"""
from __future__ import annotations

from pathlib import Path
from dataclasses import asdict, fields, replace
import sys
import subprocess
import threading
import traceback

from PySide6.QtCore import QLibraryInfo, QLocale, QObject, QPoint, QSettings, QSignalBlocker, QSize, QThread, QTimer, QTranslator, QUrl, Signal, Slot, Qt
from PySide6.QtGui import QDesktopServices, QFont, QIcon, QKeySequence, QPainter, QPalette, QPixmap, QShortcut
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFileDialog,
                               QDoubleSpinBox, QFormLayout, QFrame, QHBoxLayout, QLabel, QLineEdit,
                               QMainWindow, QMenu, QProgressBar, QPushButton,
                               QScrollArea, QSpinBox, QStackedWidget, QTabBar, QToolButton, QTreeWidgetItem, QVBoxLayout, QWidget)

from . import APP_NAME, __version__
from .engine.analyze_game import FormatError
from .disc_images import FORMATS, SUFFIXES, RAW_SUFFIXES
from .service import Cancelled, Options, UserError, randomize, validate_options, validate_paths, check_header
from .profiles import ENGINE_MIGRATION, load_creation_report, load_profile, save_profile, validate_seed
from .preferences import application_preferences
from .presets import recommended_preset, species_preset
from .preview import baseline_rows, preview_starters, report_rom_matches, ROULETTE_SPECIES
from .preview_cache import PreviewCache
from .ui_species import SpeciesChoice
from .locales.selection_names import SPECIES_NAMES
from .pokemon_details import display_species_name
from .ui_theme import GameSurface, MenuPanel, MenuCheckBox, STYLE, XD_STYLE, HOME_STYLE, JAPANESE_FONT_STYLE, theme_palette
from .xd_ui import XDWorkspace
from .ui_audio import MenuAudio
from .ui_music import MenuMusic
from .ui_exclusions import ExcludedSelection, search_key
from .ui_pokemon_details import PokemonSheet
from .ui_bonus_event import BonusEventPreview
from .ui_known_preview import KnownPreview
from .ui_home import GameSelection
from .ui_updates import UpdateChecker
from .gift_presentation import order_purification_gifts
from .ui_pokemon_names import RICH_NAME_ROLE, shiny_name_html
from .ui_workspace import (CreationLog, DeliberateWheel, EncounterTable, RuleNavigation, configuration_workspace, file_field,
                           preset_buttons, preview_toolbar, scroll_area, search_field, settings_workspace,
                           starter_slot, wizard_frame, wizard_page)
from .settings_presentation import configuration_review, search_settings
from .resources import MUSIC_FILES, application_icon, application_logo, interface_assets, music_track, menu_icon, xd_logo
from .i18n import LANGUAGES, Message, is_translatable, language_preference, resolve_language, translate
from .workspace_copy import (CATEGORY_HELP, COLOSSEUM_PRESET_NATIVE, CUSTOM_PRESET, PRESET_DESCRIPTIONS,
                             PRESET_EVOLUTIONS, PRESET_LEGENDARIES, PRESET_SHINIES, ROM_DESCRIPTION, ROM_USE_NOTICE, STEP_HELP)
from .encounter_presentation import colosseum_gift_condition, colosseum_shadow_number
from .ui_portraits import circular_portrait, unknown_portrait
from .ui_game_folder import PlayFolderFields, show_packs
from .play_folders import create_game_folder
from .support_report import operation_snapshot, remember_failure, remember_verified_disc, request_key


class Worker(QObject):
    progress = Signal(int, object)
    succeeded = Signal(dict)
    failed = Signal(object, bool)
    finished = Signal()

    def __init__(self, arguments: dict, task=None, failure_message=None):
        super().__init__()
        self.arguments = arguments
        self.task = task or randomize
        self.failure_message = failure_message or "La création a échoué. Relancez l’application, puis réessayez."

    @Slot()
    def run(self):
        try:
            self.succeeded.emit(self.task(**self.arguments, progress=self.progress.emit))
        except Cancelled as error:
            self.failed.emit(error, True)
        except (UserError, FormatError, OSError) as error:
            self.failed.emit(error, False)
        except Exception:
            if sys.stderr:
                traceback.print_exc()
            self.failed.emit(self.failure_message, False)
        finally:
            self.finished.emit()


class PreviewWorker(QObject):
    succeeded = Signal(dict, object)
    progress = Signal(int, object)
    roulette = Signal(object)
    failed = Signal(object, bool)
    finished = Signal()

    def __init__(self, arguments, task=None):
        super().__init__()
        self.arguments = arguments
        self.task = task or preview_starters

    @Slot()
    def run(self):
        prepared = None

        def keep_plan(plan):
            nonlocal prepared
            prepared = plan

        try:
            result = self.task(**self.arguments, progress=self.progress.emit,
                               roulette=self.roulette.emit, on_prepared=keep_plan)
            self.succeeded.emit(result, prepared)
        except Cancelled as error:
            self.failed.emit(error, True)
        except (UserError, FormatError, OSError) as error:
            self.failed.emit(error, False)
        except Exception:
            if sys.stderr:
                traceback.print_exc()
            self.failed.emit("Impossible de calculer l’aperçu. Vérifiez la ROM et les réglages, puis réessayez.", False)
        finally:
            self.finished.emit()


class ReportRomCheck(QThread):
    def __init__(self, parent, report, source, tool, cache):
        super().__init__(parent)
        self.report, self.source, self.tool, self.cache = report, source, tool, cache
        self.cancel = threading.Event()
        self.message = ""

    def run(self):
        try:
            matches = report_rom_matches(self.report, self.source, self.tool, self.cache, self.cancel)
        except Cancelled:
            return
        except UserError as error:
            self.message = error.args[0]
        except (OSError, FormatError, ValueError):
            self.message = "Comparaison impossible. Vérifiez le fichier ROM et réessayez."
        else:
            region = {"Japan": "Japon"}.get(self.report.region.name, self.report.region.name)
            self.message = Message("La ROM sélectionnée correspond au rapport ({region})." if matches else
                                   "La ROM sélectionnée diffère. Choisissez la ROM du rapport ({region}) pour reproduire la partie.",
                                   region=Message(region))


class MainWindow(QMainWindow):
    def __init__(self, *, settings: QSettings | None = None, system_languages=None, start_on_home=False,
                 allow_update_checks=True):
        super().__init__()
        self.wheel_guard = DeliberateWheel(self)
        self.rule_visibility_timer = QTimer(self)
        self.rule_visibility_timer.setSingleShot(True)
        self.rule_visibility_timer.timeout.connect(self.keep_rule_visible)
        self.preferences = settings if settings is not None else application_preferences()
        self.preferences.setFallbacksEnabled(False)
        self.system_languages = tuple(QLocale.system().uiLanguages() if system_languages is None else system_languages)
        self.language_preference = language_preference(self.preferences.value("interface/language", "system"))
        self.language = resolve_language(self.language_preference, self.system_languages)
        self._text_bindings = []
        self._status_message = "Choisissez la ROM d’origine."
        self._qt_translator = None
        self.setWindowTitle(f"{APP_NAME} · {__version__}")
        app_icon = application_icon()
        if app_icon:
            self.setWindowIcon(QIcon(str(app_icon)))
        screen = QApplication.primaryScreen()
        available = screen.availableGeometry() if screen else None
        self.resize(min(1040, available.width()-40) if available else 1040,
                    min(800, available.height()-70) if available else 800)
        self.setMinimumSize(680, 540)
        self.setAcceptDrops(True)
        self.thread = self.worker = None
        self.preview_thread = self.preview_worker = None
        self.preview_cancel_event = threading.Event()
        self.preview_key = self.preview_running_key = self.preview_result = self.preview_plan = None
        self.preview_cache = PreviewCache()
        self.creation_report = self.report_check = None
        self.report_rom_message = ""
        self.report_rom_timer = QTimer(self)
        self.report_rom_timer.setSingleShot(True)
        self.report_rom_timer.timeout.connect(self.check_report_rom)
        self._cache_source_key = None
        self.detail_window = None
        self._preview_action = "Calculer l’aperçu"
        self._preview_message = "Calculez l’aperçu pour afficher le tirage de cette seed."
        self.busy = self.close_after_cancel = False
        self.cancel_event = threading.Event()
        self.result = None
        self.step = 0
        icon = menu_icon()
        self.cursor_icon = QIcon()
        if icon:
            face = QPixmap(str(icon))
            if not face.isNull():
                # Qt centers the icon canvas. Extra space above the sprite
                # brings its visible center down to the label's glyphs.
                # Space on the right separates the sprite from the label.
                canvas = QPixmap(face.width() + 4, face.height() + 4)
                canvas.fill(Qt.GlobalColor.transparent)
                painter = QPainter(canvas)
                painter.drawPixmap(0, 4, face)
                painter.end()
                self.cursor_icon = QIcon(canvas)
        self.artwork = {}
        xd_logo_path = xd_logo()
        self.xd_logo = QPixmap(str(xd_logo_path)) if xd_logo_path else QPixmap()
        self.roulette_faces = {}
        self.roulette_index = 0
        self.roulette_timer = QTimer(self)
        self.roulette_timer.setInterval(115)
        self.roulette_timer.timeout.connect(self.advance_roulette)
        sound_preference = self.preferences.value("interface/sounds", True)
        self.audio = MenuAudio(self, enabled=sound_preference not in (False, "false", "0", 0))
        self.surface = GameSurface()
        self.setCentralWidget(self.surface)
        outer = QVBoxLayout(self.surface)
        outer.setContentsMargins(24, 18, 24, 18)
        outer.setSpacing(12)
        header = QHBoxLayout()
        header.setSpacing(6)
        brand_path = application_logo()
        self.brand_pixmap = QPixmap(str(brand_path)) if brand_path else QPixmap()
        self.brand_logo = QLabel()
        self.brand_logo.setAccessibleName(APP_NAME)
        self.brand_logo.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.brand_logo.hide()
        header.addWidget(self.brand_logo, 1)
        self.refresh_brand_logo()
        self.logo = QLabel()
        self.logo.hide()
        header.addWidget(self.logo)
        self.title = QLabel("RANDOMIZER")
        self.title.setObjectName("title")
        header.addWidget(self.title, 1)
        self.language_combo = QComboBox()
        self.language_combo.setObjectName("languageSelector")
        self.language_combo.addItem("", "system")
        for code, name in LANGUAGES.items():
            self.language_combo.addItem(name, code)
        self.language_combo.setCurrentIndex(self.language_combo.findData(self.language_preference))
        self.language_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.bind(self.language_combo.setAccessibleName, "Langue")
        self.bind(self.language_combo.setToolTip, "Choisissez une langue ou suivez celle du système. Le choix est enregistré. La langue du jeu reste indépendante.")
        self.music_tracks = {scene: music_track(scene) for scene in MUSIC_FILES}
        self.music_requested = self.preferences.value("interface/music", True) in (True, "true", "1", 1)
        self.music = MenuMusic(self, None)
        self.music_toggle = QToolButton()
        self.music_toggle.setObjectName("headerControl")
        self.bind(self.music_toggle.setText, "Musique")
        self.bind(self.music_toggle.setAccessibleName, "Musique")
        self.bind(self.music_toggle.setToolTip, "Activer ou couper la musique, indépendamment des sons des menus.")
        self.music_toggle.setCheckable(True)
        self.music_toggle.setEnabled(self.music.supported)
        self.music_toggle.setProperty("menuSound", "silent")
        self.music_toggle.toggled.connect(self.change_music)
        self.music.failed.connect(self.music_failed)
        header.addWidget(self.music_toggle)
        self.sound_toggle = QToolButton()
        self.sound_toggle.setObjectName("headerControl")
        self.bind(self.sound_toggle.setText, "Sons")
        self.bind(self.sound_toggle.setAccessibleName, "Sons des menus")
        self.bind(self.sound_toggle.setToolTip, "Activer ou couper les sons des menus.")
        self.sound_toggle.setCheckable(True)
        self.sound_toggle.setChecked(self.audio.enabled)
        self.sound_toggle.setEnabled(self.audio.supported)
        self.sound_toggle.setProperty("menuSound", "silent")
        self.sound_toggle.toggled.connect(self.change_sound)
        header.addWidget(self.sound_toggle)
        self.profile_menu = QToolButton()
        self.profile_menu.setObjectName("profileMenu")
        self.bind(self.profile_menu.setText, "Profils")
        self.profile_menu.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(self.profile_menu)
        self.import_profile_button = menu.addAction("")
        self.export_profile_button = menu.addAction("")
        menu.addSeparator()
        self.import_report_button = menu.addAction("")
        self.bind(self.import_profile_button.setText, "Importer un profil…")
        self.bind(self.export_profile_button.setText, "Exporter le profil…")
        self.bind(self.import_report_button.setText, "Reprendre depuis un rapport…")
        self.import_profile_button.triggered.connect(self.choose_profile)
        self.export_profile_button.triggered.connect(self.choose_profile_destination)
        self.import_report_button.triggered.connect(self.choose_creation_report)
        menu.addSeparator()
        from .ui_run_tools import show_challenge
        self.share_challenge_button = menu.addAction("")
        self.import_challenge_button = menu.addAction("")
        self.bind(self.share_challenge_button.setText, "Partager un défi…")
        self.bind(self.import_challenge_button.setText, "Importer un défi…")
        self.share_challenge_button.triggered.connect(lambda: show_challenge(self))
        self.import_challenge_button.triggered.connect(lambda: show_challenge(self, importing=True))
        menu.addSeparator()
        from .ui_support_report import show_support_report
        self.export_diagnostic_button = menu.addAction("")
        self.bind(self.export_diagnostic_button.setText, "Exporter un diagnostic…")
        self.export_diagnostic_button.triggered.connect(lambda: show_support_report(self))
        self.profile_menu.setMenu(menu)
        header.addWidget(self.profile_menu)
        header.addWidget(self.language_combo)
        outer.addLayout(header)
        self.game_views = QStackedWidget()
        outer.addWidget(self.game_views, 1)
        self.home = self.build_home()
        self.update_checker = UpdateChecker(__version__, self)
        if not allow_update_checks:
            self.update_checker.close()
        self.update_checker.available.connect(self.home.show_update)
        self.game_views.addWidget(self.home)
        self.colosseum = QWidget()
        self.game_views.addWidget(self.colosseum)
        self.game_views.setCurrentWidget(self.colosseum)
        outer, self.settings, self.step_buttons = wizard_frame(self.colosseum, self, self.go_step)

        source_layout = wizard_page(self.settings)
        heading = self.label("Choisissez votre ROM")
        heading.setObjectName("section")
        source_layout.addWidget(heading)
        source_layout.addWidget(self.note(Message(ROM_DESCRIPTION, game="Pokémon Colosseum")))
        source_layout.addSpacing(16)
        self.source, self.source_button = file_field(
            source_layout, self, "ROM d’&origine", "ROM d’origine",
            "Sélectionnez un fichier ISO, GCM ou RVZ, ou glissez-le ici", "Parcourir…", self.choose_source)
        source_layout.addWidget(self.note("La ROM sera vérifiée avant la création. Aucun fichier existant ne sera remplacé."))
        self.art_note = self.note(ROM_USE_NOTICE)
        source_layout.addWidget(self.art_note)
        self.source.editingFinished.connect(self.suggest_destination)
        source_layout.addStretch(1)

        self.build_settings_workspace()

        output_layout = wizard_page(self.settings)
        output_layout.setSpacing(8)
        self.output_scroll = self.settings.widget(self.settings.count() - 1)
        heading = self.label("Créez votre ROM")
        heading.setObjectName("section")
        output_layout.addWidget(heading)
        self.rom_output_fields = QWidget()
        rom_output_layout = QVBoxLayout(self.rom_output_fields)
        rom_output_layout.setContentsMargins(0, 0, 0, 0)
        output_layout.addWidget(self.rom_output_fields)
        self.destination, _ = file_field(
            rom_output_layout, self, "&Nouvelle ROM", "Nouvelle ROM",
            "Choisissez où enregistrer la nouvelle ROM", "Enregistrer sous…", self.choose_destination)
        self.destination.editingFinished.connect(self.sync_format)
        self.format = QComboBox()
        self.format.addItems(FORMATS)
        self.bind(self.format.setAccessibleName, "Format de sortie")
        format_widget = QWidget()
        format_row = QHBoxLayout(format_widget)
        format_row.setContentsMargins(0, 0, 0, 0)
        format_row.addWidget(self.label("Format de sortie"))
        format_row.addWidget(self.format)
        format_row.addStretch(1)
        output_layout.addWidget(format_widget)
        self.format.currentTextChanged.connect(self.format_changed)
        self.play_folder = PlayFolderFields(self, self, "colosseum")
        self.output_heading = heading
        self.bind(lambda fallback: self.output_heading.setText(self.text("Créez votre partie") if self.play_folder.enabled.isChecked() else fallback), "Créez votre ROM")
        output_layout.addWidget(self.play_folder)
        self.play_folder.attach_format(format_widget, output_layout)
        self.play_folder.enabled.toggled.connect(lambda enabled: self.rom_output_fields.setVisible(not enabled))
        self.rom_output_fields.setVisible(not self.play_folder.enabled.isChecked())
        self.play_folder.enabled.toggled.connect(lambda enabled: self.output_heading.setText(self.text("Créez votre partie" if enabled else "Créez votre ROM")))
        self.play_folder.enabled.toggled.connect(lambda enabled: self.create_button.setText(self.text("Créer le dossier" if enabled else "Créer la ROM" if self.current_options().has_changes else "Créer une copie à l’identique")))
        output_layout.addWidget(self.note("Un rapport avec la seed et les réglages sera enregistré à côté de la ROM."))
        self.review_toggle = QToolButton()
        self.bind(self.review_toggle.setText, "Réglages appliqués")
        self.review_toggle.setCheckable(True)
        self.review_toggle.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.review_toggle.setArrowType(Qt.ArrowType.RightArrow)
        output_layout.addWidget(self.review_toggle, 0, Qt.AlignmentFlag.AlignLeft)
        self.review_details = QLabel()
        self.review_details.setWordWrap(True)
        self.review_details.setTextFormat(Qt.TextFormat.PlainText)
        self.review_details.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.bind(self.review_details.setAccessibleDescription, "Les valeurs mémorisées sans effet ne sont pas affichées ici.")
        self.review_details.hide()
        output_layout.addWidget(self.review_details)
        self.review_toggle.toggled.connect(self.toggle_review_details)
        output_layout.addStretch(1)

        self.status = QLabel()
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        self.status.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        outer.addWidget(self.status)
        self.report_rom_status = QLabel()
        self.report_rom_status.setObjectName("note")
        self.report_rom_status.setWordWrap(True)
        self.report_rom_status.setTextFormat(Qt.TextFormat.PlainText)
        self.report_rom_status.hide()
        outer.addWidget(self.report_rom_status)
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.bind(self.progress_bar.setAccessibleName, "Progression de la création")
        self.progress_bar.hide()
        outer.addWidget(self.progress_bar)
        self.creation_log = CreationLog(outer, self)
        self.details, self.log = self.creation_log.toggle, self.creation_log.view
        footer = QHBoxLayout()
        self.back_button = self.button("Retour")
        self.back_button.setProperty("menuSound", "back")
        self.back_button.clicked.connect(self.go_back)
        footer.addWidget(self.back_button)
        self.open_folder = self.button("Ouvrir le dossier")
        self.open_report = self.button("Ouvrir le rapport")
        self.open_journal = self.button("Ouvrir le journal")
        self.open_folder.hide()
        self.open_report.hide()
        self.open_journal.hide()
        self.open_folder.clicked.connect(lambda: self.open_result(False))
        self.open_report.clicked.connect(lambda: self.open_result(True))
        self.open_journal.clicked.connect(self.show_journal)
        result_row = QHBoxLayout()
        result_row.addWidget(self.open_folder)
        result_row.addWidget(self.open_report)
        result_row.addWidget(self.open_journal)
        self.open_launcher = self.button("Ouvrir le lanceur")
        self.open_launcher.clicked.connect(self.open_result_launcher)
        self.open_launcher.hide()
        result_row.addWidget(self.open_launcher)
        result_row.addStretch(1)
        output_layout.addLayout(result_row)
        footer.addStretch(1)
        self.cancel_button = self.button("Annuler")
        self.cancel_button.setEnabled(False)
        self.cancel_button.hide()
        self.cancel_button.setProperty("menuSound", "back")
        self.cancel_button.clicked.connect(self.cancel)
        self.next_button = self.button("Continuer")
        self.next_button.setObjectName("primary")
        self.next_button.setDefault(True)
        self.next_button.clicked.connect(lambda: self.go_step(self.step+1))
        self.create_button = self.button("Créer la ROM")
        self.create_button.setObjectName("primary")
        self.create_button.clicked.connect(self.start)
        footer.addWidget(self.cancel_button)
        footer.addWidget(self.next_button)
        footer.addWidget(self.create_button)
        outer.addLayout(footer)
        self.setPalette(theme_palette(self.palette()))
        self.xd = XDWorkspace(self)
        self.game_views.addWidget(self.xd)
        self.setStyleSheet(STYLE)
        self.set_advanced_mode(False)
        self.set_options(recommended_preset())
        self.retranslate()
        self.refresh_navigation()
        self.language_combo.currentIndexChanged.connect(self.change_language)
        self.seed.textChanged.connect(self.refresh_review)
        self.source.textChanged.connect(self.refresh_review)
        self.source.textChanged.connect(self.match_source_format)
        self.seed.textChanged.connect(self.invalidate_preview)
        self.source.textChanged.connect(self.invalidate_preview)
        self.source.textChanged.connect(self.schedule_report_rom_check)
        images, sounds = interface_assets()
        self.apply_artwork(images)
        self.audio.set_paths(sounds)
        self.sound_toggle.setEnabled(self.audio.supported and bool(sounds))
        self.audio.attach()
        for control in self.findChildren(QComboBox) + self.findChildren(QSpinBox) + self.findChildren(QDoubleSpinBox) + self.findChildren(QTabBar):
            control.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            control.installEventFilter(self.wheel_guard)
        self.known_preview = KnownPreview(self, self)
        self.xd.known_preview = KnownPreview(self, self.xd, xd=True)
        self.game_views.currentChanged.connect(self.schedule_known_previews)
        if start_on_home:
            self.show_home()
        self.game_views.currentChanged.connect(self.refresh_music_scene)
        self.refresh_music_scene()

    def change_music(self, enabled):
        self.music_requested = bool(enabled)
        self.preferences.setValue("interface/music", self.music_requested)
        self.preferences.sync()
        self.refresh_music_scene()

    def refresh_music_scene(self):
        if any(process.poll() is None for process in getattr(self, "play_processes", ())):
            self.music.stop()
            return
        current = self.game_views.currentWidget()
        scene = "home" if current is self.home else "xd" if current is self.xd else "colosseum"
        self.music.set_track(self.music_tracks[scene])
        self.music_toggle.setEnabled(self.music.supported)
        playing = False
        if self.music_requested and self.music.supported:
            playing = self.music.start()
            if not playing:
                self.music_failed()
        else:
            self.music.stop()
        with QSignalBlocker(self.music_toggle):
            self.music_toggle.setChecked(playing)

    def music_failed(self):
        with QSignalBlocker(self.music_toggle):
            self.music_toggle.setChecked(False)
        self.set_status("Lecture de la musique indisponible. Les autres fonctions restent disponibles.")

    def change_sound(self, enabled):
        self.audio.set_enabled(enabled)
        self.preferences.setValue("interface/sounds", bool(enabled))
        self.preferences.sync()

    def build_home(self):
        home = GameSelection(self)
        self.open_colosseum, self.open_xd = home.colosseum, home.xd
        return home

    def show_home(self):
        if self.busy or self.home.updating:
            return
        self.game_views.setCurrentWidget(self.home)
        self.logo.hide()
        self.brand_logo.setVisible(not self.brand_pixmap.isNull())
        self.title.setVisible(self.brand_pixmap.isNull())
        self.title.setText("ORRE RANDOMIZER")
        self.title.setAccessibleName(APP_NAME)
        self.profile_menu.hide()
        self.apply_game_style()
        self.home.setFocus(Qt.FocusReason.OtherFocusReason)
        self.update_checker.check_once()

    def show_colosseum(self):
        if self.busy or self.home.updating:
            return
        self.game_views.setCurrentWidget(self.colosseum)
        self.brand_logo.hide()
        self.title.show()
        self.logo.setPixmap(QPixmap(str(self.artwork["logo"])) if "logo" in self.artwork else QPixmap())
        self.logo.setVisible("logo" in self.artwork)
        self.title.setText("RANDOMIZER" if "logo" in self.artwork else "COLOSSEUM")
        self.title.setAccessibleName("Pokémon Colosseum")
        self.profile_menu.show()
        self.apply_game_style()
        self.source.setFocus()

    def show_xd(self):
        if self.busy or self.home.updating:
            return
        self.game_views.setCurrentWidget(self.xd)
        self.brand_logo.hide()
        self.title.show()
        self.logo.setPixmap(self.xd_logo)
        self.logo.setVisible(not self.xd_logo.isNull())
        self.title.setText("RANDOMIZER" if not self.xd_logo.isNull() else "POKÉMON XD")
        self.title.setAccessibleName("Pokémon XD")
        self.profile_menu.show()
        self.xd.refresh_preview_identity()
        self.apply_game_style()
        self.xd.focus_current_step()

    def apply_game_style(self):
        home = self.game_views.currentWidget() is self.home
        xd = self.game_views.currentWidget() is self.xd
        self.surface.set_home(home)
        self.surface.set_xd(xd)
        if home:
            style = HOME_STYLE
        elif xd:
            style = XD_STYLE
        else:
            style = STYLE
        self.setStyleSheet(style + (JAPANESE_FONT_STYLE if self.language == "ja" else ""))
        self.setPalette(theme_palette(self.palette(), home=home, xd=xd))

    def go_back(self):
        if self.step == 0:
            self.show_home()
        else:
            self.go_step(self.step - 1)

    def build_settings_workspace(self):
        layout = wizard_page(self.settings, scrolling=False)
        self.workspace_tabs, self.seed, self.workspace_pages = settings_workspace(layout, self)
        self.workspace_tabs.currentChanged.connect(self.change_workspace_view)
        self.configuration_pages, (self.simple_mode, self.advanced_mode) = configuration_workspace(
            self, self.workspace_pages, self.set_advanced_mode)
        self.simple_panel = QWidget()
        simple = QVBoxLayout(self.simple_panel)
        simple.setContentsMargins(0, 8, 0, 0)
        self.presets = preset_buttons(self, simple, (recommended_preset, species_preset, Options.none),
                                      self.set_options)
        self.preset_description = QLabel()
        self.preset_description.setWordWrap(True)
        simple.addWidget(self.preset_description)
        self.preset_common = self.note(PRESET_EVOLUTIONS)
        simple.addWidget(self.preset_common)
        self.preset_legendaries = self.note(PRESET_LEGENDARIES)
        simple.addWidget(self.preset_legendaries)
        self.preset_shiny = self.note(PRESET_SHINIES)
        simple.addWidget(self.preset_shiny)
        self.preset_native = self.note(COLOSSEUM_PRESET_NATIVE)
        simple.addWidget(self.preset_native)
        simple.addStretch(1)
        self.configuration_pages.addWidget(scroll_area(self.simple_panel))

        self.rule_panel = panel = RuleNavigation(self, self.reset_rule_category)
        self.rule_search, self.rule_reset = panel.search, panel.reset
        self.rule_search_note, self.category_selector = panel.notice, panel.selector
        self.rule_content = panel.content
        self.rule_nav, self.rule_pages, self.rule_results = panel.categories, panel.pages, panel.results
        self.rule_checks, self.rule_fields = {}, {}
        self.build_rules()
        self.rule_nav.currentRowChanged.connect(self.rule_category_changed)
        self.rule_search.textChanged.connect(self.search_rules)
        self.rule_search.returnPressed.connect(lambda: self.open_rule_result(self.rule_results.currentItem()))
        self.rule_results.itemClicked.connect(self.open_rule_result)
        self.rule_results.itemActivated.connect(self.open_rule_result)
        self.rule_category_changed()
        self.configuration_pages.addWidget(self.rule_panel)

        self.build_preview_workspace()

    def build_preview_workspace(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        (self.preview_tabs, self.preview_button, self.preview_cancel_button, self.preview_status,
         self.preview_progress) = preview_toolbar(
            layout, self, (Message("Starters · {count}", count=2), Message("Obscurs · {count}", count=48),
                           Message("Cadeaux · {count}", count=4)), self.start_preview, self.cancel_preview)
        self.family_tab = self.preview_tabs.addTab("")
        self.preview_tabs.setTabVisible(self.family_tab, False)
        self.bonus_event_tab = self.preview_tabs.addTab("")
        self.bind(lambda value: self.preview_tabs.setTabText(self.bonus_event_tab, value), "Événements")
        self.preview_hint = self.note("Calculez l’aperçu pour afficher le tirage de cette seed.")
        self.preview_hint.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.preview_hint)
        self.preview_search = search_field(self, "Rechercher un Pokémon…")
        layout.addWidget(self.preview_search)
        self.preview_pages = QStackedWidget()
        layout.addWidget(self.preview_pages, 1)
        self.party_strip = QWidget()
        party = QVBoxLayout(self.party_strip)
        party.setContentsMargins(0, 12, 0, 0)
        preview_pair = QHBoxLayout()
        self.portraits, self.preview_names, self.starter_detail_buttons = {}, {}, {}
        for key, message in (("umbreon", "Premier starter"), ("espeon", "Second starter")):
            slot, self.portraits[key], self.preview_names[key], self.starter_detail_buttons[key] = starter_slot(
                self, message, lambda checked=False, key=key: self.show_starter_detail(key))
            preview_pair.addLayout(slot, 1)
        party.addLayout(preview_pair)
        self.preview_shiny_status = QLabel()
        self.preview_shiny_status.setWordWrap(True)
        self.preview_shiny_status.setObjectName("note")
        self.preview_shiny_status.setTextFormat(Qt.TextFormat.PlainText)
        party.addWidget(self.preview_shiny_status)
        party.addStretch(1)
        self.preview_pages.addWidget(scroll_area(self.party_strip))
        self.unknown_portrait = self.placeholder_portrait("#172c33", "#8be8e7")
        self.xd_unknown_portrait = self.placeholder_portrait("#382527", "#ffb384", circular=True)
        self.encounters_tree = EncounterTable(self, "Tirage des Pokémon obscurs et offerts")
        self.encounters_scrollbar = self.encounters_tree.scrollbar
        self.preview_pages.addWidget(self.encounters_tree)
        family_page = QWidget()
        family_layout = QVBoxLayout(family_page)
        family_layout.setContentsMargins(0, 12, 0, 0)
        heading = self.label("Familles en double")
        heading.setObjectName("subheading")
        family_layout.addWidget(heading)
        self.family_duplicates = QLabel()
        self.family_duplicates.setTextFormat(Qt.TextFormat.PlainText)
        self.family_duplicates.setWordWrap(True)
        family_layout.addWidget(self.family_duplicates)
        family_layout.addStretch(1)
        self.preview_pages.addWidget(scroll_area(family_page))
        self.bonus_event_preview = BonusEventPreview(self)
        self.preview_pages.addWidget(scroll_area(self.bonus_event_preview))
        footer = QHBoxLayout()
        self.encounter_detail_hint = self.label("Cliquez sur une ligne pour ouvrir sa fiche.")
        self.encounter_detail_hint.setObjectName("previewCount")
        footer.addWidget(self.encounter_detail_hint)
        footer.addStretch(1)
        self.preview_count = QLabel()
        self.preview_count.setObjectName("previewCount")
        footer.addWidget(self.preview_count)
        layout.addLayout(footer)
        self.workspace_pages.addWidget(page)
        self.preview_tabs.currentChanged.connect(self.change_preview_group)
        self.preview_search.textChanged.connect(self.filter_encounters)
        self.encounters_scrollbar.valueChanged.connect(self.update_preview_count)
        self.encounters_tree.itemClicked.connect(lambda item, _column: self.show_encounter_detail(item))
        for key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            shortcut = QShortcut(QKeySequence(key), self.encounters_tree)
            shortcut.setContext(Qt.ShortcutContext.WidgetShortcut)
            shortcut.activated.connect(lambda: self.show_encounter_detail(self.encounters_tree.currentItem()))
        self.change_preview_group(0)

    def change_workspace_view(self, index):
        self.workspace_pages.setCurrentIndex(index)
        self.refresh_settings_help()
        self.keep_rule_visible()
        self.render_preview()

    def schedule_known_previews(self):
        for workspace in (self, self.xd):
            workspace.known_preview.schedule()

    def preview_rows(self):
        if self.preview_result is not None:
            return self.preview_result
        if hasattr(self, 'known_preview'):
            return self.known_preview.rows(self.current_options())
        return baseline_rows(self.current_options())

    def change_preview_group(self, index):
        page = 3 if index == self.bonus_event_tab else 2 if index == self.family_tab else int(index != 0)
        self.preview_pages.setCurrentIndex(page)
        self.preview_search.setVisible(index in (1, 2))
        self.refresh_settings_help()
        self.render_encounters()
        if hasattr(self, "create_button"):
            self.update_preview_controls()

    def refresh_settings_help(self):
        if hasattr(self, "status") and self.step == 1 and not self.busy:
            message = "Le mode Avancé permet de modifier chaque option du choix sélectionné."
            if self.workspace_tabs.currentIndex() == 1:
                message = "Aperçu pour une nouvelle partie. Aucune ROM n’a été créée."
                if self.preview_tabs.currentIndex() == 2:
                    message = "Les conditions d’obtention sont indiquées pour chaque cadeau."
            self.status.setStyleSheet("")
            self.set_status(message)

    def set_advanced_mode(self, advanced):
        self.simple_mode.setChecked(not advanced)
        self.advanced_mode.setChecked(advanced)
        self.configuration_pages.setCurrentIndex(int(advanced))
        if not advanced:
            self.rule_search.clear()
        self.rule_visibility_timer.start(0)

    def refresh_navigation(self):
        self.settings.setCurrentIndex(self.step)
        self.creation_log.set_step(self.step)
        for index, button in enumerate(self.step_buttons):
            button.setChecked(index == self.step)
            button.setIcon(self.cursor_icon if index == self.step else QIcon())
            button.setEnabled(not self.busy)
        self.back_button.setEnabled(not self.busy)
        self.back_button.setText(self.text("Accueil" if self.step == 0 else "Retour"))
        self.profile_menu.setEnabled(not self.busy)
        self.next_button.setVisible(self.step < 2)
        self.next_button.setEnabled(not self.busy)
        self.next_button.setDefault(self.step < 2)
        self.create_button.setVisible(self.step == 2)
        self.create_button.setDefault(self.step == 2)
        self.refresh_review()
        self.update_preview_controls()
        if hasattr(self, 'known_preview'):
            self.known_preview.schedule()

    def refresh_review(self):
        if not hasattr(self, "review_details"):
            return
        options = self.current_options()
        preset = next((button.text() for button, constructor in self.presets if options == constructor()), self.text("Personnalisés"))
        header = self.text("Réglages : {preset}\nSeed : {seed}", preset=preset, seed=self.seed.text())
        details = header + "\n\n" + configuration_review(options, self.language)
        self.review_details.setText(details)
        self.review_details.setVisible(self.review_toggle.isChecked())

    def toggle_review_details(self, checked):
        self.review_details.setVisible(checked and bool(self.review_details.text()))
        self.review_toggle.setArrowType(Qt.ArrowType.DownArrow if checked else Qt.ArrowType.RightArrow)
        if checked:
            QTimer.singleShot(0, self, self.reveal_review_details)

    def reveal_review_details(self):
        if self.review_details.isVisible():
            content = self.output_scroll.widget()
            top = self.review_details.mapTo(content, self.review_details.rect().topLeft()).y()
            self.output_scroll.ensureVisible(0, top + min(72, self.review_details.height()), 0, 12)

    def go_step(self, index):
        if self.busy or self.home.updating or not 0 <= index <= 2:
            return
        try:
            if index > self.step:
                source = Path(self.source.text().strip())
                if not self.source.text().strip() or not source.is_file():
                    raise UserError("Sélectionnez un fichier ISO, GCM ou RVZ existant.")
                if source.suffix.lower() not in SUFFIXES:
                    raise UserError("Sélectionnez un fichier ISO, GCM ou RVZ existant.")
                if source.suffix.lower() in RAW_SUFFIXES:
                    check_header(source)
                self.suggest_destination()
                if index == 2:
                    validate_seed(self.seed.text())
                    validate_options(self.current_options())
        except (UserError, OSError, FormatError) as error:
            self.show_error(error, False)
            self.refresh_navigation()
            return
        self.step = index
        self.status.setStyleSheet("")
        self.set_status(STEP_HELP[index])
        self.refresh_settings_help()
        self.refresh_navigation()

    def apply_artwork(self, assets):
        if not assets:
            return
        self.artwork = assets
        if "colosseum" not in self.home.logo_assets:
            self.home.colosseum.set_logo(QPixmap(str(assets["logo"])) if "logo" in assets else QPixmap())
        self.surface.set_background(assets.get("background"))
        self.render_preview()
        if "logo" in assets:
            self.logo.setPixmap(QPixmap(str(assets["logo"])))
            self.logo.show()

    def build_rules(self):
        descriptions = CATEGORY_HELP
        self.rule_groups = list(descriptions)
        for group, description in descriptions.items():
            scroll_page = QScrollArea()
            scroll_page.setWidgetResizable(True)
            scroll_page.setFrameShape(QFrame.Shape.NoFrame)
            page = QWidget()
            page_layout = QVBoxLayout(page)
            page_layout.setSpacing(8)
            page_layout.addWidget(self.note(description))
            for item in fields(Options):
                if item.metadata["group"] == group:
                    kind = item.metadata["kind"]
                    if kind == "bool":
                        control = MenuCheckBox(page)
                        self.bind(control.setText, item.metadata["label"])
                        control.setChecked(item.default)
                        self.rule_checks[item.name] = control
                        if item.metadata.get("retired"):
                            control.hide()
                        else:
                            page_layout.addWidget(control)
                        control.toggled.connect(self.rules_changed)
                    else:
                        form = QFormLayout()
                        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
                        if item.metadata.get("selector") == "species":
                            control = SpeciesChoice(self)
                            control.currentIndexChanged.connect(self.rules_changed)
                        elif kind == "choice":
                            control = QComboBox()
                            for value, label in item.metadata["choices"]:
                                index = control.count()
                                control.addItem("", value)
                                self.bind(lambda text, widget=control, index=index: widget.setItemText(index, text), label)
                            control.setCurrentIndex(control.findData(item.default))
                            control.currentIndexChanged.connect(self.rules_changed)
                        elif kind in ("species_set", "type_set"):
                            control = ExcludedSelection(kind, self)
                            control.valueChanged.connect(self.rules_changed)
                        else:
                            control = QDoubleSpinBox() if kind == "float" else QSpinBox()
                            if kind == "float" and "decimals" in item.metadata:
                                control.setDecimals(item.metadata["decimals"])
                            control.setRange(item.metadata["minimum"], item.metadata["maximum"])
                            control.setSingleStep(item.metadata["step"])
                            control.setValue(item.default)
                            control.valueChanged.connect(self.rules_changed)
                        field_label = self.label(item.metadata["label"])
                        field_label.setWordWrap(True)
                        field_label.setBuddy(control)
                        form.addRow(field_label, control)
                        page_layout.addLayout(form)
                    self.bind(control.setAccessibleName, item.metadata["label"])
                    self.bind(control.setToolTip, item.metadata["description"])
                    self.bind(control.setAccessibleDescription, item.metadata["description"])
                    self.rule_fields[item.name] = control
            if group == "Chromatiques":
                page_layout.addWidget(self.note("0 % : aucun ; 100 % : tous. Les Pokémon déjà générés gardent leur tirage."))
            page_layout.addStretch(1)
            scroll_page.setWidget(page)
            self.rule_panel.add_category(group, scroll_page)
        self.rule_nav.currentRowChanged.connect(lambda _row: self.keep_rule_visible())
        self.rule_nav.setCurrentRow(0)

    def keep_rule_visible(self):
        if hasattr(self, "rule_nav") and self.rule_nav.currentItem() is not None:
            self.rule_panel.fit()
        if hasattr(self, "preview_count"):
            self.update_preview_count()

    def refresh_brand_logo(self):
        height = 88 if self.width() >= 900 and self.height() >= 700 else 48
        self.brand_logo.setFixedHeight(height)
        if not self.brand_pixmap.isNull():
            self.brand_logo.setPixmap(self.brand_pixmap.scaledToHeight(height, Qt.TransformationMode.SmoothTransformation))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "brand_logo"):
            self.refresh_brand_logo()
        if hasattr(self, "title"):
            compact = event.size().width() < 820
            if self.title.property("compact") != compact:
                self.title.setProperty("compact", compact)
                self.title.setStyleSheet("font-size: 20px;" if compact else "")
        if hasattr(self, "rule_visibility_timer"):
            self.rule_visibility_timer.start(0)

    def rule_category_changed(self, index=None):
        if index is not None and self.rule_search.text().strip():
            self.rule_search.clear()
        current = self.rule_nav.currentRow()
        if 0 <= current < len(self.rule_groups):
            category = self.text(self.rule_groups[current])
            self.category_selector.setToolTip(category)
            message = self.text("Rétablir uniquement « {category} » selon le mode « Pokémon + capacités ». Les autres catégories restent intactes.",
                                category=category)
            self.rule_reset.setToolTip(message)
            self.rule_reset.setAccessibleName(message)

    def search_rules(self, _text=None):
        query = self.rule_search.text().strip()
        matches = search_settings(query, self.language)
        self._setting_result_items = self.rule_panel.show_results(matches, busy=self.busy)
        if matches:
            self.set_status("Résultats : {count}", count=len(matches))
        elif not query and self.step == 1 and _text is not None:
            self.refresh_settings_help()
        self.keep_rule_visible()

    def open_rule_result(self, item):
        if item is None or not self.rule_search.text().strip():
            return
        name = item.data(Qt.ItemDataRole.UserRole)
        metadata = next((item.metadata for item in fields(Options) if item.name == name), None)
        if metadata is None:
            return
        self.rule_search.clear()
        self.rule_nav.setCurrentRow(self.rule_groups.index(metadata["group"]))
        control = self.rule_fields[name]
        page = self.rule_pages.currentWidget()
        page.ensureWidgetVisible(control, 12, 24)
        if control.isEnabled():
            control.setFocus(Qt.FocusReason.OtherFocusReason)
        self.set_status("Réglage : {label}.", label=self.text(metadata["label"]))
        if not control.isEnabled():
            self.status.setText(self.status.text() + " " + self.text("Cette option dépend d’un autre réglage."))
        QTimer.singleShot(0, self, lambda: page.ensureWidgetVisible(control, 12, 24))

    def reset_rule_category(self):
        current = self.rule_nav.currentRow()
        if self.busy or self.rule_search.text().strip() or not 0 <= current < len(self.rule_groups):
            return
        group = self.rule_groups[current]
        reference = recommended_preset()
        values = {item.name: getattr(reference, item.name) for item in fields(Options) if item.metadata["group"] == group}
        self.set_options(replace(self.current_options(), **values))
        self.set_status("Catégorie « {category} » : valeurs conseillées rétablies.", category=self.text(group))

    def text(self, message: str, **parameters) -> str:
        return translate(Message(message, **parameters) if parameters else message, self.language)

    def bind(self, setter, message: str):
        binding = (setter, message)
        self._text_bindings.append(binding)
        target = getattr(setter, "__self__", None)
        if isinstance(target, QObject):
            def forget_binding(_object=None):
                if binding in self._text_bindings:
                    self._text_bindings.remove(binding)
            target.destroyed.connect(forget_binding)
        setter(self.text(message))

    def label(self, message: str) -> QLabel:
        widget = QLabel()
        self.bind(widget.setText, message)
        return widget

    def note(self, message: str) -> QLabel:
        widget = self.label(message)
        widget.setWordWrap(True)
        widget.setObjectName("note")
        return widget

    def button(self, message: str) -> QPushButton:
        widget = QPushButton()
        self.bind(widget.setText, message)
        return widget

    def set_status(self, message: str, **parameters):
        self._status_message = Message(message, **parameters) if parameters else message
        self.status.setText(self.text(self._status_message))

    def append_log(self, message: str):
        self.creation_log.append(message)

    def error_message(self, error) -> str:
        if isinstance(error, OSError):
            return Message("Impossible d’accéder au fichier : {detail}", detail=str(error))
        message = error.args[0] if isinstance(error, Exception) and len(error.args) == 1 else str(error)
        if isinstance(error, FormatError) and not is_translatable(message):
            return Message("Création impossible : {detail}", detail=message)
        return message

    def retranslate(self):
        self.setLocale(QLocale(self.language))
        self.apply_game_style()
        app = QApplication.instance()
        if self._qt_translator is not None:
            app.removeTranslator(self._qt_translator)
            self._qt_translator = None
        if self.language != "en":
            translator = QTranslator(self)
            if translator.load("qtbase_" + self.language, QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
                app.installTranslator(translator)
                self._qt_translator = translator
        for setter, message in self._text_bindings:
            setter(self.text(message))
        self.xd.retranslate()
        self.home.retranslate()
        self.rule_visibility_timer.start(0)
        for control in self.rule_fields.values():
            if isinstance(control, (ExcludedSelection, SpeciesChoice)):
                control.retranslate()
        system = resolve_language("system", self.system_languages)
        self.language_combo.setItemText(0, self.text("Système ({language})", language=LANGUAGES[system]))
        self.language_combo.ensurePolished()
        metrics = self.language_combo.fontMetrics()
        widest = max(metrics.horizontalAdvance(self.language_combo.itemText(index))
                     for index in range(self.language_combo.count()))
        self.language_combo.setMinimumWidth(widest + 36)
        self.status.setText(self.text(self._status_message))
        self.creation_log.retranslate()
        self.rules_changed()
        self.refresh_review()
        self.render_preview()
        self.render_report_rom_status()
        self.back_button.setText(self.text("Accueil" if self.step == 0 else "Retour"))
        self.search_rules()
        self.rule_category_changed()
        if self.detail_window is not None:
            self.detail_window.close()
            self.detail_window = None

    @Slot(int)
    def change_language(self, _index):
        self.language_preference = self.language_combo.currentData()
        self.language = resolve_language(self.language_preference, self.system_languages)
        self.retranslate()
        self.preferences.setValue("interface/language", self.language_preference)
        self.preferences.sync()
        if self.preferences.status() != QSettings.Status.NoError:
            self.set_status("Impossible d’enregistrer la langue. Le choix reste actif jusqu’à la fermeture.")

    def current_options(self) -> Options:
        values = {}
        for name, control in self.rule_fields.items():
            values[name] = (control.isChecked() if isinstance(control, QCheckBox) else
                            control.value() if isinstance(control, SpeciesChoice) else
                            control.currentData() if isinstance(control, QComboBox) else control.value())
        return Options(**values)

    def set_options(self, options: Options):
        for name, value in asdict(options).items():
            control = self.rule_fields[name]
            control.blockSignals(True)
            if isinstance(control, QCheckBox):
                control.setChecked(value)
            elif isinstance(control, QComboBox):
                control.setCurrentIndex(control.findData(value))
            else:
                control.setValue(value)
            control.blockSignals(False)
        self.rules_changed()

    def rules_changed(self):
        if not hasattr(self, "create_button"):
            return
        shadows = self.rule_checks["randomize_shadows"].isChecked()
        self.rule_fields["trainer_theme_mode"].setEnabled(self.rule_checks["randomize_trainers"].isChecked())
        self.rule_fields["trainer_evolution_level"].setEnabled(self.rule_checks["trainer_force_evolved"].isChecked())
        self.rule_fields["shiny_chance_percent"].setEnabled(self.rule_checks["custom_shinies"].isChecked())
        self.rule_checks["roll_starter_shiny_in_game"].setEnabled(self.rule_checks["custom_shinies"].isChecked())
        self.rule_checks["seeded_shinies"].setEnabled(False)
        self.rule_checks["unique_shadows"].setEnabled(shadows)
        self.rule_checks["randomize_legendary_shadows"].setEnabled(shadows)
        if not shadows:
            self.rule_checks["unique_shadows"].setChecked(False)
        for name in ("boss_shadow_legendary_mode", "boss_shadow_power_mode", "boss_shadow_min_bst"):
            self.rule_fields[name].setEnabled(shadows)
        starters = any(self.rule_checks[name].isChecked() for name in ("starter_umbreon", "starter_espeon"))
        for name in ("starter_balance_pair", "starter_distinct_families", "starter_complementary_types", "starter_stage", "starter_three_stage_families"):
            self.rule_fields[name].setEnabled(starters)
        for name in ("event_pikachu_purifications", "event_celebi_purifications", "event_pikachu_level", "event_celebi_level"):
            self.rule_fields[name].setEnabled(self.rule_checks["accessible_event_gifts"].isChecked())
        for name in ("postgame_randomize_team", "postgame_randomize_lugia"):
            self.rule_checks[name].setEnabled(self.rule_checks["postgame_shadow_lugia"].isChecked())
        for key in ("umbreon", "espeon"):
            self.rule_fields["starter_" + key + "_species"].setEnabled(self.rule_checks["starter_" + key].isChecked())
        progressive = self.rule_checks["progressive_levels"].isChecked()
        self.rule_fields["trainer_level_multiplier"].setEnabled(not progressive)
        for name in ("early_level_multiplier", "mid_level_multiplier", "late_level_multiplier"):
            self.rule_fields[name].setEnabled(progressive)
        for name in ("capture_rate_multiplier", "minimum_catch_rate"):
            self.rule_fields[name].setEnabled(not self.rule_checks["guaranteed_capture"].isChecked())
        self.create_button.setText(self.text("Créer le dossier" if self.play_folder.enabled.isChecked() else "Créer la ROM" if self.current_options().has_changes
                                             else "Créer une copie à l’identique"))
        options = self.current_options()
        descriptions = PRESET_DESCRIPTIONS
        selected = None
        for index, (button, constructor) in enumerate(self.presets):
            active = options == constructor()
            button.setChecked(active)
            button.setIcon(self.cursor_icon if active else QIcon())
            if active:
                selected = index
        self.preset_description.setText(self.text(descriptions[selected]) if selected is not None else
                                        self.text(CUSTOM_PRESET))
        self.preset_common.setVisible(selected in (0, 1))
        self.preset_legendaries.setVisible(selected in (0, 1))
        self.preset_shiny.setVisible(selected in (0, 1))
        self.preset_native.setVisible(selected in (0, 1))
        self.refresh_review()
        self.refresh_settings_help()
        if self.preview_key is None:
            self.render_preview()
        else:
            self.invalidate_preview()

    def preview_configuration(self):
        source = self.source.text().strip()
        try:
            stat = Path(source).stat() if source else None
            identity = (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns) if stat else None
        except (OSError, ValueError):
            identity = None
        return source, self.seed.text(), self.current_options(), None, identity

    def update_preview_controls(self):
        known = getattr(self, 'known_preview', None)
        loading_known = bool(known and known.running)
        running = self.preview_thread is not None and (getattr(self, 'preview_owner', self) is self
                                                      or loading_known and known.reveal_requested)
        ready = self.preview_result is not None and self.preview_key == self.preview_configuration()
        rolling = running and self.preview_key is not None and not ready and not self.preview_cancel_event.is_set()
        if rolling and not self.roulette_timer.isActive():
            self.roulette_timer.start()
        elif not rolling:
            self.roulette_timer.stop()
        self.preview_button.setText(self.text(self._preview_action))
        self.preview_button.setVisible(not running and not ready)
        self.preview_button.setEnabled(not self.busy and (self.preview_thread is None or loading_known)
                                       and not ready and not (known and known.reveal_requested))
        self.preview_status.setVisible(ready or loading_known)
        self.preview_hint.setVisible(not ready and not running and self._preview_action != "Calculer l’aperçu")
        self.preview_status.setToolTip(self.text(self._preview_message))
        status = (self.text("Aperçu à jour") if ready else
                  self.text("Annulation de l’aperçu…") if self.preview_cancel_event.is_set() else
                  self.text("Chargement des Pokémon connus…") if loading_known and not known.reveal_requested else
                  self.text("Calcul en cours…"))
        self.preview_status.setText(("✓ " if ready else "") + status)
        self.preview_status.setAccessibleName(status)
        self.preview_progress.setAccessibleName(status)
        self.preview_progress.setVisible((running or loading_known) and not ready)
        if loading_known and not running:
            self.preview_progress.setRange(0, 0)
        self.preview_cancel_button.setText(self.text("Annulation de l’aperçu…" if self.preview_cancel_event.is_set()
                                                    else "Annuler l’aperçu"))
        self.preview_cancel_button.setVisible((running or loading_known) and not ready)
        self.preview_cancel_button.setEnabled((running or loading_known) and not self.preview_cancel_event.is_set())
        self.create_button.setEnabled(not self.busy and self.preview_thread is None)

    def render_preview(self):
        if hasattr(self, 'known_preview'):
            self.known_preview.schedule()
        result = self.preview_rows()
        rows = {row["key"]: row for row in result["starters"]}
        for key, button in self.starter_detail_buttons.items():
            row = rows.get(key, {})
            ready = bool(row.get("details"))
            button.setEnabled(ready)
            button.setVisible(ready)
            name = self.preview_row_name(row)
            markup = self.preview_row_name(row, rich=True) if row.get("shiny") else None
            self.render_starter(key, name, self.preview_portrait(row), markup)
        self.preview_hint.setText(self.text(self._preview_message))
        self.render_shiny_status()
        self.render_family_duplicates(result)
        self.bonus_event_preview.render(self.current_options(), result)
        self.render_encounters()
        self.update_preview_controls()

    def render_family_duplicates(self, result):
        groups = result.get("family_duplicates", [])
        self.preview_tabs.setTabVisible(self.family_tab, bool(groups))
        if not groups:
            self.family_duplicates.clear()
            return
        names = {row["key"]: self.text("{name} (starter)", name=self.preview_species_name(row))
                 for row in result["starters"]}
        names.update({row["key"]: self.text("{name} (cadeau)", name=self.preview_species_name(row))
                      for row in result["gifts"]})
        names.update({f"shadow:{row['shadow_id']}": self.text("{name} (obscur nº {number})",
                      name=self.preview_species_name(row), number=f"{colosseum_shadow_number(row['shadow_id']):02d}")
                      for row in result["shadows"]})
        names.update({f"shadow:{row['shadow_id']}": self.text("{name} (obscur nº {number})",
                      name=self.preview_species_name(row), number=f"{colosseum_shadow_number(row['shadow_id']):02d}")
                      for row in result.get("postgame_shadow_lugia", {}).get("team", []) if row.get("shadow_id")})
        self.preview_tabs.setTabText(self.family_tab, self.text("Doublons · {count}", count=len(groups)))
        self.family_duplicates.setText("\n\n".join(" · ".join(names[key] for key in group) for group in groups))

    def render_starter(self, key, name, icon, markup=None):
        portrait = self.portraits[key]
        portrait.setPixmap(icon.pixmap(42, 42))
        portrait.setAccessibleName(name)
        portrait.setToolTip(name)
        label = self.preview_names[key]
        label.setTextFormat(Qt.TextFormat.RichText if markup else Qt.TextFormat.PlainText)
        label.setText(markup or name)

    @staticmethod
    def placeholder_portrait(background, foreground, *, circular=False):
        return unknown_portrait(background, foreground, circular=circular)

    def preview_portrait(self, row, *, xd=False):
        image = QPixmap()
        if row.get("portrait_png"):
            # Portraits have a PNG-only contract. Do not probe unrelated image
            # plugins on malformed/partial preview data while workers finish.
            if row["portrait_png"].startswith(b"\x89PNG\r\n\x1a\n"):
                image.loadFromData(row["portrait_png"], "PNG")
        elif not xd and not row.get('shiny') and (key := {197: "umbreon", 196: "espeon", 25: "pikachu"}.get(row.get("national_dex"))) in self.artwork:
            image.load(str(self.artwork[key]))
        if image.isNull():
            return self.xd_unknown_portrait if xd else self.unknown_portrait
        return QIcon(circular_portrait(image) if xd else image)

    @Slot(object)
    def load_roulette_faces(self, faces):
        if not self.roulette_timer.isActive():
            return
        self.roulette_faces = {dex: self.preview_portrait(dict(portrait_png=png)) for dex, png in faces.items()}

    @Slot()
    def advance_roulette(self):
        if not self.preview_pages.isVisible():
            return
        self.roulette_index = (self.roulette_index + 1) % len(ROULETTE_SPECIES)

        def sample(offset):
            dex = ROULETTE_SPECIES[(self.roulette_index + offset * 7) % len(ROULETTE_SPECIES)]
            return SPECIES_NAMES[self.language][dex].capitalize(), self.roulette_faces.get(dex, self.unknown_portrait)

        if self.preview_tabs.currentIndex() == 0:
            for index, row in enumerate(baseline_rows(self.current_options())["starters"]):
                if row["national_dex"] is None:
                    self.render_starter(row["key"], *sample(index))
            return
        if self.preview_tabs.currentIndex() == self.bonus_event_tab:
            self.bonus_event_preview.animate(sample)
            return
        tree = self.encounters_tree
        viewport = tree.viewport().rect()
        for index in range(tree.topLevelItemCount()):
            item = tree.topLevelItem(index)
            row = item.data(0, Qt.ItemDataRole.UserRole + 2)
            if row.get("national_dex") is None and viewport.intersects(tree.visualItemRect(item)):
                name, icon = sample(index)
                item.setText(tree.result_column, name)
                item.setIcon(tree.result_column, icon)

    def render_shiny_status(self):
        self.preview_shiny_status.setText(self.shiny_status_text(self.current_options()))

    def shiny_status_text(self, options, *, xd=False):
        from .engine.shiny_rules import rolls_starter_shiny
        if not options.custom_shinies:
            status = self.text("Chromatiques : règles du jeu d’origine." if xd else
                "Avec les règles d’origine, les starters ont 0 % de chance d’être chromatiques. Pour les obscurs capturés, c’est environ 1 sur 8 192 (0,0122 %).")
        elif options.shiny_chance_percent == 100:
            status = self.text("★ 100 % : starters chromatiques garantis.")
        elif options.shiny_chance_percent == 0:
            status = self.text("0 % : aucun starter chromatique.")
        elif rolls_starter_shiny(options, "starter") or not (xd or options.seeded_shinies):
            rate = QLocale(self.language).toString(options.shiny_chance_percent, 'f', 4).rstrip('0').rstrip('.,')
            status = self.text("{rate} % : statut chromatique tiré en jeu.", rate=rate)
        else:
            status = self.text("Statuts chromatiques fixés par la seed.")
        return status

    def preview_species_name(self, row, *, include_form=True):
        name = display_species_name(row.get("national_dex"), self.language, row.get("name_" + self.language))
        if include_form and 'deoxys_form' in row:
            from .deoxys import form_label
            name += ' · ' + form_label(row['deoxys_form'], self.language)
        return name

    def preview_row_name(self, row, *, rich=False):
        name = self.preview_species_name(row)
        if name == "?":
            return name
        if row.get("shiny"):
            name = shiny_name_html(name, 14) if rich else name + " ★"
        if "level" in row:
            name = self.text("{name} · Niv. {level}", name=name, level=row["level"])
        return name

    def render_encounters(self):
        if self.preview_tabs.currentIndex() in (self.family_tab, self.bonus_event_tab):
            self.encounter_detail_hint.hide()
            self.preview_count.clear()
            return
        tree = self.encounters_tree
        tree.clear()
        result = self.preview_rows()
        field = "gifts" if self.preview_tabs.currentIndex() == 2 else "shadows"
        tree.set_context_column(self.text("Conditions d’obtention") if field == "gifts" else None)
        tree.setHeaderLabels([self.text("Pokémon d’origine"), *([self.text("Conditions d’obtention")] if field == "gifts" else []), self.text("Avec cette seed")])
        result_column = tree.result_column
        rows = result.get(field, [])
        if field == "gifts":
            rows = order_purification_gifts(rows)
        detail_available = self.preview_tabs.currentIndex() != 0 and any(row.get("details") for row in rows)
        rolling = (self.preview_tabs.currentIndex() != 0 and self.preview_thread is not None
                   and self.preview_result is None and self.preview_key is not None
                   and not self.preview_cancel_event.is_set())
        self.encounter_detail_hint.setVisible(detail_available or rolling)
        self.encounter_detail_hint.setText(self.text("Calcul en cours…" if rolling else
                                                    "Cliquez sur une ligne pour ouvrir sa fiche."))
        for row in rows:
            original = self.preview_species_name(row.get("original", {}))
            if field == "shadows":
                original = self.text("{number} · {name}", number=f"{colosseum_shadow_number(row['shadow_id']):02d}", name=original)
            condition = colosseum_gift_condition(row, self.text) if field == "gifts" else ""
            name = self.preview_row_name(row)
            item = QTreeWidgetItem(tree, [original, condition, name] if field == "gifts" else [original, name])
            for column in range(tree.columnCount()):
                item.setTextAlignment(column, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            if row.get("shiny"):
                item.setData(result_column, RICH_NAME_ROLE, self.preview_row_name(row, rich=True))
            item.setToolTip(0, original)
            item.setToolTip(result_column, name)
            if condition:
                item.setToolTip(1, condition)
            words = [original, condition, name, str(row.get("national_dex", "")), str(row.get("shadow_id", ""))]
            for record in (row, row.get("original", {})):
                words.extend(record.get("name_" + lang) or names.get(record.get("national_dex"), "")
                             for lang, names in SPECIES_NAMES.items())
            item.setData(0, Qt.ItemDataRole.UserRole, search_key(" ".join(words)))
            item.setData(0, Qt.ItemDataRole.UserRole + 2, row)
            item.setIcon(result_column, self.preview_portrait(row))
            item.setSizeHint(0, QSize(0, 46))
        tree.schedule_row_layout()
        self.filter_encounters()

    def filter_encounters(self):
        query = search_key(self.preview_search.text().strip())
        for i in range(self.encounters_tree.topLevelItemCount()):
            item = self.encounters_tree.topLevelItem(i)
            item.setHidden(query not in item.data(0, Qt.ItemDataRole.UserRole))
        self.update_preview_count()
        self.rule_visibility_timer.start(0)

    def update_preview_count(self):
        if self.preview_tabs.currentIndex() not in (1, 2):
            self.preview_count.clear()
            return
        self.preview_count.setText(self.encounters_tree.visible_count(self.text))

    def invalidate_preview(self):
        cache_source_key = self.source.text().strip()
        if cache_source_key != self._cache_source_key:
            self.preview_cache.invalidate()
            self._cache_source_key = cache_source_key
        self.render_shiny_status()
        if self.preview_key is not None and self.preview_key != self.preview_configuration():
            if self.detail_window is not None:
                self.detail_window.close()
                self.detail_window = None
            self.preview_cancel_event.set()
            self.preview_key = self.preview_result = self.preview_plan = None
            self._preview_action = "Actualiser l’aperçu"
            self._preview_message = "Seed ou réglages modifiés. Actualisez l’aperçu."
        self.render_preview()

    @Slot()
    def start_preview(self):
        if self.busy or self.home.updating:
            return
        if hasattr(self, 'known_preview') and self.known_preview.request_full():
            return
        if self.preview_thread is not None:
            return
        # Include file identity changes, and never recompute an already current result.
        self.invalidate_preview()
        if self.preview_result is not None:
            return
        operation_snapshot(self, "preview")
        try:
            if not self.source.text().strip():
                raise UserError("Choisissez la ROM d’origine pour calculer l’aperçu.")
            validate_seed(self.seed.text())
            options = validate_options(self.current_options())
            source = Path(self.source.text().strip())
            if not source.is_file() or source.suffix.lower() not in SUFFIXES:
                raise UserError("Sélectionnez un fichier ISO, GCM ou RVZ existant.")
        except (UserError, OSError) as error:
            remember_failure(self, error, False)
            self.preview_failed(error, False)
            return
        self.preview_cancel_event = threading.Event()
        self.preview_key = self.preview_running_key = self.preview_configuration()
        self.preview_result = self.preview_plan = None
        self._preview_message = "Le tirage s’affichera à la fin du calcul…"
        self.roulette_faces.clear()
        self.roulette_index = 0
        self.launch_preview(dict(source=source, seed=self.seed.text(), options=options,
                                 dolphin_tool=None, cancel=self.preview_cancel_event, cache=self.preview_cache),
                            owner=self, succeeded=self.preview_succeeded, failed=self.preview_failed,
                            roulette=self.load_roulette_faces)
        self.render_preview()

    def launch_preview(self, arguments, *, owner, succeeded, failed, roulette, progress=None, task=None):
        """Both workspaces use the same responsive preview thread and lifetime."""
        support_owner = getattr(owner, "workspace", owner)
        support_snapshot = operation_snapshot(support_owner, "preview", arguments)
        support_key = request_key(support_owner)
        self._support_preview_context = support_owner, support_snapshot, support_key
        self.preview_owner = owner
        self.preview_thread = QThread(self)
        self.preview_worker = PreviewWorker(arguments, task)
        self.preview_worker.moveToThread(self.preview_thread)
        self.preview_thread.started.connect(self.preview_worker.run)
        self.preview_worker.succeeded.connect(succeeded)
        self.preview_worker.roulette.connect(roulette)
        self.preview_worker.failed.connect(failed)
        self.preview_worker.failed.connect(self.support_preview_failed)
        if progress is not None:
            self.preview_worker.progress.connect(progress)
        self.preview_worker.finished.connect(self.preview_thread.quit)
        self.preview_worker.finished.connect(self.preview_worker.deleteLater)
        self.preview_thread.finished.connect(self.preview_finished)
        self.preview_thread.start()

    @Slot(object, bool)
    def support_preview_failed(self, error, cancelled):
        owner, snapshot, key = self._support_preview_context
        remember_failure(owner, error, cancelled, snapshot=snapshot, expected_key=key)

    @Slot(dict, object)
    def preview_succeeded(self, result, prepared):
        if self.preview_key != self.preview_running_key or self.preview_key != self.preview_configuration() or self.preview_cancel_event.is_set():
            self.invalidate_preview()
            return
        self.preview_result = result
        self.preview_plan = prepared
        remember_verified_disc(self, result)
        self._preview_message = "Aperçu pour une nouvelle partie. Aucune ROM n’a été créée."
        if result.get("shiny_policy") == "always":
            self._preview_message = "Chromatiques garantis pour une nouvelle partie."
        elif result.get("shiny_policy") == "in-game":
            self._preview_message = "Espèces fixées. Le statut chromatique sera tiré en jeu."
        elif result.get("shiny_policy") == "seeded" and not self.current_options().roll_starter_shiny_in_game:
            self._preview_message = "Espèces et statuts fixés pour une nouvelle partie."
        self.render_preview()

    @Slot(object, bool)
    def preview_failed(self, error, cancelled):
        if self.preview_thread is not None and self.preview_key != self.preview_running_key:
            return
        self.preview_key = self.preview_result = self.preview_plan = None
        self._preview_action = "Réessayer"
        if cancelled:
            self._preview_message = "Aperçu annulé."
        else:
            message = str(error) if isinstance(error, Exception) else error
            if isinstance(error, FormatError) and not is_translatable(message):
                message = "Impossible de calculer l’aperçu. Vérifiez la ROM et les réglages, puis réessayez."
            self._preview_message = Message("Aperçu indisponible : {error}", error=Message(message))
        self.render_preview()

    @Slot()
    def preview_finished(self):
        thread = self.preview_thread
        if thread is None:
            return
        # Qt can still be cleaning up the thread after emitting finished.
        if not thread.wait(0):
            QTimer.singleShot(10, self, self.preview_finished)
            return
        thread.deleteLater()
        self.preview_thread = self.preview_worker = None
        owner = self.preview_owner
        self.preview_owner = None
        if isinstance(owner, KnownPreview):
            owner.finished_preview()
            self.update_preview_controls()
            self.xd.render_preview()
            self.schedule_known_previews()
            if self.close_after_cancel:
                self.close()
            return
        if owner is self.xd:
            self.xd.finished_preview()
            self.update_preview_controls()
            if self.close_after_cancel:
                self.close()
            return
        self.preview_running_key = None
        if self._preview_message == "Annulation de l’aperçu…":
            self._preview_message = "Aperçu annulé."
        self.render_preview()
        if self.close_after_cancel:
            self.close()

    @Slot()
    def cancel_preview(self):
        owner = getattr(self, 'preview_owner', None)
        if isinstance(owner, KnownPreview):
            owner.cancel_preview()
            return
        if getattr(self, 'preview_owner', None) is self.xd:
            self.xd.cancel_preview()
            return
        self.preview_cancel_event.set()
        self.preview_key = self.preview_result = self.preview_plan = None
        self._preview_action = "Réessayer"
        self._preview_message = "Annulation de l’aperçu…" if self.preview_thread is not None else "Aperçu annulé."
        self.render_preview()

    def import_profile(self, path: Path):
        if self.busy:
            return
        if self.game_views.currentWidget() is self.xd:
            self.xd.import_configuration(path)
            return
        try:
            profile = load_profile(path)
        except (UserError, OSError) as error:
            message = self.error_message(error)
            self.set_status("Import impossible : {error}", error=message if isinstance(message, Message) else Message(message))
            return
        # Validate the whole file before changing any control or the seed.
        self.set_options(profile.options)
        self.seed.setText(profile.seed)
        self.creation_report = None
        self.schedule_report_rom_check()
        if profile.engine_migration:
            self.set_status(ENGINE_MIGRATION)
        else:
            self.set_status("Profil chargé : {name}.", name=path.name)

    def import_creation_report(self, path: Path):
        if self.busy:
            return
        if self.game_views.currentWidget() is self.xd:
            self.xd.import_configuration(path, report=True)
            return
        try:
            report = load_creation_report(path)
        except (UserError, OSError) as error:
            message = self.error_message(error)
            self.set_status("Import impossible : {error}", error=message if isinstance(message, Message) else Message(message))
            return
        self.set_options(report.profile.options)
        self.seed.setText(report.profile.seed)
        self.creation_report = report
        self.schedule_report_rom_check()
        self.set_status(ENGINE_MIGRATION if report.profile.engine_migration else
                        "Seed et réglages repris depuis le rapport.")

    def choose_creation_report(self):
        if self.home.updating:
            return
        path, _ = QFileDialog.getOpenFileName(self, self.text("Reprendre depuis un rapport…"), "",
                                             self.text("Rapport de création (*.iso.json *.gcm.json *.rvz.json);;Fichiers JSON (*.json)"))
        if path:
            self.import_creation_report(Path(path))

    def schedule_report_rom_check(self, *, owner=None):
        owner = owner or self
        owner.report_rom_timer.stop()
        if owner.report_check is not None:
            owner.report_check.cancel.set()
        if owner.creation_report is None:
            owner.report_rom_message = ""
        elif not owner.source.text().strip():
            owner.report_rom_message = "Sélectionnez la ROM d’origine pour la comparer au rapport."
        else:
            owner.report_rom_message = "Comparaison de la ROM avec le rapport…"
            owner.report_rom_timer.start(250)
        self.render_report_rom_status(owner=owner)

    def render_report_rom_status(self, *, owner=None):
        owner = owner or self
        owner.report_rom_status.setText(self.text(owner.report_rom_message))
        owner.report_rom_status.setVisible(bool(owner.report_rom_message))

    @Slot()
    def check_report_rom(self, *, owner=None):
        owner = owner or self
        if (owner.report_check is not None or owner.creation_report is None or self.close_after_cancel
                or getattr(self, "_support_modal_open", False)):
            return
        owner.report_check = ReportRomCheck(self, owner.creation_report, Path(owner.source.text().strip()),
                                            None, self.preview_cache)
        owner.report_check.finished.connect(lambda: self.report_rom_checked(owner=owner),
                                            Qt.ConnectionType.QueuedConnection)
        owner.report_check.start()

    @Slot()
    def report_rom_checked(self, *, owner=None):
        owner = owner or self
        check = owner.report_check
        if check is None:
            return
        if not check.wait(0):
            QTimer.singleShot(10, self, lambda: self.report_rom_checked(owner=owner))
            return
        owner.report_check = None
        check.deleteLater()
        if self.close_after_cancel:
            self.close()
        elif check.cancel.is_set():
            if not owner.report_rom_timer.isActive() and owner.creation_report is not None and owner.source.text().strip():
                owner.report_rom_timer.start(0)
        else:
            owner.report_rom_message = check.message
            self.render_report_rom_status(owner=owner)

    def export_profile(self, path: Path):
        if self.busy:
            return
        if self.game_views.currentWidget() is self.xd:
            self.xd.export_configuration(path)
            return
        try:
            save_profile(path, self.seed.text(), self.current_options())
        except (UserError, OSError) as error:
            message = self.error_message(error)
            self.set_status("Export impossible : {error}", error=message if isinstance(message, Message) else Message(message))
            return
        self.set_status("Profil enregistré : {path}.", path=path)

    def choose_profile(self):
        if self.home.updating:
            return
        path, _ = QFileDialog.getOpenFileName(self, self.text("Importer un profil"), "", self.profile_filter())
        if path:
            self.import_profile(Path(path))

    def choose_profile_destination(self):
        if self.home.updating:
            return
        game = "xd" if self.game_views.currentWidget() is self.xd else "colosseum"
        path, _ = QFileDialog.getSaveFileName(self, self.text("Exporter le profil"), f"{game}-profile.json",
                                             self.profile_filter(), options=QFileDialog.Option.DontConfirmOverwrite)
        if path:
            self.export_profile(Path(path))

    def profile_filter(self):
        return self.text("Profil XD (*.json)" if self.game_views.currentWidget() is self.xd else "Profil Colosseum (*.json)")

    def choose_source(self):
        path, _ = QFileDialog.getOpenFileName(self, self.text("Choisir la ROM d’origine"), self.source.text(), self.text("ROM GameCube (*.iso *.gcm *.rvz)"))
        if path:
            self.source.setText(path)
            self.suggest_destination()

    def match_source_format(self):
        extension = Path(self.source.text().strip()).suffix.lower()
        if extension in SUFFIXES:
            self.format.setCurrentText(extension[1:].upper())

    def suggest_destination(self):
        if self.source.text().strip() and not self.destination.text().strip():
            source = Path(self.source.text().strip())
            self.destination.setText(str(source.with_name("colosseum-randomized." + self.format.currentText().lower())))

    def format_changed(self, value):
        if self.destination.text():
            self.destination.setText(str(Path(self.destination.text()).with_suffix("." + value.lower())))

    def sync_format(self):
        extension = Path(self.destination.text()).suffix.lower()
        if extension in SUFFIXES:
            self.format.setCurrentText(extension[1:].upper())

    def choose_destination(self):
        extension = self.format.currentText().lower()
        path, _ = QFileDialog.getSaveFileName(self, self.text("Choisir où enregistrer la ROM"), self.destination.text(),
                                             self.text("Image {format} (*.{extension})", format=extension.upper(), extension=extension),
                                             options=QFileDialog.Option.DontConfirmOverwrite)
        if path:
            self.destination.setText(path if Path(path).suffix else path + "." + extension)
            self.sync_format()

    def dragEnterEvent(self, event):
        if self.home.updating:
            event.ignore()
            return
        urls = event.mimeData().urls()
        if (self.game_views.currentWidget() in (self.colosseum, self.xd) and not self.busy and len(urls) == 1
                and urls[0].isLocalFile() and Path(urls[0].toLocalFile()).suffix.lower() in SUFFIXES):
            event.acceptProposedAction()

    def dropEvent(self, event):
        if self.home.updating:
            event.ignore()
            return
        path = event.mimeData().urls()[0].toLocalFile()
        if self.game_views.currentWidget() is self.xd:
            self.xd.source.setText(path)
        else:
            self.source.setText(path)
            self.suggest_destination()
        event.acceptProposedAction()

    @Slot()
    def start(self):
        if self.busy or self.home.updating or self.preview_thread is not None:
            return
        operation_snapshot(self, "creation")
        self.creation_log.reset()
        self.sync_format()
        self.invalidate_preview()
        source_text, dest_text = self.source.text().strip(), self.destination.text().strip()
        try:
            if not source_text or (not dest_text and not self.play_folder.enabled.isChecked()):
                raise UserError("Choisissez la ROM d’origine et l’emplacement de la nouvelle ROM.")
            request = None
            if self.play_folder.enabled.isChecked():
                source = Path(source_text).expanduser().resolve()
                request = self.play_folder.request(source, "." + self.format.currentText().lower(), self.seed.text())
                destination = request.folder / "Game" / ("game." + self.format.currentText().lower())
            else:
                source, destination, _ = validate_paths(Path(source_text), Path(dest_text), self.seed.text())
            options = validate_options(self.current_options())
        except (UserError, OSError) as error:
            remember_failure(self, error, False)
            self.show_error(error, False)
            return
        self.busy = True
        self.step = 2
        self.refresh_navigation()
        self.progress_bar.show()
        self.creation_log.begin()
        self.cancel_button.show()
        self.settings.setEnabled(False)
        self.create_button.setEnabled(False)
        self.cancel_button.setEnabled(True)
        self.open_folder.hide()
        self.open_report.hide()
        self.open_journal.hide()
        self.status.setStyleSheet("")
        self.progress_bar.setValue(0)
        self.set_status("Lecture de la ROM d’origine…")
        arguments = dict(source=source, destination=destination, seed=self.seed.text(),
                         options=options,
                         dolphin_tool=None, prepared_patches=self.preview_plan)
        arguments["journal_language"] = self.language
        if request is not None:
            arguments["request"] = request
        self.start_worker(arguments, self.on_progress, self.succeeded, self.show_error,
                          task=create_game_folder if request is not None else None)

    def start_worker(self, arguments, on_progress, on_success, on_error, *, task=None, failure_message=None):
        support_owner = self.xd if "xd_options" in arguments else self
        support_snapshot = operation_snapshot(support_owner, "creation", arguments)
        support_key = request_key(support_owner)
        self._support_creation_context = support_owner, support_snapshot, support_key
        self.cancel_event = threading.Event()
        self.busy = True
        self.thread = QThread(self)
        self.worker = Worker(dict(arguments, cancel=self.cancel_event), task, failure_message)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.progress.connect(on_progress)
        self.worker.succeeded.connect(on_success)
        self.worker.failed.connect(on_error)
        self.worker.failed.connect(self.support_creation_failed)
        self.worker.finished.connect(self.thread.quit)
        self.worker.finished.connect(self.worker.deleteLater)
        self.thread.finished.connect(self.finished)
        self.thread.start()

    @Slot(object, bool)
    def support_creation_failed(self, error, cancelled):
        owner, snapshot, key = self._support_creation_context
        remember_failure(owner, error, cancelled, snapshot=snapshot, expected_key=key)

    @Slot(int, object)
    def on_progress(self, percent, message):
        self.progress_bar.setValue(percent)
        self.set_status(message)
        self.append_log(message)

    @Slot(dict)
    def succeeded(self, report):
        self.result = report
        remember_verified_disc(self, report)
        if report.get("play_folder"):
            from .run_library import remember_run
            remember_run(self, Path(report["play_folder"]) / "game.json")
        self.set_status("ROM créée et vérifiée.\n{path}", path=report["output"])
        self.progress_bar.setValue(100)
        self.open_folder.show()
        self.open_report.show()
        self.open_journal.setVisible(bool(report.get("journal")))
        self.open_launcher.setVisible(bool(report.get("play_folder")))

    @Slot(object, bool)
    def show_error(self, message, cancelled):
        dark = self.palette().color(QPalette.ColorRole.Window).lightness() < 128
        color = "#ff9b9b" if dark else "#a12424"
        self.status.setStyleSheet("" if cancelled else f"color: {color};")
        message = self.error_message(message) if isinstance(message, Exception) else message
        self.set_status(message)
        if self.creation_log.started and self.busy:
            self.append_log(message)

    @Slot()
    def finished(self):
        thread = self.thread
        if thread is None:
            return
        if not thread.wait(0):
            QTimer.singleShot(10, self, self.finished)
            return
        thread.deleteLater()
        self.busy = False
        self.worker = None
        self.thread = None
        if self.game_views.currentWidget() is self.xd:
            self.xd.finished()
        else:
            self.settings.setEnabled(True)
            self.create_button.setEnabled(True)
            self.cancel_button.setEnabled(False)
            self.refresh_navigation()
        if self.close_after_cancel:
            self.close()

    def cancel(self):
        self.cancel_event.set()
        if self.game_views.currentWidget() is self.xd:
            self.xd.cancelling()
        else:
            self.cancel_button.setEnabled(False)
            self.set_status("Annulation…")

    def open_result(self, report):
        result = self.xd.result if self.game_views.currentWidget() is self.xd else self.result
        if result:
            path = Path(result["output"])
            path = path.with_suffix(path.suffix + ".json") if report else Path(result["play_folder"]) if result.get("play_folder") else path.parent
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def choose_play_folder(self):
        path, _ = QFileDialog.getOpenFileName(self, self.text("Ouvrir une partie…"), "", "Orre game (game.json)")
        if path:
            self.open_play_folder(Path(path))

    def open_result_launcher(self):
        result = self.xd.result if self.game_views.currentWidget() is self.xd else self.result
        if result and result.get("play_folder"):
            self.open_play_folder(Path(result["play_folder"]) / "game.json")

    def open_play_folder(self, path):
        from .play_folders import launcher_command
        try:
            command, working = launcher_command(path)
            process = subprocess.Popen(command, cwd=working, stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                creationflags=0x08000000 if sys.platform == "win32" else 0)
        except (UserError, OSError, ValueError) as error:
            self.show_error(error, False)
            return
        if not hasattr(self, "play_processes"):
            self.play_processes = []
            self.play_poll = QTimer(self)
            self.play_poll.setInterval(500)
            self.play_poll.timeout.connect(self.poll_launchers)
        self.play_processes.append(process)
        from .run_library import remember_run
        remember_run(self, path, opened=True)
        self.music.stop()
        self.play_poll.start()

    def poll_launchers(self):
        self.play_processes = [process for process in self.play_processes if process.poll() is None]
        if not self.play_processes:
            self.play_poll.stop()
            self.refresh_music_scene()

    def show_journal(self):
        result = self.xd.result if self.game_views.currentWidget() is self.xd else self.result
        if result and result.get("journal"):
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(result["journal"])))

    def show_starter_detail(self, key):
        rows = self.preview_rows().get("starters", [])
        row = next((row for row in rows if row["key"] == key), None)
        if row:
            self.show_pokemon_detail(row)

    def show_encounter_detail(self, item):
        if item is not None and not item.isHidden():
            row = item.data(0, Qt.ItemDataRole.UserRole + 2)
            if row:
                self.show_pokemon_detail(row)

    def show_pokemon_detail(self, row):
        if not row.get("details"):
            return
        if self.detail_window is not None:
            self.detail_window.close()
        xd = self.game_views.currentWidget() is self.xd
        dialog = PokemonSheet(self, row, self.preview_species_name(row, include_form=False), self.preview_portrait(row, xd=xd),
                              self.language, xd=xd)
        dialog.finished.connect(lambda _result: setattr(self, "detail_window", None))
        self.detail_window = dialog
        dialog.show()

    def closeEvent(self, event):
        launcher_update = getattr(self, "launcher_update_dialog", None)
        if launcher_update is not None and launcher_update.thread is not None:
            launcher_update.close_parent_after_cancel = True
            launcher_update.close()
            event.ignore()
            return
        pack_dialog = getattr(self, "pack_dialog", None)
        if pack_dialog is not None and pack_dialog.thread is not None:
            pack_dialog.close_parent_after_cancel = True
            pack_dialog.close()
            event.ignore()
            return
        if self.home.updating and self.home.installer.state != "ready":
            event.ignore()
            return
        if hasattr(self, 'known_preview'):
            self.known_preview.timer.stop()
            self.xd.known_preview.timer.stop()
        self.update_checker.close()
        self.home.installer.close()
        self.report_rom_timer.stop()
        self.xd.report_rom_timer.stop()
        if self.report_check is not None:
            self.report_check.cancel.set()
        if self.xd.report_check is not None:
            self.xd.report_check.cancel.set()
        if self.busy:
            self.close_after_cancel = True
            self.cancel()
            event.ignore()
        elif self.preview_thread is not None:
            self.close_after_cancel = True
            self.cancel_preview()
            event.ignore()
        elif self.report_check is not None or self.xd.report_check is not None:
            self.close_after_cancel = True
            event.ignore()
        else:
            self.preview_cache.close()
            self.preview_plan = None
            if self.detail_window is not None:
                self.detail_window.close()
            self.audio.close()
            self.music.stop()
            if self._qt_translator is not None:
                QApplication.instance().removeTranslator(self._qt_translator)
            event.accept()


def main() -> int:
    if sys.argv[1:2] == ["--diagnostics"]:
        from .diagnostics import main as diagnostics_main
        return diagnostics_main(sys.argv[2:])
    if sys.argv[1:2] == ["--play-folder"] and len(sys.argv) == 3:
        from .ui_play import main as play_main
        return play_main(Path(sys.argv[2]))
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)
    icon = application_icon()
    if icon:
        app.setWindowIcon(QIcon(str(icon)))
    if sys.platform == "win32":
        app.setFont(QFont("Segoe UI", 10))
    window = MainWindow(start_on_home=True)
    if sys.argv[1:2] == ["--update-result"] and len(sys.argv) == 3:
        from .update_apply import read_update_result
        result = read_update_result(sys.argv[2])
        if result is not None:
            window.home.show_update_result(result)
    window.show()
    return app.exec()
