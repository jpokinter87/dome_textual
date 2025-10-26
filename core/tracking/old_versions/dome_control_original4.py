"""
Contrôle de la position de la coupole (encodeur + moteur).
VERSION CORRIGÉE - Mode relatif fonctionnel
"""

import logging
from typing import Optional

from core.utils.helpers import wrap_deg


def read_encoder_deg(enc) -> Optional[float]:
    """Lit la position de l'encodeur en degrés."""
    try:
        return float(enc.get_position()) % 360.0
    except Exception:
        return None


class DomePositionTracker:
    """
    Gère la position de la coupole (encodeur ou logiciel).
    
    CORRECTION MAJEURE: En mode relatif, l'encodeur travaille par rapport
    à sa position initiale, PAS en valeur absolue.
    """

    def __init__(self, encoder=None, encoder_mode: str = "relative"):
        self.encoder = encoder
        self.encoder_mode = encoder_mode
        self.encoder_offset = 0.0
        self.dome_az_soft = 0.0  # Position logicielle de fallback
        
        # NOUVEAU: Stockage essentiel pour le mode relatif
        self.encoder_initial_reading = None  # Lecture initiale de l'encodeur
        self.azimut_initial = None  # Azimut initial de la coupole
        
        self.logger = logging.getLogger(__name__)

    def initialize(self, initial_az: float) -> bool:
        """
        Initialise la position de la coupole.
        
        En mode RELATIF: 
        - La position actuelle de l'encodeur devient le point de référence (0° relatif)
        - Cette position correspond à l'azimut initial de la coupole
        
        En mode ABSOLU:
        - On calcule l'offset entre la lecture encodeur et l'azimut souhaité

        Args:
            initial_az: Azimut initial de la coupole (avec correction parallaxe appliquée)
        
        Returns:
            True si encodeur disponible, False sinon
        """
        if self.encoder:
            enc_val = read_encoder_deg(self.encoder)
            if enc_val is not None:
                self.azimut_initial = initial_az
                
                if self.encoder_mode == "relative":
                    # MODE RELATIF: La position actuelle EST la référence
                    self.encoder_initial_reading = enc_val
                    # PAS d'offset en mode relatif !
                    self.encoder_offset = 0.0
                    
                    self.logger.info("=" * 50)
                    self.logger.info("INITIALISATION MODE RELATIF")
                    self.logger.info(f"  Encodeur lecture actuelle: {enc_val:.1f}°")
                    self.logger.info(f"  → Devient le zéro relatif")
                    self.logger.info(f"  Azimut coupole actuel: {initial_az:.1f}°")
                    self.logger.info(f"  → Position de référence")
                    self.logger.info("=" * 50)
                    
                else:
                    # MODE ABSOLU: Calcul de l'offset
                    self.encoder_initial_reading = 0  # Pas utilisé en absolu
                    self.encoder_offset = enc_val - initial_az
                    
                    self.logger.info("=" * 50)
                    self.logger.info("INITIALISATION MODE ABSOLU")
                    self.logger.info(f"  Encodeur lecture: {enc_val:.1f}°")
                    self.logger.info(f"  Azimut souhaité: {initial_az:.1f}°")
                    self.logger.info(f"  Offset calculé: {self.encoder_offset:.1f}°")
                    self.logger.info("=" * 50)
                
                return True
        
        # Fallback: position logicielle
        self.dome_az_soft = wrap_deg(initial_az)
        self.azimut_initial = initial_az
        self.logger.warning("Mode logiciel (pas d'encodeur)")
        return False

    def get_current_azimuth(self) -> float:
        """
        Retourne l'azimut actuel de la coupole.
        
        En mode RELATIF:
        - On calcule le DELTA depuis la position initiale de l'encodeur
        - On ajoute ce delta à l'azimut initial
        
        En mode ABSOLU:
        - Simple soustraction de l'offset
        """
        if self.encoder:
            enc_val = read_encoder_deg(self.encoder)
            if enc_val is not None:
                if self.encoder_mode == "relative":
                    if self.encoder_initial_reading is not None and self.azimut_initial is not None:
                        # CALCUL RELATIF: Delta depuis la position initiale
                        delta = enc_val - self.encoder_initial_reading
                        
                        # Normaliser le delta entre -180 et +180
                        if delta > 180:
                            delta -= 360
                        elif delta < -180:
                            delta += 360
                        
                        # Position actuelle = position initiale + delta
                        current_azimut = self.azimut_initial + delta
                        
                        # Log périodique pour debug (toutes les 10 lectures)
                        if not hasattr(self, '_read_count'):
                            self._read_count = 0
                        self._read_count += 1
                        
                        if self._read_count % 10 == 0:
                            self.logger.debug(
                                f"[RELATIF] Enc={enc_val:.1f}° "
                                f"Initial={self.encoder_initial_reading:.1f}° "
                                f"Delta={delta:.1f}° "
                                f"Az={current_azimut:.1f}°"
                            )
                        
                        return wrap_deg(current_azimut)
                    else:
                        self.logger.error("Mode relatif non initialisé!")
                        return 0.0
                        
                else:
                    # MODE ABSOLU: Simple calcul avec offset
                    return wrap_deg(enc_val - self.encoder_offset)
        
        # Fallback position logicielle
        return self.dome_az_soft

    def update_software_position(self, delta: float):
        """
        Met à jour la position logicielle après une correction.
        
        En mode relatif avec encodeur, on ne modifie rien car
        l'encodeur suit automatiquement les mouvements.
        """
        if not self.encoder:
            # Mise à jour uniquement si pas d'encodeur
            self.dome_az_soft = wrap_deg(self.dome_az_soft + delta)
            self.logger.debug(f"Position logicielle mise à jour: {self.dome_az_soft:.1f}°")
        else:
            # Avec encodeur, juste un log
            self.logger.debug(f"Mouvement de {delta:+.2f}° (encodeur suit automatiquement)")
    
    def get_diagnostics(self) -> dict:
        """
        Retourne des informations de diagnostic.
        """
        diag = {
            "has_encoder": self.encoder is not None,
            "encoder_mode": self.encoder_mode,
            "azimut_initial": self.azimut_initial,
            "position_logicielle": self.dome_az_soft,
        }
        
        if self.encoder:
            enc_val = read_encoder_deg(self.encoder)
            diag["encoder_raw"] = enc_val
            diag["encoder_adjusted"] = self.get_current_azimuth()
            
            if self.encoder_mode == "relative":
                diag["encoder_initial_reading"] = self.encoder_initial_reading
                if enc_val and self.encoder_initial_reading:
                    delta = enc_val - self.encoder_initial_reading
                    if delta > 180:
                        delta -= 360
                    elif delta < -180:
                        delta += 360
                    diag["delta_from_initial"] = delta
            else:
                diag["encoder_offset"] = self.encoder_offset
        
        return diag
