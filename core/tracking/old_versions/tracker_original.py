"""
Logique principale du suivi de coupole.
"""

from datetime import datetime, timedelta
from typing import Optional, Tuple

from core.catalogue import GestionnaireCatalogue
from core.observatoire.calculations import AstronomicalCalculations
from core.observatoire.ephemerides import PlanetaryEphemerides
from core.tracking.dome_control import DomePositionTracker
from core.tracking_logger import TrackingLogger
from core.utils.helpers import shortest_delta_deg


class TrackingSession:
    """Gère une session de suivi d'objet."""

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

        # Gestion position coupole
        self.dome_tracker = DomePositionTracker(encoder, encoder_mode)

        # Données de l'objet suivi
        self.objet = None
        self.ra_deg = None
        self.dec_deg = None
        self.is_planet = False

        # État
        self.running = False
        self.next_correction_time: Optional[datetime] = None

    def start(self, objet_name: str) -> Tuple[bool, str]:
        """
        Démarre le suivi d'un objet.

        Args:
            objet_name: Nom de l'objet à suivre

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

        # Calculer position initiale avec correction parallaxe
        now = datetime.now()
        az_coupole, alt, correction = self.calc.calculer_coords_horizontales_coupole(
            self.ra_deg, self.dec_deg, now
        )

        # Initialiser position coupole
        has_encoder = self.dome_tracker.initialize(az_coupole)

        # Logger
        self.logger.start_tracking(
            objet_name,
            f"{self.ra_deg:.2f}°",
            f"{self.dec_deg:.2f}°"
        )

        # État
        self.running = True
        self.next_correction_time = datetime.now() + timedelta(seconds=self.intervalle)

        # Message de confirmation
        encoder_msg = f"offset={self.dome_tracker.encoder_offset:.2f}°" if has_encoder else "mode logiciel"
        msg = (
            f"✓ Suivi démarré : {objet_name}\n"
            f"  RA={self.ra_deg:.2f}° DEC={self.dec_deg:.2f}°\n"
            f"  Parallaxe initiale={correction:+.2f}°\n"
            f"  Position coupole : {encoder_msg}"
        )

        if self.is_planet:
            msg += "\n  ℹ️ Planète : position mise à jour en temps réel"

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
            self.calc.latitude,  # Utilise la latitude du calculateur
            self.calc.longitude  # Utilise la longitude du calculateur
        )

        if pos:
            self.ra_deg, self.dec_deg = pos

    def get_status(self) -> dict:
        """
        Retourne l'état actuel du suivi.

        Returns:
            Dict avec toutes les informations de statut
        """
        if not self.running:
            return {"running": False}

        now = datetime.now()

        # Positions avec correction parallaxe
        az_coupole, obj_alt, parallax_corr = self.calc.calculer_coords_horizontales_coupole(
            self.ra_deg, self.dec_deg, now
        )

        # Position brute (sans correction)
        obj_az_raw, _ = self.calc.calculer_coords_horizontales(
            self.ra_deg, self.dec_deg, now
        )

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
            "obj_az_raw": obj_az_raw,
            "obj_az_corrected": az_coupole,
            "obj_alt": obj_alt,
            "dome_az": dome_az,
            "parallax_correction": parallax_corr,
            "remaining_seconds": int(remaining),
            "encoder_offset": self.dome_tracker.encoder_offset,
        }

    def check_and_correct(self) -> Tuple[bool, str]:
        """
        Vérifie si une correction est nécessaire et l'applique.

        Returns:
            Tuple (correction_applied, log_message)
        """
        if not self.running:
            return False, "Suivi non actif"

        # Mettre à jour position si planète
        if self.is_planet:
            self.update_planet_position()

        now = datetime.now()

        # Calculer positions
        az_coupole, obj_alt, parallax_corr = self.calc.calculer_coords_horizontales_coupole(
            self.ra_deg, self.dec_deg, now
        )

        obj_az_raw, _ = self.calc.calculer_coords_horizontales(
            self.ra_deg, self.dec_deg, now
        )

        dome_az = self.dome_tracker.get_current_azimuth()
        delta = shortest_delta_deg(az_coupole, dome_az)

        # Message de log
        log_msg = (
            f"[{now.strftime('%H:%M:%S')}] CHECK "
            f"Az={obj_az_raw:.1f}° Δpar={parallax_corr:+.2f}° Az_corr={az_coupole:.1f}°\n"
            f"  Alt={obj_alt:.1f}° Dome={dome_az:.1f}° Δ={delta:+.2f}° "
            f"Off={self.dome_tracker.encoder_offset:.1f}°"
        )

        # Vérifier si correction nécessaire
        if abs(delta) >= self.seuil:
            # Appliquer correction
            direction = 1 if delta >= 0 else -1
            self.moteur.definir_direction(direction)
            deg_per_step = 360.0 / self.moteur.steps_per_dome_revolution
            steps = int(round(abs(delta) / deg_per_step))

            for _ in range(steps):
                self.moteur.faire_un_pas(0.0015)

            # Mettre à jour position logicielle si nécessaire
            self.dome_tracker.update_software_position(delta)

            # Logger
            self.logger.log_drift_check(delta, threshold=self.seuil)
            self.logger.log_correction_start(
                delta,
                "HORAIRE" if delta >= 0 else "ANTI-HORAIRE"
            )
            self.logger.log_correction_result(True)

            log_msg += f"\n  ✓ Correction: {delta:+.2f}° (par={parallax_corr:+.2f}°)"
            correction_applied = True
        else:
            log_msg += f"\n  ○ OK (Δ={delta:+.2f}° < {self.seuil}°)"
            correction_applied = False

        # Planifier prochaine correction
        self.next_correction_time = datetime.now() + timedelta(seconds=self.intervalle)

        # Logger position
        self.logger.log_position(az_coupole, obj_alt, parallax_corr, "CHECK")

        return correction_applied, log_msg


# """
# Logique principale du suivi de coupole.
# """
#
# from datetime import datetime, timedelta
# from typing import Optional, Tuple
#
# from core.catalogue import GestionnaireCatalogue
# from core.observatoire.calculations import AstronomicalCalculations
# from core.observatoire.ephemerides import PlanetaryEphemerides
# from core.tracking.dome_control import DomePositionTracker
# from core.tracking_logger import TrackingLogger
# from core.utils.helpers import shortest_delta_deg
#
#
# class TrackingSession:
#     """Gère une session de suivi d'objet."""
#
#     def __init__(
#             self,
#             moteur,
#             encoder,
#             calc: AstronomicalCalculations,
#             logger: TrackingLogger,
#             encoder_mode: str = "relative",
#             seuil: float = 0.5,
#             intervalle: int = 300
#     ):
#         self.moteur = moteur
#         self.calc = calc
#         self.logger = logger
#         self.seuil = seuil
#         self.intervalle = intervalle
#
#         # Gestion position coupole
#         self.dome_tracker = DomePositionTracker(encoder, encoder_mode)
#
#         # Données de l'objet suivi
#         self.objet = None
#         self.ra_deg = None
#         self.dec_deg = None
#         self.is_planet = False
#
#         # État
#         self.running = False
#         self.next_correction_time: Optional[datetime] = None
#
#     def start(self, objet_name: str, lat: float, lon: float) -> Tuple[bool, str]:
#         """
#         Démarre le suivi d'un objet.
#
#         Returns:
#             Tuple (success, message)
#         """
#         # Rechercher l'objet
#         g = GestionnaireCatalogue()
#         obj = g.rechercher(objet_name)
#         if not obj:
#             return False, f"Objet '{objet_name}' introuvable"
#
#         self.objet = objet_name
#         self.ra_deg = float(obj["ra_deg"])
#         self.dec_deg = float(obj["dec_deg"])
#         self.is_planet = obj.get("type") == "planet"
#
#         # Calculer position initiale avec correction parallaxe
#         now = datetime.now()
#         az_coupole, alt, correction = self.calc.calculer_coords_horizontales_coupole(
#             self.ra_deg, self.dec_deg, now
#         )
#
#         # Initialiser position coupole
#         has_encoder = self.dome_tracker.initialize(az_coupole)
#
#         # Logger
#         self.logger.start_tracking(
#             objet_name,
#             f"{self.ra_deg:.2f}°",
#             f"{self.dec_deg:.2f}°"
#         )
#
#         # État
#         self.running = True
#         self.next_correction_time = datetime.now() + timedelta(seconds=self.intervalle)
#
#         # Message de confirmation
#         encoder_msg = f"offset={self.dome_tracker.encoder_offset:.2f}°" if has_encoder else "mode logiciel"
#         msg = (
#             f"✓ Suivi démarré : {objet_name}\n"
#             f"  RA={self.ra_deg:.2f}° DEC={self.dec_deg:.2f}°\n"
#             f"  Parallaxe initiale={correction:+.2f}°\n"
#             f"  Position coupole : {encoder_msg}"
#         )
#
#         if self.is_planet:
#             msg += "\n  ℹ️ Planète : position mise à jour en temps réel"
#
#         return True, msg
#
#     def stop(self):
#         """Arrête le suivi."""
#         self.running = False
#         if self.moteur:
#             try:
#                 self.moteur.nettoyer()
#             except Exception:
#                 pass
#
#     def update_planet_position(self, lat: float, lon: float):
#         """Met à jour la position d'une planète."""
#         if not self.is_planet:
#             return
#
#         pos = PlanetaryEphemerides.get_planet_position(
#             self.objet, datetime.now(), lat, lon
#         )
#
#         if pos:
#             self.ra_deg, self.dec_deg = pos
#
#     def get_status(self) -> dict:
#         """
#         Retourne l'état actuel du suivi.
#
#         Returns:
#             Dict avec toutes les informations de statut
#         """
#         if not self.running:
#             return {"running": False}
#
#         now = datetime.now()
#
#         # Positions avec correction parallaxe
#         az_coupole, obj_alt, parallax_corr = self.calc.calculer_coords_horizontales_coupole(
#             self.ra_deg, self.dec_deg, now
#         )
#
#         # Position brute (sans correction)
#         obj_az_raw, _ = self.calc.calculer_coords_horizontales(
#             self.ra_deg, self.dec_deg, now
#         )
#
#         # Position actuelle coupole
#         dome_az = self.dome_tracker.get_current_azimuth()
#
#         # Temps restant
#         remaining = 0
#         if self.next_correction_time:
#             remaining = (self.next_correction_time - now).total_seconds()
#             if remaining < 0:
#                 remaining = 0
#
#         return {
#             "running": True,
#             "objet": self.objet,
#             "is_planet": self.is_planet,
#             "obj_az_raw": obj_az_raw,
#             "obj_az_corrected": az_coupole,
#             "obj_alt": obj_alt,
#             "dome_az": dome_az,
#             "parallax_correction": parallax_corr,
#             "remaining_seconds": int(remaining),
#             "encoder_offset": self.dome_tracker.encoder_offset,
#         }
#
#     def check_and_correct(self, lat: float, lon: float) -> Tuple[bool, str]:
#         """
#         Vérifie si une correction est nécessaire et l'applique.
#
#         Returns:
#             Tuple (correction_applied, log_message)
#         """
#         if not self.running:
#             return False, "Suivi non actif"
#
#         # Mettre à jour position si planète
#         if self.is_planet:
#             self.update_planet_position(lat, lon)
#
#         now = datetime.now()
#
#         # Calculer positions
#         az_coupole, obj_alt, parallax_corr = self.calc.calculer_coords_horizontales_coupole(
#             self.ra_deg, self.dec_deg, now
#         )
#
#         obj_az_raw, _ = self.calc.calculer_coords_horizontales(
#             self.ra_deg, self.dec_deg, now
#         )
#
#         dome_az = self.dome_tracker.get_current_azimuth()
#         delta = shortest_delta_deg(az_coupole, dome_az)
#
#         # Message de log
#         log_msg = (
#             f"[{now.strftime('%H:%M:%S')}] CHECK "
#             f"Az={obj_az_raw:.1f}° Δpar={parallax_corr:+.2f}° Az_corr={az_coupole:.1f}°\n"
#             f"  Alt={obj_alt:.1f}° Dome={dome_az:.1f}° Δ={delta:+.2f}° "
#             f"Off={self.dome_tracker.encoder_offset:.1f}°"
#         )
#
#         # Vérifier si correction nécessaire
#         if abs(delta) >= self.seuil:
#             # Appliquer correction
#             direction = 1 if delta >= 0 else -1
#             self.moteur.definir_direction(direction)
#             deg_per_step = 360.0 / self.moteur.steps_per_dome_revolution
#             steps = int(round(abs(delta) / deg_per_step))
#
#             for _ in range(steps):
#                 self.moteur.faire_un_pas(0.0015)
#
#             # Mettre à jour position logicielle si nécessaire
#             self.dome_tracker.update_software_position(delta)
#
#             # Logger
#             self.logger.log_drift_check(delta, threshold=self.seuil)
#             self.logger.log_correction_start(
#                 delta,
#                 "HORAIRE" if delta >= 0 else "ANTI-HORAIRE"
#             )
#             self.logger.log_correction_result(True)
#
#             log_msg += f"\n  ✓ Correction: {delta:+.2f}° (par={parallax_corr:+.2f}°)"
#             correction_applied = True
#         else:
#             log_msg += f"\n  ○ OK (Δ={delta:+.2f}° < {self.seuil}°)"
#             correction_applied = False
#
#         # Planifier prochaine correction
#         self.next_correction_time = datetime.now() + timedelta(seconds=self.intervalle)
#
#         # Logger position
#         self.logger.log_position(az_coupole, obj_alt, parallax_corr, "CHECK")
#
#         return correction_applied, log_msg