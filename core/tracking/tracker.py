"""
Logique principale du suivi de coupole.
VERSION FINALE avec toutes les protections anti-oscillations et anti-blocage
"""

from datetime import datetime, timedelta
from typing import Optional, Tuple
import logging
from collections import deque

from core.catalogue import GestionnaireCatalogue
from core.observatoire.calculations import AstronomicalCalculations
from core.observatoire.ephemerides import PlanetaryEphemerides
from core.tracking.dome_control import DomePositionTracker
from core.tracking.sync_manager import SyncManager
from core.tracking_logger import TrackingLogger
from core.utils.helpers import shortest_delta_deg, wrap_deg


class TrackingSession:
    """Gère une session de suivi d'objet avec protections avancées contre les défaillances."""

    def __init__(
            self,
            moteur,
            encoder,
            calc: AstronomicalCalculations,
            logger: TrackingLogger,
            encoder_mode: str = "relative",
            seuil: float = 0.5,
            intervalle: int = 300
    ):
        self.moteur = moteur
        self.calc = calc
        self.logger = logger
        self.seuil = seuil
        self.intervalle = intervalle
        
        # Logging Python standard pour debug
        self.python_logger = logging.getLogger(__name__)

        # Gestion position coupole
        self.dome_tracker = DomePositionTracker(encoder, encoder_mode)
        
        # Gestionnaire de synchronisation
        self.sync_manager = SyncManager()
        
        # Données de l'objet suivi
        self.objet = None
        self.ra_deg = None
        self.dec_deg = None
        self.is_planet = False
        
        # Azimut réel du télescope
        self.azimut_telescope_reel = None
        
        # État
        self.running = False
        self.next_correction_time: Optional[datetime] = None
        
        # PROTECTION: Historique et détection d'anomalies
        self.correction_history = deque(maxlen=10)
        self.oscillation_count = 0
        self.last_encoder_reading = None
        self.encoder_spike_count = 0
        self.consecutive_errors = 0
        self.max_consecutive_errors = 5

    def start(self, objet_name: str, azimut_monture: Optional[float] = None) -> Tuple[bool, str]:
        """
        Démarre le suivi d'un objet avec synchronisation initiale.

        Args:
            objet_name: Nom de l'objet à suivre
            azimut_monture: Azimut réel lu sur la monture (optionnel mais recommandé)

        Returns:
            Tuple (success, message)
        """
        # Rechercher l'objet
        g = GestionnaireCatalogue()
        obj = g.rechercher(objet_name)
        if not obj:
            return False, f"Objet '{objet_name}' introuvable"

        self.objet = objet_name
        self.ra_deg = float(obj["ra_deg"])
        self.dec_deg = float(obj["dec_deg"])
        self.is_planet = obj.get("type") == "planet"

        # Calculer position initiale
        now = datetime.now()
        
        # Position théorique de l'objet (sans correction)
        az_objet_calcule, alt_objet = self.calc.calculer_coords_horizontales(
            self.ra_deg, self.dec_deg, now
        )
        
        # Déterminer l'azimut réel du télescope
        if azimut_monture is not None:
            self.azimut_telescope_reel = azimut_monture
            self.python_logger.info(f"Utilisation azimut monture fourni: {azimut_monture:.1f}°")
        else:
            self.azimut_telescope_reel = az_objet_calcule
            self.python_logger.warning(f"⚠️ Azimut monture non fourni, utilisation du calculé: {az_objet_calcule:.1f}°")
        
        # Calculer la correction de parallaxe avec l'azimut RÉEL
        correction_parallaxe = self.calc.calculer_correction_parallaxe(
            self.azimut_telescope_reel, 
            alt_objet
        )
        
        # Position actuelle de l'encodeur (coupole déjà centrée manuellement)
        position_encodeur_actuelle = self.dome_tracker.get_current_azimuth()
        if self.dome_tracker.encoder:
            # Si on a un encodeur, lire sa position brute
            from core.tracking.dome_control import read_encoder_deg
            enc_val = read_encoder_deg(self.dome_tracker.encoder)
            if enc_val is not None:
                position_encodeur_actuelle = enc_val
                self.last_encoder_reading = enc_val
        
        # Synchronisation initiale
        sync_result = self.sync_manager.synchroniser_initial(
            azimut_telescope_reel=self.azimut_telescope_reel,
            position_encodeur_actuelle=position_encodeur_actuelle,
            azimut_objet_calcule=az_objet_calcule,
            altitude_objet=alt_objet,
            correction_parallaxe=correction_parallaxe
        )
        
        # Logger le démarrage
        self.logger.start_tracking(
            objet_name,
            f"{self.ra_deg:.2f}°",
            f"{self.dec_deg:.2f}°"
        )

        # État
        self.running = True
        self.next_correction_time = datetime.now() + timedelta(seconds=self.intervalle)
        
        # Réinitialiser toutes les protections
        self.correction_history.clear()
        self.oscillation_count = 0
        self.encoder_spike_count = 0
        self.consecutive_errors = 0

        # Message de confirmation détaillé
        msg = (
            f"✓ Suivi démarré : {objet_name}\n"
            f"  RA={self.ra_deg:.2f}° DEC={self.dec_deg:.2f}°\n"
            f"  Azimut calculé: {az_objet_calcule:.1f}°\n"
            f"  Azimut monture réel: {self.azimut_telescope_reel:.1f}°\n"
            f"  Altitude: {alt_objet:.1f}°\n"
            f"  Correction parallaxe: {correction_parallaxe:+.2f}°\n"
            f"  Position encodeur: {position_encodeur_actuelle:.1f}°\n"
            f"  Offset encodeur: {sync_result['offset_encodeur']:+.1f}°\n"
            f"  Offset azimut: {sync_result['offset_azimut']:+.1f}°"
        )

        if self.is_planet:
            msg += "\n  ℹ️ Planète : position mise à jour en temps réel"

        # Log détaillé pour debug
        self.python_logger.info("=" * 50)
        self.python_logger.info(msg)
        self.python_logger.info("=" * 50)

        return True, msg

    def stop(self):
        """Arrête le suivi."""
        self.running = False
        if self.moteur:
            try:
                self.moteur.nettoyer()
            except Exception:
                pass

    def update_planet_position(self):
        """
        Met à jour la position d'une planète.
        Utilise les coordonnées de l'observatoire stockées dans self.calc.
        """
        if not self.is_planet:
            return

        pos = PlanetaryEphemerides.get_planet_position(
            self.objet,
            datetime.now(),
            self.calc.latitude,
            self.calc.longitude
        )

        if pos:
            self.ra_deg, self.dec_deg = pos

    def get_status(self) -> dict:
        """
        Retourne l'état actuel du suivi avec les positions synchronisées.

        Returns:
            Dict avec toutes les informations de statut
        """
        if not self.running:
            return {"running": False}

        now = datetime.now()

        # Positions avec la nouvelle méthode de calcul
        az_objet_calcule, obj_alt = self.calc.calculer_coords_horizontales(
            self.ra_deg, self.dec_deg, now
        )
        
        # Calculer la correction de parallaxe en utilisant les offsets
        if self.sync_manager.offset_azimut is not None:
            az_telescope_estime = az_objet_calcule + self.sync_manager.offset_azimut
        else:
            az_telescope_estime = az_objet_calcule
            
        correction_parallaxe = self.calc.calculer_correction_parallaxe(
            az_telescope_estime, obj_alt
        )
        
        # Position cible de la coupole avec synchronisation
        try:
            position_cible, infos_sync = self.sync_manager.calculer_position_cible(
                azimut_objet=az_objet_calcule,
                altitude_objet=obj_alt,
                correction_parallaxe=correction_parallaxe,
                utiliser_offset_azimut=True
            )
        except ValueError:
            position_cible = (az_telescope_estime + correction_parallaxe) % 360

        # Position actuelle coupole
        dome_az = self.dome_tracker.get_current_azimuth()

        # Temps restant
        remaining = 0
        if self.next_correction_time:
            remaining = (self.next_correction_time - now).total_seconds()
            if remaining < 0:
                remaining = 0

        return {
            "running": True,
            "objet": self.objet,
            "is_planet": self.is_planet,
            "obj_az_raw": az_objet_calcule,
            "obj_az_telescope": az_telescope_estime,
            "obj_az_corrected": position_cible,
            "obj_alt": obj_alt,
            "dome_az": dome_az,
            "parallax_correction": correction_parallaxe,
            "remaining_seconds": int(remaining),
            "encoder_offset": self.sync_manager.offset_encodeur,
            "azimut_offset": self.sync_manager.offset_azimut,
            "oscillation_count": self.oscillation_count,
            "spike_count": self.encoder_spike_count,
        }

    def _detect_encoder_spike(self, enc_reading: float) -> bool:
        """
        Détecte les sauts anormaux de l'encodeur.
        
        Returns:
            True si un saut est détecté
        """
        if self.last_encoder_reading is None:
            return False
            
        jump = enc_reading - self.last_encoder_reading
        if jump > 180:
            jump -= 360
        elif jump < -180:
            jump += 360
        
        # Saut suspect si > 5° entre deux lectures
        if abs(jump) > 5.0:
            self.encoder_spike_count += 1
            self.python_logger.warning(
                f"🚨 SAUT ENCODEUR #{self.encoder_spike_count}: "
                f"{self.last_encoder_reading:.1f}° → {enc_reading:.1f}° (Δ={jump:.1f}°)"
            )
            return True
        
        # Reset le compteur si lecture normale
        if self.encoder_spike_count > 0:
            self.encoder_spike_count = max(0, self.encoder_spike_count - 1)
        return False

    def _detect_oscillation(self, delta: float) -> bool:
        """
        Détecte les oscillations dans les corrections.
        
        Returns:
            True si une oscillation est détectée
        """
        if abs(delta) <= 5.0:
            return False
            
        if len(self.correction_history) < 2:
            return False
            
        last_two = list(self.correction_history)[-2:]
        
        # Oscillation si inversions répétées avec grande amplitude
        if (all(c > 5 for c in last_two) and delta < -10) or \
           (all(c < -5 for c in last_two) and delta > 10):
            self.oscillation_count += 1
            self.python_logger.error(
                f"❌ OSCILLATION DÉTECTÉE #{self.oscillation_count}"
            )
            return True
        
        return False

    def check_and_correct(self) -> Tuple[bool, str]:
        """
        Vérifie si une correction est nécessaire et l'applique avec toutes les protections.

        Returns:
            Tuple (correction_applied, log_message)
        """
        if not self.running:
            return False, "Suivi non actif"

        try:
            # Mettre à jour position si planète
            if self.is_planet:
                self.update_planet_position()

            now = datetime.now()

            # Calculer la nouvelle position de l'objet
            az_objet_calcule, obj_alt = self.calc.calculer_coords_horizontales(
                self.ra_deg, self.dec_deg, now
            )
            
            # Estimer la position du télescope avec l'offset
            if self.sync_manager.offset_azimut is not None:
                az_telescope_estime = az_objet_calcule + self.sync_manager.offset_azimut
            else:
                az_telescope_estime = az_objet_calcule
            
            # Nouvelle correction de parallaxe
            correction_parallaxe = self.calc.calculer_correction_parallaxe(
                az_telescope_estime, obj_alt
            )
            
            # Calculer la position cible avec le gestionnaire de sync
            try:
                position_cible, infos_sync = self.sync_manager.calculer_position_cible(
                    azimut_objet=az_objet_calcule,
                    altitude_objet=obj_alt,
                    correction_parallaxe=correction_parallaxe,
                    utiliser_offset_azimut=True
                )
            except ValueError as e:
                return False, f"❌ Erreur synchronisation: {e}"

            # Position pour l'AFFICHAGE
            dome_az_display = self.dome_tracker.get_current_azimuth()

            # Position pour le CALCUL (encodeur brut)
            dome_az_for_delta = dome_az_display
            if self.dome_tracker.encoder:
                from core.tracking.dome_control import read_encoder_deg
                enc_reading = read_encoder_deg(self.dome_tracker.encoder)
                
                if enc_reading is not None:
                    # Vérifier les sauts d'encodeur
                    if self._detect_encoder_spike(enc_reading):
                        if self.encoder_spike_count > 3:
                            # Trop de sauts, utiliser la dernière valeur stable
                            self.python_logger.error("Encodeur instable, utilisation dernière valeur")
                            enc_reading = self.last_encoder_reading
                        else:
                            # Ignorer ce cycle
                            self.consecutive_errors = 0
                            return False, f"Saut encodeur détecté, cycle ignoré (spike #{self.encoder_spike_count})"
                    
                    dome_az_for_delta = enc_reading
                    self.last_encoder_reading = enc_reading

            # Calculer le delta
            delta = shortest_delta_deg(position_cible, dome_az_for_delta)

            # PROTECTION 1: Détection d'oscillation
            if self._detect_oscillation(delta):
                if self.oscillation_count >= 3:
                    self.running = False
                    return False, "❌ ARRÊT D'URGENCE: Oscillations critiques (≥3)"
                
                self.correction_history.append(0)
                return False, f"Oscillation #{self.oscillation_count} détectée - correction ignorée"

            # PROTECTION 2: Limitation de la correction
            delta_limited = delta
            if abs(delta) > 10.0:
                self.python_logger.warning(f"⚠️ Grande correction: {delta:+.1f}°")
                
                # Limiter à 5° max
                if abs(delta) > 5.0:
                    delta_limited = 5.0 if delta > 0 else -5.0
                    self.python_logger.info(f"Limitation: {delta:+.1f}° → {delta_limited:+.1f}°")

            # Validation du mouvement
            valide, message_validation, amplitude = self.sync_manager.valider_mouvement(
                position_actuelle=dome_az_for_delta,
                position_cible=position_cible,
                force=False
            )

            # Message de log
            log_msg = (
                f"[{now.strftime('%H:%M:%S')}] CHECK\n"
                f"  Az objet: {az_objet_calcule:.1f}°\n"
                f"  Az télescope estimé: {az_telescope_estime:.1f}°\n"
                f"  Altitude: {obj_alt:.1f}°\n"
                f"  Correction parallaxe: {correction_parallaxe:+.2f}°\n"
                f"  Position coupole actuelle: {dome_az_display:.1f}°\n"
                f"  Position cible: {position_cible:.1f}°\n"
                f"  Delta requis: {delta:+.2f}°\n"
                f"  Validation: {message_validation}"
            )
            
            # Info supplémentaire si nécessaire
            if abs(dome_az_display - dome_az_for_delta) > 1:
                log_msg += f"\n  (Encodeur brut: {dome_az_for_delta:.1f}°)"
            
            if self.oscillation_count > 0:
                log_msg += f"\n  ⚠️ Oscillations: {self.oscillation_count}/3"
            
            if self.encoder_spike_count > 0:
                log_msg += f"\n  ⚠️ Sauts encodeur: {self.encoder_spike_count}"

            # Si mouvement non valide
            if not valide:
                log_msg += f"\n  ❌ Mouvement bloqué"
                self.correction_history.append(0)
                return False, log_msg

            # Appliquer la correction si nécessaire
            if abs(delta_limited) >= self.seuil:
                # Enregistrer dans l'historique
                self.correction_history.append(delta_limited)
                
                # Mouvement moteur
                direction = 1 if delta_limited >= 0 else -1
                self.moteur.definir_direction(direction)
                deg_per_step = 360.0 / self.moteur.steps_per_dome_revolution
                steps = int(round(abs(delta_limited) / deg_per_step))

                self.python_logger.info(f"Mouvement: {delta_limited:+.2f}° ({steps} pas)")

                for _ in range(steps):
                    self.moteur.faire_un_pas(0.0015)

                self.dome_tracker.update_software_position(delta_limited)

                # Logger
                self.logger.log_drift_check(delta_limited, threshold=self.seuil)
                self.logger.log_correction_start(
                    delta_limited,
                    "HORAIRE" if delta_limited >= 0 else "ANTI-HORAIRE"
                )
                self.logger.log_correction_result(True)

                log_msg += f"\n  ✓ Correction appliquée: {delta_limited:+.2f}°"
                
                # Réinitialiser le compteur d'oscillations si correction normale
                if abs(delta_limited) < 2.0 and self.oscillation_count > 0:
                    self.oscillation_count = 0
                    self.python_logger.info("Retour à la normale, reset oscillations")
                
                correction_applied = True
            else:
                log_msg += f"\n  ○ OK (Δ={delta:+.2f}° < {self.seuil}°)"
                self.correction_history.append(0)
                correction_applied = False

            # Réinitialiser le compteur d'erreurs consécutives
            self.consecutive_errors = 0

        except Exception as e:
            self.consecutive_errors += 1
            log_msg = f"❌ Erreur dans check_and_correct: {str(e)}"
            self.python_logger.exception("Erreur non gérée")
            
            if self.consecutive_errors >= self.max_consecutive_errors:
                self.running = False
                log_msg += f"\n❌ ARRÊT: Trop d'erreurs ({self.consecutive_errors})"
            
            correction_applied = False

        # Planifier prochaine correction
        self.next_correction_time = datetime.now() + timedelta(seconds=self.intervalle)

        return correction_applied, log_msg

    def recalibrer(self, azimut_monture_actuel: float) -> Tuple[bool, str]:
        """
        Recalibre la synchronisation pendant le suivi.
        
        Args:
            azimut_monture_actuel: Nouvel azimut lu sur la monture
            
        Returns:
            Tuple (success, message)
        """
        if not self.running:
            return False, "Suivi non actif"
        
        # Position actuelle de l'encodeur
        position_encodeur = self.dome_tracker.get_current_azimuth()
        if self.dome_tracker.encoder:
            from core.tracking.dome_control import read_encoder_deg
            enc_val = read_encoder_deg(self.dome_tracker.encoder)
            if enc_val is not None:
                position_encodeur = enc_val
        
        # Altitude actuelle pour la correction
        now = datetime.now()
        _, alt_objet = self.calc.calculer_coords_horizontales(
            self.ra_deg, self.dec_deg, now
        )
        
        # Correction de parallaxe avec le nouvel azimut
        correction = self.calc.calculer_correction_parallaxe(
            azimut_monture_actuel, alt_objet
        )
        
        # Recalibrer
        result = self.sync_manager.recalibrer_offset(
            azimut_telescope_reel=azimut_monture_actuel,
            position_encodeur_actuelle=position_encodeur,
            correction_parallaxe=correction
        )
        
        # Mettre à jour l'azimut réel
        self.azimut_telescope_reel = azimut_monture_actuel
        
        # Réinitialiser TOUTES les protections
        self.correction_history.clear()
        self.oscillation_count = 0
        self.encoder_spike_count = 0
        self.consecutive_errors = 0
        
        msg = (
            f"🔧 Recalibration effectuée:\n"
            f"  Nouvel azimut monture: {azimut_monture_actuel:.1f}°\n"
            f"  Position encodeur: {position_encodeur:.1f}°\n"
            f"  Ancien offset: {result['ancien_offset']:+.1f}°\n"
            f"  Nouvel offset: {result['nouvel_offset']:+.1f}°\n"
            f"  Variation: {result['variation']:+.1f}°\n"
            f"  ✓ Protections réinitialisées"
        )
        
        self.python_logger.info(msg)
        
        return True, msg
