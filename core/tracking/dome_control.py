"""
Contrôle de la position de la coupole (encodeur + moteur).
VERSION DÉFINITIVE avec stabilisation complète
"""

import math
import time
import logging
from collections import deque
from datetime import datetime
from typing import Optional, Tuple

from core.utils.helpers import wrap_deg


def read_encoder_deg(enc, retries: int = 3) -> Optional[float]:
    """Lit la position de l'encodeur en degrés avec réessais."""
    for i in range(retries):
        try:
            value = float(enc.get_position()) % 360.0
            return value
        except Exception as e:
            if i < retries - 1:
                time.sleep(0.01)
            else:
                logging.error(f"Échec lecture encodeur après {retries} essais: {e}")
    return None


class EncoderStabilizer:
    """
    Stabilise les lectures encodeur avec filtrage intelligent.
    Détecte et corrige les sauts erratiques.
    """
    
    def __init__(self, max_velocity: float = 3.0, spike_threshold: float = 5.0):
        """
        Args:
            max_velocity: Vitesse max de rotation en °/s
            spike_threshold: Seuil de détection des pics en °
        """
        self.max_velocity = max_velocity
        self.spike_threshold = spike_threshold
        self.history = deque(maxlen=10)
        self.last_stable_value = None
        self.last_timestamp = None
        self.spike_count = 0
        self.logger = logging.getLogger(__name__)
        
    def get_stable_reading(self, encoder) -> Optional[float]:
        """
        Obtient une lecture stabilisée de l'encodeur.
        Filtre les pics et valeurs aberrantes.
        """
        # Faire plusieurs lectures pour fiabilité
        readings = []
        for _ in range(3):
            val = read_encoder_deg(encoder)
            if val is not None:
                readings.append(val)
            time.sleep(0.005)  # 5ms entre lectures
        
        if not readings:
            return self.last_stable_value
        
        # Prendre la médiane
        readings.sort()
        current = readings[len(readings)//2]
        
        # Première lecture
        if self.last_stable_value is None:
            self.last_stable_value = current
            self.last_timestamp = datetime.now()
            self.history.append(current)
            return current
        
        # Calculer le temps écoulé
        now = datetime.now()
        dt = (now - self.last_timestamp).total_seconds()
        
        # Protection contre dt = 0
        if dt < 0.001:
            dt = 0.001
            
        self.last_timestamp = now
        
        # Calculer le changement
        delta = current - self.last_stable_value
        
        # Normaliser entre -180 et +180
        if delta > 180:
            delta -= 360
        elif delta < -180:
            delta += 360
        
        # Vérifier si le changement est plausible
        max_change = self.max_velocity * dt
        
        # Détection de pic
        if abs(delta) > max(max_change, self.spike_threshold):
            self.spike_count += 1
            self.logger.warning(
                f"Pic détecté #{self.spike_count}: {self.last_stable_value:.1f}° → {current:.1f}° "
                f"(Δ={delta:.1f}° en {dt:.2f}s)"
            )
            
            # Si plusieurs pics consécutifs, essayer de récupérer
            if self.spike_count >= 3:
                self.logger.error("Trop de pics, tentative de récupération...")
                
                # Utiliser l'historique pour estimer la position
                if len(self.history) >= 5:
                    # Moyenne circulaire des 5 dernières valeurs stables
                    recent = list(self.history)[-5:]
                    x = sum(math.cos(math.radians(a)) for a in recent) / len(recent)
                    y = sum(math.sin(math.radians(a)) for a in recent) / len(recent)
                    estimated = math.degrees(math.atan2(y, x)) % 360
                    
                    self.logger.info(f"Position estimée depuis historique: {estimated:.1f}°")
                    return estimated
            
            # Ignorer le pic, garder la dernière valeur stable
            return self.last_stable_value
        
        # Valeur acceptée
        self.spike_count = 0  # Réinitialiser le compteur
        self.history.append(current)
        self.last_stable_value = current
        
        # Si l'historique est plein, faire une moyenne lissée
        if len(self.history) >= 5:
            # Moyenne pondérée (plus récent = plus de poids)
            weights = [1, 2, 3, 4, 5]  # Poids croissants
            recent = list(self.history)[-5:]
            
            weighted_x = sum(w * math.cos(math.radians(a)) for w, a in zip(weights, recent))
            weighted_y = sum(w * math.sin(math.radians(a)) for w, a in zip(weights, recent))
            total_weight = sum(weights)
            
            smoothed = math.degrees(math.atan2(weighted_y/total_weight, weighted_x/total_weight)) % 360
            return smoothed
        
        return current


class DomePositionTracker:
    """
    Gère la position de la coupole avec stabilisation avancée.
    """

    def __init__(self, encoder=None, encoder_mode: str = "relative"):
        self.encoder = encoder
        self.encoder_mode = encoder_mode
        self.encoder_offset = 0.0
        self.dome_az_soft = 0.0
        
        # Pour le mode relatif
        self.encoder_initial_reading = None
        self.azimut_initial = None
        
        # Stabilisateur
        if encoder:
            self.stabilizer = EncoderStabilizer(
                max_velocity=3.0,  # Max 3°/s
                spike_threshold=5.0  # Pics > 5° sont suspects
            )
        else:
            self.stabilizer = None
            
        self.logger = logging.getLogger(__name__)
        
        # Statistiques
        self.total_readings = 0
        self.failed_readings = 0

    def initialize(self, initial_az: float) -> bool:
        """
        Initialise la position de la coupole.
        """
        if self.encoder and self.stabilizer:
            # Faire plusieurs lectures pour initialiser le stabilisateur
            self.logger.info("Initialisation avec stabilisation...")
            
            readings = []
            for i in range(5):
                val = self.stabilizer.get_stable_reading(self.encoder)
                if val is not None:
                    readings.append(val)
                    self.logger.debug(f"  Lecture {i+1}: {val:.1f}°")
                time.sleep(0.05)
            
            if not readings:
                self.logger.error("Impossible d'initialiser l'encodeur")
                return False
                
            # Prendre la médiane des lectures
            readings.sort()
            enc_val = readings[len(readings)//2]
            
            self.azimut_initial = initial_az
            
            if self.encoder_mode == "relative":
                # MODE RELATIF
                self.encoder_initial_reading = enc_val
                self.encoder_offset = 0.0
                
                self.logger.info("=" * 50)
                self.logger.info("INITIALISATION MODE RELATIF (avec stabilisation)")
                self.logger.info(f"  Encodeur (stabilisé): {enc_val:.1f}°")
                self.logger.info(f"  → Devient le zéro relatif")
                self.logger.info(f"  Azimut coupole: {initial_az:.1f}°")
                self.logger.info("=" * 50)
                
            else:
                # MODE ABSOLU
                self.encoder_initial_reading = 0
                self.encoder_offset = enc_val - initial_az
                
                self.logger.info("=" * 50)
                self.logger.info("INITIALISATION MODE ABSOLU")
                self.logger.info(f"  Encodeur: {enc_val:.1f}°")
                self.logger.info(f"  Azimut souhaité: {initial_az:.1f}°")
                self.logger.info(f"  Offset: {self.encoder_offset:.1f}°")
                self.logger.info("=" * 50)
            
            return True
        
        # Fallback: position logicielle
        self.dome_az_soft = wrap_deg(initial_az)
        self.azimut_initial = initial_az
        self.logger.warning("Mode logiciel (pas d'encodeur)")
        return False

    def get_current_azimuth(self) -> float:
        """
        Retourne l'azimut actuel de la coupole avec stabilisation.
        """
        self.total_readings += 1
        
        if self.encoder and self.stabilizer:
            enc_val = self.stabilizer.get_stable_reading(self.encoder)
            
            if enc_val is None:
                self.failed_readings += 1
                self.logger.warning(f"Lecture échouée ({self.failed_readings}/{self.total_readings})")
                # Utiliser la dernière valeur connue
                if self.stabilizer.last_stable_value is not None:
                    enc_val = self.stabilizer.last_stable_value
                else:
                    return self.dome_az_soft
            
            if self.encoder_mode == "relative":
                if self.encoder_initial_reading is not None and self.azimut_initial is not None:
                    # Calcul relatif
                    delta = enc_val - self.encoder_initial_reading
                    
                    if delta > 180:
                        delta -= 360
                    elif delta < -180:
                        delta += 360
                    
                    current_azimut = self.azimut_initial + delta
                    
                    # Log périodique
                    if self.total_readings % 20 == 0:
                        success_rate = 100 * (1 - self.failed_readings/self.total_readings)
                        self.logger.info(
                            f"[STATS] Lectures: {self.total_readings}, "
                            f"Succès: {success_rate:.1f}%, "
                            f"Position: {current_azimut:.1f}°"
                        )
                    
                    return wrap_deg(current_azimut)
                else:
                    self.logger.error("Mode relatif non initialisé!")
                    return 0.0
                    
            else:
                # MODE ABSOLU
                return wrap_deg(enc_val - self.encoder_offset)
        
        return self.dome_az_soft

    def get_raw_encoder_position(self) -> Optional[float]:
        """
        Retourne la position brute stabilisée de l'encodeur.
        """
        if self.encoder and self.stabilizer:
            return self.stabilizer.get_stable_reading(self.encoder)
        elif self.encoder:
            return read_encoder_deg(self.encoder)
        return None

    def update_software_position(self, delta: float):
        """Met à jour après correction."""
        if not self.encoder:
            self.dome_az_soft = wrap_deg(self.dome_az_soft + delta)
        else:
            # Avec encodeur, vider l'historique du stabilisateur après mouvement
            if self.stabilizer and abs(delta) > 1.0:
                # Attendre que le mouvement soit fini
                time.sleep(0.5)
                # Réinitialiser le stabilisateur
                self.stabilizer.history.clear()
                self.stabilizer.spike_count = 0
                self.logger.debug(f"Stabilisateur réinitialisé après mouvement de {delta:.1f}°")
    
    def get_diagnostics(self) -> dict:
        """Retourne les diagnostics complets."""
        diag = {
            "has_encoder": self.encoder is not None,
            "encoder_mode": self.encoder_mode,
            "azimut_initial": self.azimut_initial,
            "total_readings": self.total_readings,
            "failed_readings": self.failed_readings,
        }
        
        if self.total_readings > 0:
            diag["success_rate"] = f"{100 * (1 - self.failed_readings/self.total_readings):.1f}%"
        
        if self.encoder:
            enc_val = self.get_raw_encoder_position()
            diag["encoder_raw"] = enc_val
            diag["encoder_adjusted"] = self.get_current_azimuth()
            
            if self.stabilizer:
                diag["stabilizer_spike_count"] = self.stabilizer.spike_count
                diag["stabilizer_history_size"] = len(self.stabilizer.history)
                if self.stabilizer.last_stable_value:
                    diag["last_stable_value"] = self.stabilizer.last_stable_value
            
            if self.encoder_mode == "relative":
                diag["encoder_initial_reading"] = self.encoder_initial_reading
        
        return diag
