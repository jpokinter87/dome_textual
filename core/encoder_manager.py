"""
Gestionnaire d'encodeur magnétique EMS22A pour la coupole.
Version simplifiée pour le système de suivi refactorisé.
Communication SPI, encodeur 10 bits.
"""

import logging
import math

try:
    import spidev

    SPI_AVAILABLE = True
except ImportError:
    SPI_AVAILABLE = False
    spidev = None


class EncoderManager:
    """
    Gestionnaire pour l'encodeur magnétique EMS22A.

    L'EMS22A est un encodeur magnétique 10 bits communiquant en SPI.
    Il fournit une position absolue sur 360° avec une résolution de ~0.35°.
    """

    # Configuration SPI
    SPI_BUS = 0
    SPI_DEVICE = 0
    SPI_SPEED_HZ = 1_000_000
    SPI_MODE = 0b00

    # Configuration mécanique (de votre ancien fichier)
    WHEEL_DIAMETER_MM = 50.0
    RING_DIAMETER_MM = 2303.0
    COUNTS_PER_REV = 1024  # 10 bits
    CALIBRATION_FACTOR = 0.031354

    def __init__(self):
        """Initialise le gestionnaire d'encodeur EMS22A."""
        self.logger = logging.getLogger("EncoderManager")

        if not SPI_AVAILABLE:
            raise ImportError(
                "Le module spidev est requis pour l'encodeur EMS22A. "
                "Installez-le avec: pip install spidev"
            )

        self.spi = None
        self.running = False

        # Calcul de l'angle par count
        wheel_circ = math.pi * self.WHEEL_DIAMETER_MM
        ring_circ = math.pi * self.RING_DIAMETER_MM
        self.base_angle_per_count = (wheel_circ / ring_circ) * 360.0 / self.COUNTS_PER_REV

        # État pour le mode relatif
        self.last_raw = 0
        self.angle_offset = 0.0

    def start(self):
        """
        Démarre la communication SPI avec l'encodeur.

        Raises:
            RuntimeError: Si l'ouverture du SPI échoue
        """
        try:
            self.spi = spidev.SpiDev()
            self.spi.open(self.SPI_BUS, self.SPI_DEVICE)
            self.spi.max_speed_hz = self.SPI_SPEED_HZ
            self.spi.mode = self.SPI_MODE
            self.running = True

            # Initialiser la première lecture
            self.last_raw = self.read_raw()

            self.logger.info(
                f"Encodeur EMS22A démarré sur SPI bus {self.SPI_BUS}, "
                f"device {self.SPI_DEVICE}"
            )

            # Test de lecture
            try:
                pos = self.get_position()
                self.logger.info(f"✓ Encodeur EMS22A opérationnel (position: {pos:.2f}°)")
            except Exception as e:
                self.logger.warning(f"Encodeur présent mais lecture échouée: {e}")

        except Exception as e:
            self.running = False
            raise RuntimeError(
                f"Impossible d'ouvrir le SPI {self.SPI_BUS}.{self.SPI_DEVICE}: {e}"
            ) from e

    def stop(self):
        """Arrête la communication SPI et libère les ressources."""
        self.running = False
        if self.spi:
            try:
                self.spi.close()
                self.logger.info("Encodeur EMS22A arrêté")
            except Exception as e:
                self.logger.error(f"Erreur lors de la fermeture du SPI: {e}")
            finally:
                self.spi = None

    def read_raw(self) -> int:
        """
        Lit la valeur brute 10 bits de l'encodeur.

        Returns:
            Valeur brute (0-1023)

        Raises:
            RuntimeError: Si l'encodeur n'est pas démarré
            IOError: Si la lecture SPI échoue
        """
        if not self.running or self.spi is None:
            raise RuntimeError("L'encodeur n'est pas démarré. Appelez start() d'abord.")

        try:
            # Lecture SPI : 2 octets, masque 10 bits
            data = self.spi.xfer2([0x00, 0x00])
            raw_value = ((data[0] << 8) | data[1]) & 0x03FF
            return raw_value

        except Exception as e:
            raise IOError(f"Erreur de lecture SPI de l'encodeur: {e}") from e

    def get_position(self) -> float:
        """
        Lit la position actuelle de l'encodeur.

        Cette méthode retourne la position ABSOLUE de l'encodeur (0-360°)
        en utilisant directement la valeur brute convertie.

        Returns:
            Position en degrés (0.0 à 360.0)

        Raises:
            RuntimeError: Si l'encodeur n'est pas démarré
            IOError: Si la lecture SPI échoue
        """
        raw = self.read_raw()

        # Convertir en degrés (0-1023 → 0-360°)
        # Sans utiliser la calibration mécanique complexe
        angle_deg = (raw / 1024.0) * 360.0

        return angle_deg

    def get_position_with_calibration(self) -> float:
        """
        Lit la position avec calibration mécanique (roue/couronne).

        Utilise les paramètres mécaniques (diamètre roue, couronne)
        et le facteur de calibration pour une position plus précise.

        Returns:
            Position calibrée en degrés (0.0 à 360.0)
        """
        raw = self.read_raw()

        # Appliquer la calibration mécanique
        angle_deg = raw * self.base_angle_per_count * self.CALIBRATION_FACTOR

        # Appliquer l'offset si nécessaire
        angle_deg = (angle_deg + self.angle_offset) % 360.0

        return angle_deg

    def set_offset(self, offset_deg: float):
        """
        Définit un offset pour la position.

        Utile pour synchroniser la position de l'encodeur avec
        la position réelle connue de la coupole.

        Args:
            offset_deg: Offset en degrés à appliquer
        """
        self.angle_offset = offset_deg % 360.0
        self.logger.info(f"Offset encodeur défini à {self.angle_offset:.2f}°")

    def reset_offset(self):
        """Réinitialise l'offset à zéro."""
        self.angle_offset = 0.0
        self.logger.info("Offset encodeur réinitialisé")

    def get_raw_position(self) -> int:
        """
        Alias pour read_raw() pour compatibilité.

        Returns:
            Valeur brute 10 bits (0-1023)
        """
        return self.read_raw()

    def close(self):
        """Alias pour stop() pour compatibilité."""
        self.stop()


# Test si exécuté directement
if __name__ == "__main__":
    import time

    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    print("\n" + "=" * 60)
    print("TEST DE L'ENCODEUR MAGNÉTIQUE EMS22A")
    print("=" * 60 + "\n")

    try:
        encoder = EncoderManager()
        encoder.start()

        print("Lecture de 10 positions...\n")
        for i in range(10):
            pos = encoder.get_position()
            pos_calib = encoder.get_position_with_calibration()
            raw = encoder.get_raw_position()

            print(f"  Position {i + 1}:")
            print(f"    Raw: {raw:4d}")
            print(f"    Simple: {pos:6.2f}°")
            print(f"    Calibrée: {pos_calib:6.2f}°")
            print()
            time.sleep(0.5)

        # Test avec offset
        print("Test avec offset de 90°...")
        encoder.set_offset(90.0)
        pos_offset = encoder.get_position_with_calibration()
        print(f"  Position avec offset: {pos_offset:.2f}°\n")

        encoder.stop()
        print("✓ Test terminé avec succès")

    except ImportError as e:
        print(f"\n✗ Erreur d'import: {e}")
        print("   Installez spidev avec: pip install spidev")
    except Exception as e:
        print(f"\n✗ Erreur: {e}")