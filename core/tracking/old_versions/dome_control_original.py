"""
Contrôle de la position de la coupole (encodeur + moteur).
"""

from typing import Optional
from core.utils.helpers import wrap_deg


def read_encoder_deg(enc) -> Optional[float]:
    """Lit la position de l'encodeur en degrés."""
    try:
        # Utilise get_position() pour une lecture simple
        return float(enc.get_position()) % 360.0
    except Exception:
        return None


class DomePositionTracker:
    """Gère la position de la coupole (encodeur ou logiciel)."""

    def __init__(self, encoder=None, encoder_mode: str = "relative"):
        self.encoder = encoder
        self.encoder_mode = encoder_mode
        self.encoder_offset = 0.0
        self.dome_az_soft = 0.0  # Position logicielle de fallback

    def initialize(self, initial_az: float):
        """
        Initialise la position de la coupole.

        Args:
            initial_az: Azimut initial calculé (avec correction parallaxe)
        """
        if self.encoder:
            enc_val = read_encoder_deg(self.encoder)
            if enc_val is not None:
                if self.encoder_mode == "relative":
                    self.encoder_offset = enc_val - initial_az
                else:
                    self.encoder_offset = 0.0
                return True

        # Fallback: position logicielle
        self.dome_az_soft = wrap_deg(initial_az)
        return False

    def get_current_azimuth(self) -> float:
        """Retourne l'azimut actuel de la coupole."""
        if self.encoder:
            enc_val = read_encoder_deg(self.encoder)
            if enc_val is not None:
                if self.encoder_mode == "relative":
                    return wrap_deg(enc_val - self.encoder_offset)
                else:
                    return wrap_deg(enc_val)

        return self.dome_az_soft

    def update_software_position(self, delta: float):
        """Met à jour la position logicielle après une correction."""
        if not self.encoder:
            self.dome_az_soft = wrap_deg(self.dome_az_soft + delta)