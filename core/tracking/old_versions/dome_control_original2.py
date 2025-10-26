"""
Contrôle de la position de la coupole (encodeur + moteur).
VERSION CORRIGÉE avec gestion améliorée de la synchronisation
"""

from typing import Optional, Tuple
import logging
from core.utils.helpers import wrap_deg


def read_encoder_deg(enc) -> Optional[float]:
    """Lit la position de l'encodeur en degrés."""
    try:
        # Utilise get_position() pour une lecture simple
        return float(enc.get_position()) % 360.0
    except Exception:
        return None


class DomePositionTracker:
    """
    Gère la position de la coupole (encodeur ou logiciel).
    
    VERSION AMÉLIORÉE avec meilleure gestion de la synchronisation
    et support pour les offsets complexes.
    """

    def __init__(self, encoder=None, encoder_mode: str = "relative"):
        self.encoder = encoder
        self.encoder_mode = encoder_mode
        self.encoder_offset = 0.0
        self.dome_az_soft = 0.0  # Position logicielle de fallback
        
        # Logger pour debug
        self.logger = logging.getLogger(__name__)
        
        # NOUVEAU: Stockage de la position de référence
        self.position_reference = None
        self.derniere_position_brute = None

    def initialize(self, initial_az: float) -> bool:
        """
        Initialise la position de la coupole.
        
        NOTE: Dans la nouvelle version, cette méthode est appelée APRÈS
        la synchronisation dans le tracker. L'offset est géré par SyncManager.

        Args:
            initial_az: Azimut initial (position théorique de la coupole)
        
        Returns:
            True si encodeur disponible, False sinon
        """
        if self.encoder:
            enc_val = read_encoder_deg(self.encoder)
            if enc_val is not None:
                self.derniere_position_brute = enc_val
                
                if self.encoder_mode == "relative":
                    # En mode relatif, on stocke juste la différence
                    # Mais c'est maintenant géré par SyncManager
                    self.encoder_offset = 0  # Sera mis à jour par le tracker
                    self.logger.info(f"Encodeur initialisé en mode relatif: {enc_val:.1f}°")
                else:
                    # Mode absolu
                    self.encoder_offset = 0.0
                    self.logger.info(f"Encodeur initialisé en mode absolu: {enc_val:.1f}°")
                
                self.position_reference = initial_az
                return True
        
        # Fallback: position logicielle
        self.dome_az_soft = wrap_deg(initial_az)
        self.position_reference = initial_az
        self.logger.warning("Mode logiciel (pas d'encodeur)")
        return False

    def get_current_azimuth(self) -> float:
        """
        Retourne l'azimut actuel de la coupole.
        
        NOTE: Cette méthode retourne maintenant la position BRUTE
        de l'encodeur si disponible. La conversion en azimut réel
        est gérée par SyncManager dans le tracker.
        """
        if self.encoder:
            enc_val = read_encoder_deg(self.encoder)
            if enc_val is not None:
                self.derniere_position_brute = enc_val
                
                # if self.encoder_mode == "relative":
                #     # En mode relatif, on applique l'offset
                #     # Mais attention, l'offset principal est dans SyncManager
                #     return wrap_deg(enc_val - self.encoder_offset)
                # else:
                #     # Mode absolu : retour direct
                return wrap_deg(enc_val)
        
        # Fallback position logicielle
        return self.dome_az_soft

    def get_raw_encoder_position(self) -> Optional[float]:
        """
        NOUVEAU: Retourne la position brute de l'encodeur sans transformation.
        
        Utile pour la synchronisation et le debug.
        """
        if self.encoder:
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
    
    def set_offset(self, new_offset: float):
        """
        NOUVEAU: Permet de mettre à jour l'offset depuis l'extérieur.
        
        Utilisé par le tracker après synchronisation.
        
        Args:
            new_offset: Nouvel offset en degrés
        """
        old_offset = self.encoder_offset
        self.encoder_offset = new_offset
        self.logger.info(f"Offset mis à jour: {old_offset:.1f}° → {new_offset:.1f}°")
    
    def get_diagnostics(self) -> dict:
        """
        NOUVEAU: Retourne des informations de diagnostic.
        
        Returns:
            Dict avec toutes les infos utiles pour le debug
        """
        diag = {
            "has_encoder": self.encoder is not None,
            "encoder_mode": self.encoder_mode,
            "encoder_offset": self.encoder_offset,
            "position_reference": self.position_reference,
            "position_logicielle": self.dome_az_soft,
        }
        
        if self.encoder:
            enc_val = self.get_raw_encoder_position()
            diag["encoder_raw"] = enc_val
            diag["encoder_adjusted"] = self.get_current_azimuth()
            diag["derniere_position_brute"] = self.derniere_position_brute
        
        return diag
    
    def validate_encoder_health(self) -> Tuple[bool, str]:
        """
        NOUVEAU: Vérifie que l'encodeur fonctionne correctement.
        
        Returns:
            Tuple (is_healthy, message)
        """
        if not self.encoder:
            return True, "Mode logiciel (pas d'encodeur)"
        
        # Essayer de lire l'encodeur
        enc_val = read_encoder_deg(self.encoder)
        
        if enc_val is None:
            return False, "❌ Impossible de lire l'encodeur"
        
        # Vérifier que la valeur est dans la plage attendue
        if not (0 <= enc_val < 360):
            return False, f"❌ Valeur encodeur hors limites: {enc_val}°"
        
        # Si on a une position précédente, vérifier la cohérence
        if self.derniere_position_brute is not None:
            delta = abs(enc_val - self.derniere_position_brute)
            # Gérer le passage par 0°
            if delta > 180:
                delta = 360 - delta
            
            # Alerte si mouvement trop important (>90° d'un coup)
            if delta > 90:
                return False, f"⚠️ Saut encodeur détecté: {delta:.1f}°"
        
        return True, f"✅ Encodeur OK: {enc_val:.1f}°"
