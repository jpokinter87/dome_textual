"""
Module de détection automatique du matériel (Raspberry Pi, encodeur, moteur).
Permet de basculer automatiquement en mode simulation si le matériel n'est pas disponible.
Support Raspberry Pi 5 avec gpiod/lgpio.
"""

import platform
import subprocess
from pathlib import Path
from typing import Tuple, Optional


class HardwareDetector:
    """Détecte la présence du matériel de l'observatoire."""

    @staticmethod
    def is_raspberry_pi() -> bool:
        """
        Détecte si le code s'exécute sur un Raspberry Pi.

        Returns:
            True si sur Raspberry Pi, False sinon
        """
        # Méthode 1: Vérifier le fichier /proc/cpuinfo (spécifique Raspberry Pi)
        cpuinfo_path = Path("/proc/cpuinfo")
        if cpuinfo_path.exists():
            try:
                with open(cpuinfo_path, "r") as f:
                    cpuinfo = f.read().lower()
                    # Recherche de marqueurs Raspberry Pi
                    if "raspberry pi" in cpuinfo or "bcm" in cpuinfo:
                        return True
            except Exception:
                pass

        # Méthode 2: Vérifier le fichier device-tree model
        model_path = Path("/proc/device-tree/model")
        if model_path.exists():
            try:
                with open(model_path, "r") as f:
                    model = f.read().lower()
                    if "raspberry pi" in model:
                        return True
            except Exception:
                pass

        # Méthode 3: Vérifier la plateforme ARM
        machine = platform.machine().lower()
        if machine in ["armv7l", "armv6l", "aarch64"]:
            # C'est probablement un Pi si on est sur ARM et Linux
            if platform.system().lower() == "linux":
                return True

        return False

    @staticmethod
    def check_gpio_available() -> Tuple[bool, Optional[str]]:
        """
        Vérifie si les GPIO sont disponibles (nécessaire pour le moteur).
        Support RPi.GPIO (Pi 1-4) et gpiod/lgpio (Pi 5).

        Returns:
            Tuple (is_available, error_message)
        """
        # Essayer d'abord RPi.GPIO (Pi 1-4)
        try:
            import RPi.GPIO as GPIO
            try:
                GPIO.setmode(GPIO.BCM)
                GPIO.setwarnings(False)
                return True, None
            except RuntimeError as e:
                # GPIO pas accessible mais module présent
                return False, f"Erreur GPIO: {str(e)}"
        except ImportError:
            pass  # Pas grave, on va essayer les autres

        # Essayer lgpio (Raspberry Pi 5)
        try:
            import lgpio
            try:
                # Test simple d'ouverture du chip GPIO
                h = lgpio.gpiochip_open(0)
                lgpio.gpiochip_close(h)
                return True, None
            except Exception as e:
                return False, f"Erreur lgpio: {str(e)}"
        except ImportError:
            pass

        # Essayer gpiod (alternative)
        try:
            import gpiod
            try:
                # Test simple d'accès au chip
                chip = gpiod.Chip('gpiochip0')
                chip.close()
                return True, None
            except Exception as e:
                return False, f"Erreur gpiod: {str(e)}"
        except ImportError:
            pass

        # Vérifier si le device GPIO existe au moins
        gpio_devices = ["/dev/gpiochip0", "/dev/gpiochip4", "/sys/class/gpio"]
        for device in gpio_devices:
            if Path(device).exists():
                return True, "GPIO device présent mais bibliothèque Python manquante"

        return False, "Aucune bibliothèque GPIO disponible (RPi.GPIO, lgpio, gpiod)"

    @staticmethod
    def check_encoder_available() -> Tuple[bool, Optional[str], Optional[float]]:
        """
        Vérifie si l'encodeur magnétique est disponible et fonctionnel.

        Returns:
            Tuple (is_available, error_message, test_position)
        """
        try:
            from core.encoder_singleton import EncoderSingleton

            # Test de lecture
            try:
                encoder = EncoderSingleton.get_instance()
                pos = encoder.get_position()
                if pos is not None:
                    # Vérifier que la position est dans une plage valide
                    if 0 <= pos <= 360:
                        return True, None, float(pos)
                    else:
                        return False, f"Position hors plage: {pos}°", None
                else:
                    return False, "Lecture encodeur retourne None", None
            except Exception as e:
                return False, f"Erreur lecture encodeur: {str(e)}", None

        except ImportError:
            return False, "Module EncoderSingleton non disponible", None
        except Exception as e:
            return False, f"Erreur init encodeur: {str(e)}", None

    @staticmethod
    def check_i2c_devices() -> dict:
        """
        Vérifie la présence de périphériques I2C (utilisés par l'encodeur).

        Returns:
            Dict avec les périphériques I2C détectés
        """
        i2c_info = {
            "i2c_bus_available": False,
            "devices_found": []
        }

        try:
            # Vérifier si i2cdetect est disponible
            result = subprocess.run(
                ["i2cdetect", "-y", "1"],
                capture_output=True,
                text=True,
                timeout=2
            )

            if result.returncode == 0:
                i2c_info["i2c_bus_available"] = True

                # Parser la sortie pour détecter les devices
                lines = result.stdout.split('\n')
                for line in lines:
                    # Chercher les adresses (format: XX où XX est hexa)
                    parts = line.split()
                    for part in parts[1:]:  # Skip première colonne (adresse de ligne)
                        if part != "--" and len(part) == 2:
                            try:
                                addr = int(part, 16)
                                i2c_info["devices_found"].append(f"0x{addr:02X}")
                            except ValueError:
                                pass
        except (subprocess.TimeoutExpired, FileNotFoundError):
            pass

        return i2c_info

    @staticmethod
    def test_motor_pins() -> Tuple[bool, Optional[str]]:
        """
        Test basique de connectivité des pins du moteur (sans activer le moteur).

        Returns:
            Tuple (pins_ok, error_message)
        """
        try:
            from core.moteur import MoteurCoupole

            # Tentative d'initialisation du moteur
            try:
                moteur = MoteurCoupole()
                # Le moteur s'initialise correctement
                # On nettoie immédiatement
                moteur.nettoyer()
                return True, None
            except Exception as e:
                return False, f"Erreur init moteur: {str(e)}"

        except ImportError:
            return False, "Module MoteurCoupole non disponible"
        except Exception as e:
            return False, f"Erreur inconnue: {str(e)}"

    @staticmethod
    def detect_hardware() -> Tuple[bool, dict]:
        """
        Détecte tous les composants matériels disponibles.

        Returns:
            Tuple (is_production_mode, hardware_info)
            - is_production_mode: True si tout le matériel nécessaire est disponible
            - hardware_info: Dict avec les détails de détection
        """
        is_rpi = HardwareDetector.is_raspberry_pi()
        rpi_model = HardwareDetector.get_raspberry_pi_model() if is_rpi else None

        gpio_ok, gpio_error = (False, "Non testé") if not is_rpi else HardwareDetector.check_gpio_available()
        encoder_ok, encoder_error, encoder_pos = HardwareDetector.check_encoder_available()
        motor_ok, motor_error = (False, "Non testé") if not is_rpi else HardwareDetector.test_motor_pins()

        i2c_info = HardwareDetector.check_i2c_devices() if is_rpi else {}

        hardware_info = {
            "raspberry_pi": is_rpi,
            "rpi_model": rpi_model,
            "gpio": gpio_ok,
            "gpio_error": gpio_error,
            "encoder": encoder_ok,
            "encoder_error": encoder_error,
            "encoder_position": encoder_pos,
            "motor": motor_ok,
            "motor_error": motor_error,
            "i2c_bus": i2c_info.get("i2c_bus_available", False),
            "i2c_devices": i2c_info.get("devices_found", []),
            "platform": platform.platform(),
            "machine": platform.machine(),
            "system": platform.system(),
        }

        # Mode production si :
        # - Raspberry Pi détecté
        # - GPIO fonctionnel OU moteur initialisable (car le moteur teste les GPIO)
        # - Encodeur optionnel
        is_production_mode = is_rpi and (gpio_ok or motor_ok)

        return is_production_mode, hardware_info

    @staticmethod
    def get_raspberry_pi_model() -> Optional[str]:
        """
        Détecte le modèle exact du Raspberry Pi.

        Returns:
            Modèle du Raspberry Pi ou None si non détecté
        """
        model_path = Path("/proc/device-tree/model")
        if model_path.exists():
            try:
                with open(model_path, "r") as f:
                    return f.read().strip().replace('\x00', '')
            except Exception:
                pass
        return None

    @staticmethod
    def get_hardware_summary(hardware_info: dict) -> str:
        """
        Génère un résumé textuel détaillé de la détection matérielle.

        Args:
            hardware_info: Dictionnaire retourné par detect_hardware()

        Returns:
            Résumé formaté
        """
        summary = []
        summary.append("╔" + "═" * 78 + "╗")
        summary.append("║" + " " * 25 + "DÉTECTION MATÉRIELLE" + " " * 33 + "║")
        summary.append("╚" + "═" * 78 + "╝")
        summary.append("")

        # Plateforme
        summary.append("PLATEFORME:")
        summary.append(f"  Système:      {hardware_info['system']}")
        summary.append(f"  Architecture: {hardware_info['machine']}")
        summary.append(f"  Détails:      {hardware_info['platform']}")
        summary.append("")

        # Raspberry Pi
        summary.append("RASPBERRY PI:")
        if hardware_info['raspberry_pi']:
            summary.append(f"  Détecté:      ✓ OUI")
            if hardware_info['rpi_model']:
                summary.append(f"  Modèle:       {hardware_info['rpi_model']}")
        else:
            summary.append(f"  Détecté:      ✗ NON")
        summary.append("")

        # GPIO
        summary.append("GPIO:")
        if hardware_info['gpio']:
            summary.append(f"  Disponible:   ✓ OUI")
        else:
            summary.append(f"  Disponible:   ✗ NON")
            if hardware_info['gpio_error']:
                summary.append(f"  Info:         {hardware_info['gpio_error']}")
        summary.append("")

        # I2C
        if hardware_info.get('i2c_bus'):
            summary.append("BUS I2C:")
            summary.append(f"  Disponible:   ✓ OUI")
            if hardware_info.get('i2c_devices'):
                summary.append(f"  Périphériques: {', '.join(hardware_info['i2c_devices'])}")
            summary.append("")

        # Moteur
        summary.append("MOTEUR COUPOLE:")
        if hardware_info['motor']:
            summary.append(f"  Disponible:   ✓ OUI")
        else:
            summary.append(f"  Disponible:   ✗ NON")
            if hardware_info['motor_error']:
                summary.append(f"  Erreur:       {hardware_info['motor_error']}")
        summary.append("")

        # Encodeur
        summary.append("ENCODEUR MAGNÉTIQUE:")
        if hardware_info['encoder']:
            summary.append(f"  Disponible:   ✓ OUI")
            if hardware_info['encoder_position'] is not None:
                summary.append(f"  Position:     {hardware_info['encoder_position']:.2f}°")
        else:
            summary.append(f"  Disponible:   ✗ NON (mode position logicielle)")
            if hardware_info['encoder_error']:
                summary.append(f"  Erreur:       {hardware_info['encoder_error']}")
        summary.append("")

        # Conclusion
        summary.append("─" * 80)
        if hardware_info['raspberry_pi'] and (hardware_info['gpio'] or hardware_info['motor']):
            summary.append("→ MODE PRODUCTION ACTIVÉ")
            summary.append("  Le système peut piloter la coupole physiquement.")
            if not hardware_info['encoder']:
                summary.append("  ⚠️  Encodeur non disponible : utilisation du mode position logicielle")
        else:
            summary.append("→ MODE SIMULATION ACTIVÉ")
            summary.append("  Raisons:")
            if not hardware_info['raspberry_pi']:
                summary.append("    - Raspberry Pi non détecté")
            if not hardware_info['gpio'] and not hardware_info['motor']:
                summary.append("    - GPIO/Moteur non disponible")
            summary.append("  Le système fonctionnera en mode développement (moteur et encodeur simulés).")
        summary.append("─" * 80)

        return "\n".join(summary)

    @staticmethod
    def save_detection_report(hardware_info: dict, filepath: str = "logs/hardware_detection.txt"):
        """
        Sauvegarde un rapport de détection dans un fichier.

        Args:
            hardware_info: Dictionnaire retourné par detect_hardware()
            filepath: Chemin du fichier de rapport
        """
        try:
            import time
            Path(filepath).parent.mkdir(parents=True, exist_ok=True)

            with open(filepath, "w", encoding="utf-8") as f:
                f.write(f"Rapport de détection matérielle\n")
                f.write(f"Date: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.write("\n")
                f.write(HardwareDetector.get_hardware_summary(hardware_info))
                f.write("\n\n")
                f.write("Détails complets (format JSON):\n")

                import json
                # Convertir les valeurs non-sérialisables
                info_copy = hardware_info.copy()
                for key, value in info_copy.items():
                    if value is None:
                        info_copy[key] = "null"

                f.write(json.dumps(info_copy, indent=2, ensure_ascii=False))

            return True
        except Exception as e:
            print(f"Erreur sauvegarde rapport: {e}")
            return False


# Test rapide si exécuté directement
if __name__ == "__main__":
    print("\n" + "="*80)
    print("TEST DE DÉTECTION MATÉRIELLE")
    print("="*80 + "\n")

    is_prod, hw_info = HardwareDetector.detect_hardware()

    print(HardwareDetector.get_hardware_summary(hw_info))
    print()

    # Sauvegarde du rapport
    if HardwareDetector.save_detection_report(hw_info):
        print("✓ Rapport sauvegardé dans logs/hardware_detection.txt")

    print(f"\nRésultat: Mode {'PRODUCTION' if is_prod else 'SIMULATION'}")