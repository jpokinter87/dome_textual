"""
Interface principale de l'application.
VERSION MODIFIÉE avec support de l'azimut monture et synchronisation
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Tuple

from textual.app import App, ComposeResult
from textual.containers import Horizontal, Container
from textual.widgets import Static, Input, Button, Header, Footer, Log

from core.catalogue import GestionnaireCatalogue
from core.hardware_detector import HardwareDetector
from core.moteur import MoteurCoupole
from core.observatoire.calculations import AstronomicalCalculations
from core.tracking.tracker import TrackingSession
from core.tracking_logger import TrackingLogger
from core.ui.modals import ConfigScreen, ConfirmStopScreen, StopConfirmed
from core.ui.styles import CSS

try:
    from core.encoder_singleton import EncoderSingleton
except ImportError:
    EncoderSingleton = None


# === Simulations ===
class MoteurSimule:
    def __init__(self):
        self.steps_per_dome_revolution = 2230
        self.position_deg = 0.0
        self.direction = 1

    def definir_direction(self, direction: int):
        self.direction = direction

    def faire_un_pas(self, delay: float = 0.0):
        deg_per_step = 360.0 / self.steps_per_dome_revolution
        self.position_deg = (self.position_deg + self.direction * deg_per_step) % 360

    def nettoyer(self):
        pass


class EncodeurSimule:
    def __init__(self, moteur: MoteurSimule):
        self.moteur = moteur

    def get_position(self) -> float:
        return self.moteur.position_deg


# === Logger double ===
class DualLogger:
    def __init__(self, base_dir="logs"):
        Path(base_dir).mkdir(exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.log_file = Path(base_dir) / f"textual_{ts}.log"
        self.f = open(self.log_file, "a", encoding="utf-8")

    def write(self, msg: str):
        self.f.write(msg + "\n")
        self.f.flush()
        return msg

    def close(self):
        try:
            self.f.close()
        except Exception:
            pass


# === Utilitaires config ===
def load_site_config() -> Tuple[float, float, int, str, bool, float, float]:
    """Charge la configuration depuis data/config.json."""
    cfg_path = Path("data") / "config.json"
    with open(cfg_path, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    lat = cfg["site"]["latitude"]
    lon = cfg["site"]["longitude"]
    tz = cfg["site"].get("tz_offset", 0)
    mode = cfg["site"].get("encoder_mode", "relative").lower()
    sim = cfg["site"].get("simulation", False)
    deport = cfg["site"].get("deport_tube", 0.40)
    rayon = cfg["site"].get("rayon_coupole", 1.20)
    return lat, lon, tz, mode, sim, deport, rayon


class DriftApp(App):
    CSS = CSS

    def __init__(self):
        super().__init__()

        # Détection matériel
        self.is_production, self.hardware_info = HardwareDetector.detect_hardware()

        # Configuration
        self.lat, self.lon, self.tz, self.encoder_mode, sim_cfg, self.deport, self.rayon = load_site_config()
        self.simulation = not self.is_production or sim_cfg

        # Composants (initialiser dual_logger AVANT on_mount)
        self.logger = TrackingLogger()
        self.dual_logger = DualLogger()  # IMPORTANT : doit être avant on_mount

        self.moteur = None
        self.encoder = None
        self.calc = None
        self.tracking_session = None

        # Paramètres
        self.seuil = 0.5
        self.intervalle = 300

        # Timers
        self._status_timer = None
        self._corr_timer = None

    def compose(self) -> ComposeResult:
        yield Header()
        yield Static(self._get_hardware_status(), id="hardware_info")

        yield Container(
            Static("Objet:", id="prompt"),  # ⬅️ id d’origine requis par le CSS
            Input(placeholder="Ex: M13, Vega, Jupiter", id="input_obj"),
            id="input_container"
        )

        yield Horizontal(
            Static("Azimut monture (optionnel):", id="prompt_azimut"),
            Input(placeholder="Ex: 317.0 (laisser vide = calculé auto)", id="input_azimut"),
            id="row_azimut",
        )

        # # Container pour les champs de saisie
        # yield Container(
        #     Static("Objet:", id="prompt_obj"),
        #     Input(placeholder="Ex: M13, Vega, Jupiter", id="input_obj"),
        #     # NOUVEAU: Champ pour l'azimut monture
        #     Static("Azimut monture (optionnel):", id="prompt_azimut"),
        #     Input(placeholder="Ex: 317.0 (laisser vide = calculé auto)", id="input_azimut"),
        #     id="input_container"
        # )
        
        # Boutons avec nouveau bouton recalibrer
        yield Horizontal(
            Button("▶ Démarrer", id="btn_start", variant="success"),
            Button("⏹ Arrêter", id="btn_stop", variant="error"),
            Button("⚙ Config", id="btn_config", variant="primary"),
            Button("🔧 Recalibrer", id="btn_recalibrate", variant="warning"),  # NOUVEAU
            id="button_row"
        )
        
        yield Static("", id="status")
        yield Static("", id="parallax_info")
        yield Static("", id="sync_info")  # NOUVEAU: Info de synchronisation
        yield Log(id="log")
        yield Footer()

    def on_mount(self) -> None:
        """Initialisation au démarrage."""
        # Maintenant dual_logger existe déjà, pas d'erreur
        mode = "PRODUCTION" if self.is_production else "SIMULATION"
        self._append_log(f"=== MODE {mode} ===")
        if self.is_production:
            self._append_log(f"RPi: {self.hardware_info.get('rpi_model', 'Inconnu')}")
            self._append_log(f"GPIO: ✓ | Encodeur: {'✓' if self.hardware_info['encoder'] else '✗'}")
        else:
            self._append_log(f"Plateforme: {self.hardware_info['system']}/{self.hardware_info['machine']}")
        self._append_log("")
        
        # Message d'information sur la nouvelle fonctionnalité
        self._append_log("ℹ️ NOUVEAU: Vous pouvez entrer l'azimut réel de la monture")
        self._append_log("  pour une synchronisation précise au démarrage")
        self._append_log("")

        # Initialiser les composants
        self._initialize_hardware()

    def _get_hardware_status(self) -> str:
        """Génère le résumé du statut matériel."""
        if self.is_production:
            enc_status = "Enc:✓" if self.hardware_info['encoder'] else "Enc:✗"
            return f"🤖 PRODUCTION | RPi:✓ GPIO:✓ {enc_status}"
        else:
            return f"💻 SIMULATION | {self.hardware_info['machine']}"

    def _initialize_hardware(self):
        """Initialise le matériel (moteur, encodeur, calculs)."""
        # Calculs astronomiques
        self.calc = AstronomicalCalculations(
            latitude=self.lat,
            longitude=self.lon,
            tz_offset=self.tz,
            deport_tube=self.deport,
            rayon_coupole=self.rayon
        )

        # Moteur et encodeur
        if self.simulation:
            self.moteur = MoteurSimule()
            self.encoder = EncodeurSimule(self.moteur)
            self._append_log("[SIM] Mode simulation activé")
        else:
            self.moteur = MoteurCoupole()
            if self.hardware_info['encoder']:
                try:
                    self.encoder = EncoderSingleton.get_instance()
                    self._append_log("[PROD] Encodeur initialisé")
                except Exception as e:
                    self.encoder = None
                    self._append_log(f"⚠️ Encodeur échec: {e}")
            else:
                self.encoder = None
                self._append_log("[PROD] Mode logiciel")

    async def on_input_submitted(self, event: Input.Submitted) -> None:
        """Validation de l'objet avec la touche Entrée."""
        if event.input.id == "input_obj":
            objet = event.input.value.strip()
            if objet:
                g = GestionnaireCatalogue()
                obj = g.rechercher(objet)
                if obj:
                    self._append_log(
                        f"✓ Objet '{objet}' trouvé "
                        f"(RA={obj['ra_deg']:.2f}° DEC={obj['dec_deg']:.2f}°)"
                    )
                    self._append_log(f"  → Cliquez sur '▶ Démarrer' pour lancer le suivi")
                else:
                    self._append_log(f"✗ Objet '{objet}' introuvable dans le catalogue")
            else:
                self._append_log("⚠️ Veuillez entrer le nom d'un objet")
        
        # NOUVEAU: Validation de l'azimut
        elif event.input.id == "input_azimut":
            azimut_str = event.input.value.strip()
            if azimut_str:
                try:
                    azimut = float(azimut_str)
                    if 0 <= azimut < 360:
                        self._append_log(f"✓ Azimut monture: {azimut:.1f}°")
                    else:
                        self._append_log("✗ Azimut doit être entre 0° et 360°")
                except ValueError:
                    self._append_log("✗ Azimut invalide (entrez un nombre)")

    async def on_button_pressed(self, event: Button.Pressed) -> None:
        """Gestion des clics sur les boutons."""
        if event.button.id == "btn_start":
            await self._handle_start()
        elif event.button.id == "btn_stop":
            await self._handle_stop()
        elif event.button.id == "btn_config":
            self._handle_config()
        elif event.button.id == "btn_recalibrate":  # NOUVEAU
            await self._handle_recalibrate()

    async def _handle_start(self):
        """Démarrage du suivi avec support de l'azimut monture."""
        if self.tracking_session and self.tracking_session.running:
            self._append_log("⚠️ Suivi déjà en cours.")
            return

        objet = self.query_one("#input_obj", Input).value.strip()
        if not objet:
            self._append_log("⚠️ Entrez un objet.")
            return
        
        # NOUVEAU: Récupérer l'azimut monture si fourni
        azimut_str = self.query_one("#input_azimut", Input).value.strip()
        azimut_monture = None
        
        if azimut_str:
            try:
                azimut_monture = float(azimut_str)
                if not (0 <= azimut_monture < 360):
                    self._append_log("⚠️ Azimut doit être entre 0° et 360°")
                    return
                self._append_log(f"📐 Utilisation azimut monture: {azimut_monture:.1f}°")
            except ValueError:
                self._append_log("⚠️ Azimut invalide, utilisation du mode auto")
                azimut_monture = None
        else:
            self._append_log("🤖 Mode automatique (azimut calculé)")

        # Créer session de suivi
        self.tracking_session = TrackingSession(
            moteur=self.moteur,
            encoder=self.encoder,
            calc=self.calc,
            logger=self.logger,
            encoder_mode=self.encoder_mode,
            seuil=self.seuil,
            intervalle=self.intervalle
        )

        # MODIFIÉ: Démarrer avec l'azimut monture si disponible
        success, msg = self.tracking_session.start(objet, azimut_monture)

        if success:
            mode_str = "SIM" if self.simulation else "PROD"
            self._append_log(f"{'=' * 50}")
            self._append_log(msg)
            self._append_log(f"Mode: {mode_str} | Seuil={self.seuil:.2f}° | Intervalle={self.intervalle}s")
            self._append_log(f"Déport={self.deport * 100:.0f}cm | Rayon={self.rayon * 100:.0f}cm")
            self._append_log(f"{'=' * 50}")

            # Démarrer les timers
            self._status_timer = self.set_interval(1, self._update_status)
            self._corr_timer = self.set_interval(self.intervalle, self._do_correction)
        else:
            self._append_log(f"✗ {msg}")

    async def _handle_recalibrate(self):
        """NOUVEAU: Recalibration de la synchronisation pendant le suivi."""
        if not self.tracking_session or not self.tracking_session.running:
            self._append_log("⚠️ Aucun suivi en cours à recalibrer.")
            return
        
        # Vérifier si la méthode recalibrer existe (nouvelle version du tracker)
        if not hasattr(self.tracking_session, 'recalibrer'):
            self._append_log("⚠️ Recalibration non supportée (mettre à jour tracker.py)")
            return
        
        # Demander le nouvel azimut
        azimut_str = self.query_one("#input_azimut", Input).value.strip()
        
        if not azimut_str:
            self._append_log("⚠️ Entrez l'azimut actuel de la monture pour recalibrer")
            return
        
        try:
            azimut_actuel = float(azimut_str)
            if not (0 <= azimut_actuel < 360):
                self._append_log("⚠️ Azimut doit être entre 0° et 360°")
                return
            
            # Effectuer la recalibration
            self._append_log(f"🔧 Recalibration avec azimut={azimut_actuel:.1f}°...")
            success, msg = self.tracking_session.recalibrer(azimut_actuel)
            
            if success:
                self._append_log(msg)
                self._append_log("✅ Recalibration effectuée avec succès")
            else:
                self._append_log(f"✗ Échec recalibration: {msg}")
                
        except ValueError:
            self._append_log("✗ Azimut invalide")
        except Exception as e:
            self._append_log(f"✗ Erreur recalibration: {str(e)}")

    async def _handle_stop(self):
        """Arrêt du suivi."""
        if not self.tracking_session or not self.tracking_session.running:
            self._append_log("⚠️ Aucun suivi en cours.")
            return

        await self.push_screen(ConfirmStopScreen())

    def _handle_config(self):
        """Ouverture de la fenêtre de configuration."""

        def handle_config(result):
            if result is not None:
                self.seuil, self.intervalle = result
                self._append_log(
                    f"⚙️ Config: Seuil={self.seuil:.2f}° | Intervalle={self.intervalle}s"
                )
                # Mettre à jour la session en cours si elle existe
                if self.tracking_session:
                    self.tracking_session.seuil = self.seuil
                    self.tracking_session.intervalle = self.intervalle

        self.push_screen(ConfigScreen(self.seuil, self.intervalle), handle_config)

    async def on_stop_confirmed(self, _event: StopConfirmed) -> None:
        """Confirmation de l'arrêt du suivi."""
        await self._stop_tracking()
        try:
            self.set_timer(0.01, lambda: self.exit())
        except Exception:
            self.exit()

    async def _stop_tracking(self):
        """Arrête le suivi et nettoie les ressources."""
        self._append_log("⏹ Arrêt du suivi...")

        # Arrêter les timers
        try:
            if self._status_timer:
                self._status_timer.stop()
            if self._corr_timer:
                self._corr_timer.stop()
        except Exception:
            pass
        finally:
            self._status_timer = None
            self._corr_timer = None

        # Arrêter la session
        if self.tracking_session:
            self.tracking_session.stop()

        # Fermer les logs
        try:
            self.dual_logger.close()
        except Exception:
            pass

        # Vider les zones d'affichage
        self.query_one("#status", Static).update("")
        self.query_one("#parallax_info", Static).update("")
        self.query_one("#sync_info", Static).update("")  # NOUVEAU

    def _update_status(self):
        """Mise à jour de l'affichage de statut (appelé chaque seconde)."""
        if not self.tracking_session or not self.tracking_session.running:
            return

        status = self.tracking_session.get_status()

        mode_str = "SIM" if self.simulation else "PROD"
        zenith_marker = " ⚠️ZENITH" if status["obj_alt"] > 85.0 else ""

        # Ligne d'état
        status_text = (
            f"⏳ {status['remaining_seconds']}s [{mode_str}] "
            f"Az={status['obj_az_raw']:.1f}° Alt={status['obj_alt']:.1f}° "
            f"Dome={status['dome_az']:.1f}°{zenith_marker}"
        )

        # Ligne parallaxe
        parallax_text = (
            f"📐 Δ={status['parallax_correction']:+.2f}° | "
            f"{status['obj_az_raw']:.1f}°→{status.get('obj_az_corrected', 0):.1f}°"
        )
        
        # NOUVEAU: Ligne de synchronisation
        sync_text = ""
        if hasattr(self.tracking_session, 'sync_manager'):
            # Version avec sync_manager
            if status.get('encoder_offset') is not None:
                sync_text = f"🔄 Offset enc={status['encoder_offset']:+.1f}°"
            if status.get('azimut_offset') is not None:
                sync_text += f" | Offset az={status['azimut_offset']:+.1f}°"
        else:
            # Ancienne version
            if status.get('encoder_offset', 0) != 0:
                sync_text = f"🔄 Offset={status['encoder_offset']:.1f}°"

        self.query_one("#status", Static).update(status_text)
        self.query_one("#parallax_info", Static).update(parallax_text)
        if sync_text:
            self.query_one("#sync_info", Static).update(sync_text)

    def _do_correction(self):
        """Vérification et correction de la position (appelé périodiquement)."""
        if not self.tracking_session or not self.tracking_session.running:
            return

        correction_applied, log_msg = self.tracking_session.check_and_correct()

        self._append_log(log_msg)

    def _append_log(self, msg: str):
        """Ajoute un message aux logs (fichier + UI)."""
        self.dual_logger.write(msg)
        log_widget = self.query_one("#log", Log)
        try:
            log_widget.auto_scroll = True
        except Exception:
            pass
        log_widget.write(str(msg) + "\n")
