"""
Contrôle de la position de la coupole (encodeur + moteur).
VERSION CORRIGÉE avec stabilisation des lectures encodeur
"""

import math
import time
import logging
from typing import Optional, Tuple
from collections import deque
from core.utils.helpers import wrap_deg


def read_encoder_deg(enc, max_retries: int = 3) -> Optional[float]:
    """
    Lit la position de l'encodeur en degrés avec gestion d'erreurs.
    
    Args:
        enc: Instance de l'encodeur
        max_retries: Nombre de tentatives en cas d'erreur
        
    Returns:
        Position en degrés ou None si erreur
    """
    for attempt in range(max_retries):
        try:
            value = float(enc.get_position()) % 360.0
            return value
        except Exception as e:
            if attempt < max_retries - 1:
                time.sleep(0.01)  # Petite pause avant réessai
            else:
                logging.error(f"Erreur lecture encodeur après {max_retries} tentatives: {e}")
                return None
    return None


class EncoderStabilizer:
    """
    Stabilise les lectures de l'encodeur en filtrant les valeurs aberrantes.
    """
    
    def __init__(self, max_jump: float = 5.0, history_size: int = 5):
        """
        Args:
            max_jump: Saut maximum autorisé entre deux lectures (degrés)
            history_size: Nombre de lectures à conserver pour moyennage
        """
        self.max_jump = max_jump
        self.history = deque(maxlen=history_size)
        self.last_valid_value = None
        self.error_count = 0
        self.logger = logging.getLogger(__name__)
        
    def read_stable(self, encoder) -> Optional[float]:
        """
        Lit l'encodeur avec stabilisation et détection d'erreurs.
        
        Args:
            encoder: Instance de l'encodeur
            
        Returns:
            Position stabilisée ou None si erreur
        """
        # Lecture brute avec gestion d'erreurs
        raw_value = read_encoder_deg(encoder)
        if raw_value is None:
            self.error_count += 1
            if self.error_count > 5:
                self.logger.error("❌ Trop d'erreurs encodeur consécutives")
            return self.last_valid_value if self.last_valid_value else None
        
        # Première lecture
        if self.last_valid_value is None:
            self.last_valid_value = raw_value
            self.history.append(raw_value)
            self.error_count = 0
            return raw_value
        
        # Vérifier le saut
        delta = abs(raw_value - self.last_valid_value)
        # Gérer le passage par 0°
        if delta > 180:
            delta = 360 - delta
            
        # Si saut trop important
        if delta > self.max_jump:
            self.error_count += 1
            self.logger.warning(
                f"⚠️ Saut encodeur détecté: {self.last_valid_value:.1f}° → {raw_value:.1f}° "
                f"(Δ={delta:.1f}°)"
            )
            
            # Si trop d'erreurs consécutives, réessayer
            if self.error_count > 3:
                self.logger.error("❌ Encodeur instable, tentative de récupération...")
                time.sleep(0.05)  # Pause plus longue
                
                # Faire plusieurs lectures et prendre la médiane
                readings = []
                for _ in range(3):
                    val = read_encoder_deg(encoder)
                    if val is not None:
                        readings.append(val)
                    time.sleep(0.01)
                
                if readings:
                    # Prendre la médiane
                    readings.sort()
                    median_value = readings[len(readings)//2]
                    
                    # Vérifier si la médiane est acceptable
                    delta_median = abs(median_value - self.last_valid_value)
                    if delta_median > 180:
                        delta_median = 360 - delta_median
                    
                    if delta_median < self.max_jump * 2:  # Tolérance plus large
                        self.logger.info(f"✓ Encodeur récupéré: {median_value:.1f}°")
                        raw_value = median_value
                        self.error_count = 0
                    else:
                        # Toujours problématique, utiliser la dernière valeur valide
                        self.logger.error(f"❌ Encodeur irrécupérable, maintien {self.last_valid_value:.1f}°")
                        return self.last_valid_value
                else:
                    return self.last_valid_value
            else:
                # Utiliser la dernière valeur valide
                return self.last_valid_value
        else:
            # Lecture OK
            self.error_count = 0
        
        # Ajouter à l'historique
        self.history.append(raw_value)
        
        # Moyenner les dernières valeurs pour lisser
        if len(self.history) >= 3:
            # Moyennage circulaire (attention au passage par 0°)
            angles = list(self.history)[-3:]  # Prendre les 3 dernières
            
            # Convertir en vecteurs pour moyennage correct
            x = sum(math.cos(math.radians(a)) for a in angles) / len(angles)
            y = sum(math.sin(math.radians(a)) for a in angles) / len(angles)
            
            # Reconvertir en angle
            avg_angle = math.degrees(math.atan2(y, x))
            if avg_angle < 0:
                avg_angle += 360
            
            self.last_valid_value = avg_angle
            return avg_angle
        else:
            self.last_valid_value = raw_value
            return raw_value


class DomePositionTracker:
    """
    Gère la position de la coupole (encodeur ou logiciel).
    VERSION STABILISÉE avec filtrage des lectures erronées
    """

    def __init__(self, encoder=None, encoder_mode: str = "relative"):
        self.encoder = encoder
        self.encoder_mode = encoder_mode
        self.encoder_offset = 0.0
        self.dome_az_soft = 0.0  # Position logicielle de fallback
        
        # Logger pour debug
        self.logger = logging.getLogger(__name__)
        
        # NOUVEAU: Stabilisateur d'encodeur
        if encoder:
            self.stabilizer = EncoderStabilizer(max_jump=5.0, history_size=5)
        else:
            self.stabilizer = None
        
        # Stockage de la position de référence
        self.position_reference = None
        self.derniere_position_brute = None
        
        # Compteur pour diagnostics
        self.lectures_reussies = 0
        self.lectures_echouees = 0

    def initialize(self, initial_az: float) -> bool:
        """
        Initialise la position de la coupole.

        Args:
            initial_az: Azimut initial (position théorique de la coupole)
        
        Returns:
            True si encodeur disponible, False sinon
        """
        if self.encoder and self.stabilizer:
            # Faire plusieurs lectures pour initialiser le stabilisateur
            self.logger.info("Initialisation encodeur avec stabilisation...")
            
            for i in range(3):
                enc_val = self.stabilizer.read_stable(self.encoder)
                if enc_val is not None:
                    self.derniere_position_brute = enc_val
                    if i == 0:
                        self.logger.info(f"  Lecture {i+1}: {enc_val:.1f}°")
                time.sleep(0.05)
            
            if self.derniere_position_brute is not None:
                if self.encoder_mode == "relative":
                    self.encoder_offset = self.derniere_position_brute - initial_az
                    self.logger.info(
                        f"✓ Encodeur initialisé: {self.derniere_position_brute:.1f}° "
                        f"(offset={self.encoder_offset:.1f}°)"
                    )
                else:
                    self.encoder_offset = 0.0
                    self.logger.info(f"✓ Encodeur absolu: {self.derniere_position_brute:.1f}°")
                
                self.position_reference = initial_az
                return True
            else:
                self.logger.error("❌ Échec initialisation encodeur")
        
        # Fallback: position logicielle
        self.dome_az_soft = wrap_deg(initial_az)
        self.position_reference = initial_az
        self.logger.warning("Mode logiciel (pas d'encodeur)")
        return False

    def get_current_azimuth(self) -> float:
        """
        Retourne l'azimut actuel de la coupole avec stabilisation.
        """
        if self.encoder and self.stabilizer:
            enc_val = self.stabilizer.read_stable(self.encoder)
            
            if enc_val is not None:
                self.derniere_position_brute = enc_val
                self.lectures_reussies += 1
                
                if self.encoder_mode == "relative":
                    position = wrap_deg(enc_val - self.encoder_offset)
                else:
                    position = wrap_deg(enc_val)
                
                # Log périodique pour debug (toutes les 10 lectures)
                if self.lectures_reussies % 10 == 0:
                    self.logger.debug(
                        f"Position: {position:.1f}° (brut={enc_val:.1f}°, "
                        f"succès={self.lectures_reussies}, échecs={self.lectures_echouees})"
                    )
                
                return position
            else:
                self.lectures_echouees += 1
                self.logger.warning(f"⚠️ Lecture encodeur échouée ({self.lectures_echouees} total)")
                
                # Utiliser la dernière position connue
                if self.derniere_position_brute is not None:
                    if self.encoder_mode == "relative":
                        return wrap_deg(self.derniere_position_brute - self.encoder_offset)
                    else:
                        return wrap_deg(self.derniere_position_brute)
        
        # Fallback position logicielle
        return self.dome_az_soft

    def get_raw_encoder_position(self) -> Optional[float]:
        """
        Retourne la position brute de l'encodeur sans transformation.
        
        Utile pour la synchronisation et le debug.
        """
        if self.encoder and self.stabilizer:
            return self.stabilizer.read_stable(self.encoder)
        elif self.encoder:
            return read_encoder_deg(self.encoder)
        return None

    def update_software_position(self, delta: float):
        """
        Met à jour la position logicielle après une correction.
        
        Args:
            delta: Déplacement effectué en degrés
        """
        if not self.encoder:
            # Mise à jour uniquement si pas d'encodeur
            self.dome_az_soft = wrap_deg(self.dome_az_soft + delta)
            self.logger.debug(f"Position logicielle mise à jour: {self.dome_az_soft:.1f}°")
        else:
            # Avec encodeur, on log juste pour debug
            self.logger.debug(f"Mouvement de {delta:+.2f}° (encodeur actif)")
            
            # Vider l'historique du stabilisateur après un mouvement
            # pour éviter de moyenner des valeurs avant/après mouvement
            if self.stabilizer and abs(delta) > 0.5:
                self.stabilizer.history.clear()
                self.logger.debug("Historique stabilisateur réinitialisé après mouvement")
    
    def set_offset(self, new_offset: float):
        """
        Permet de mettre à jour l'offset depuis l'extérieur.
        
        Args:
            new_offset: Nouvel offset en degrés
        """
        old_offset = self.encoder_offset
        self.encoder_offset = new_offset
        self.logger.info(f"Offset mis à jour: {old_offset:.1f}° → {new_offset:.1f}°")
    
    def get_diagnostics(self) -> dict:
        """
        Retourne des informations de diagnostic.
        
        Returns:
            Dict avec toutes les infos utiles pour le debug
        """
        diag = {
            "has_encoder": self.encoder is not None,
            "encoder_mode": self.encoder_mode,
            "encoder_offset": self.encoder_offset,
            "position_reference": self.position_reference,
            "position_logicielle": self.dome_az_soft,
            "lectures_reussies": self.lectures_reussies,
            "lectures_echouees": self.lectures_echouees,
            "taux_succes": (
                f"{100 * self.lectures_reussies / (self.lectures_reussies + self.lectures_echouees):.1f}%"
                if (self.lectures_reussies + self.lectures_echouees) > 0 else "N/A"
            )
        }
        
        if self.encoder:
            enc_val = self.get_raw_encoder_position()
            diag["encoder_raw"] = enc_val
            diag["encoder_adjusted"] = self.get_current_azimuth()
            diag["derniere_position_brute"] = self.derniere_position_brute
            
            if self.stabilizer:
                diag["stabilizer_history"] = list(self.stabilizer.history)
                diag["stabilizer_errors"] = self.stabilizer.error_count
        
        return diag
    
    def validate_encoder_health(self) -> Tuple[bool, str]:
        """
        Vérifie que l'encodeur fonctionne correctement.
        
        Returns:
            Tuple (is_healthy, message)
        """
        if not self.encoder:
            return True, "Mode logiciel (pas d'encodeur)"
        
        # Calculer le taux de succès
        total = self.lectures_reussies + self.lectures_echouees
        if total > 10:  # Attendre d'avoir assez de données
            taux_succes = 100 * self.lectures_reussies / total
            
            if taux_succes < 50:
                return False, f"❌ Encodeur défaillant (succès: {taux_succes:.1f}%)"
            elif taux_succes < 80:
                return False, f"⚠️ Encodeur instable (succès: {taux_succes:.1f}%)"
            else:
                return True, f"✅ Encodeur OK (succès: {taux_succes:.1f}%)"
        
        # Pas assez de données
        return True, f"✅ Encodeur OK ({total} lectures)"
    
    def reset_statistics(self):
        """Réinitialise les statistiques de lecture."""
        self.lectures_reussies = 0
        self.lectures_echouees = 0
        self.logger.info("Statistiques encodeur réinitialisées")
