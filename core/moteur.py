"""
Contrôleur du moteur pas-à-pas de la coupole.
Support Raspberry Pi 1-4 (RPi.GPIO) et Raspberry Pi 5 (lgpio).
"""

import time
import logging
from typing import Optional

# Tentative d'import des bibliothèques GPIO
GPIO_LIB = None
gpio_handle = None

try:
    import lgpio

    GPIO_LIB = "lgpio"
except ImportError:
    try:
        import RPi.GPIO as GPIO

        GPIO_LIB = "RPi.GPIO"
    except ImportError:
        GPIO_LIB = None


class MoteurCoupole:
    """
    Contrôleur pour moteur pas-à-pas de la coupole.
    Compatible Raspberry Pi 1-5.
    """

    # Pins GPIO (numérotation BCM)
    DIR = 17  # Pin de direction
    STEP = 18  # Pin de step

    # Configuration moteur
    STEPS_PER_REV = 200  # Pas par tour moteur (1.8° par pas)
    MICROSTEPS = 4  # Microstepping (driver)

    def __init__(self, gear_ratio: float = 2230.0):
        """
        Initialise le contrôleur moteur.

        Args:
            gear_ratio: Ratio de réduction (steps moteur pour 1 tour coupole)
        """
        self.logger = logging.getLogger("MoteurCoupole")

        if GPIO_LIB is None:
            raise RuntimeError(
                "Aucune bibliothèque GPIO disponible. "
                "Installez lgpio (Pi 5) ou RPi.GPIO (Pi 1-4)"
            )

        self.gear_ratio = gear_ratio
        self.steps_per_dome_revolution = int(self.STEPS_PER_REV * self.MICROSTEPS * gear_ratio)

        self.gpio_lib = GPIO_LIB
        self.gpio_handle = None
        self.direction_actuelle = 1

        # Initialiser les GPIO selon la bibliothèque disponible
        self._init_gpio()

        self.logger.info(
            f"Moteur initialisé ({self.gpio_lib}) - "
            f"Steps/tour coupole: {self.steps_per_dome_revolution}"
        )

    def _init_gpio(self):
        """Initialise les GPIO selon la bibliothèque disponible."""
        global gpio_handle

        if self.gpio_lib == "lgpio":
            # Raspberry Pi 5 avec lgpio
            try:
                import lgpio
                # Ouvrir le chip GPIO (chip 4 sur Pi 5, chip 0 sur Pi 1-4)
                try:
                    self.gpio_handle = lgpio.gpiochip_open(4)  # Pi 5
                except:
                    self.gpio_handle = lgpio.gpiochip_open(0)  # Fallback Pi 1-4

                gpio_handle = self.gpio_handle

                # Configurer les pins en sortie
                lgpio.gpio_claim_output(self.gpio_handle, self.DIR)
                lgpio.gpio_claim_output(self.gpio_handle, self.STEP)

                # État initial
                lgpio.gpio_write(self.gpio_handle, self.DIR, 0)
                lgpio.gpio_write(self.gpio_handle, self.STEP, 0)

                self.logger.info(f"GPIO initialisé avec lgpio (handle={self.gpio_handle})")

            except Exception as e:
                self.logger.error(f"Erreur init lgpio: {e}")
                raise

        elif self.gpio_lib == "RPi.GPIO":
            # Raspberry Pi 1-4 avec RPi.GPIO
            try:
                GPIO.setmode(GPIO.BCM)
                GPIO.setwarnings(False)

                # Configurer les pins
                GPIO.setup(self.DIR, GPIO.OUT)
                GPIO.setup(self.STEP, GPIO.OUT)

                # État initial
                GPIO.output(self.DIR, GPIO.LOW)
                GPIO.output(self.STEP, GPIO.LOW)

                self.gpio_handle = GPIO  # Stocker la référence au module

                self.logger.info("GPIO initialisé avec RPi.GPIO")

            except Exception as e:
                self.logger.error(f"Erreur init RPi.GPIO: {e}")
                raise

    def definir_direction(self, direction: int):
        """
        Définit la direction de rotation.

        Args:
            direction: 1 pour horaire, -1 pour anti-horaire
        """
        self.direction_actuelle = 1 if direction >= 0 else -1

        if self.gpio_lib == "lgpio":
            import lgpio
            lgpio.gpio_write(self.gpio_handle, self.DIR, 1 if self.direction_actuelle == 1 else 0)

        elif self.gpio_lib == "RPi.GPIO":
            self.gpio_handle.output(self.DIR,
                                    self.gpio_handle.HIGH if self.direction_actuelle == 1 else self.gpio_handle.LOW)

    def faire_un_pas(self, delai: float = 0.0015):
        """
        Fait faire un pas au moteur.

        Args:
            delai: Délai en secondes entre les impulsions (défaut 1.5ms)
        """
        if self.gpio_handle is None:
            raise RuntimeError("GPIO non initialisé")

        # Délai minimum pour stabilité
        delai = max(delai, 0.001)  # Minimum 1ms

        if self.gpio_lib == "lgpio":
            import lgpio
            # Impulsion STEP
            lgpio.gpio_write(self.gpio_handle, self.STEP, 1)
            time.sleep(delai / 2)
            lgpio.gpio_write(self.gpio_handle, self.STEP, 0)
            time.sleep(delai / 2)

        elif self.gpio_lib == "RPi.GPIO":
            # Impulsion STEP
            self.gpio_handle.output(self.STEP, self.gpio_handle.HIGH)
            time.sleep(delai / 2)
            self.gpio_handle.output(self.STEP, self.gpio_handle.LOW)
            time.sleep(delai / 2)

    def rotation(self, angle_deg: float, vitesse: float = 0.0015):
        """
        Fait tourner la coupole d'un angle donné.

        Args:
            angle_deg: Angle en degrés (positif = horaire, négatif = anti-horaire)
            vitesse: Délai entre les pas en secondes
        """
        # Définir la direction
        self.definir_direction(1 if angle_deg >= 0 else -1)

        # Calculer le nombre de pas
        deg_per_step = 360.0 / self.steps_per_dome_revolution
        steps = int(abs(angle_deg) / deg_per_step)

        self.logger.info(f"Rotation de {angle_deg:.2f}° ({steps} pas)")

        # Exécuter les pas
        for i in range(steps):
            self.faire_un_pas(vitesse)

            # Log progression tous les 1000 pas
            if (i + 1) % 1000 == 0:
                progress = (i + 1) / steps * 100
                self.logger.debug(f"Progression: {progress:.1f}%")

    def nettoyer(self):
        """Nettoie les ressources GPIO."""
        if self.gpio_handle is None:
            return

        try:
            if self.gpio_lib == "lgpio":
                import lgpio
                # Mettre les pins à 0
                try:
                    lgpio.gpio_write(self.gpio_handle, self.DIR, 0)
                    lgpio.gpio_write(self.gpio_handle, self.STEP, 0)
                except:
                    pass

                # Fermer le handle
                lgpio.gpiochip_close(self.gpio_handle)
                self.logger.info("GPIO nettoyé (lgpio)")

            elif self.gpio_lib == "RPi.GPIO":
                # Nettoyer les pins
                self.gpio_handle.cleanup([self.DIR, self.STEP])
                self.logger.info("GPIO nettoyé (RPi.GPIO)")

        except Exception as e:
            self.logger.error(f"Erreur nettoyage GPIO: {e}")

        finally:
            self.gpio_handle = None


# Singleton pour éviter les conflits GPIO
_moteur_instance: Optional[MoteurCoupole] = None


def get_moteur_instance(gear_ratio: float = 2230.0) -> MoteurCoupole:
    """
    Retourne l'instance unique du moteur (singleton).

    Args:
        gear_ratio: Ratio de réduction

    Returns:
        Instance unique de MoteurCoupole
    """
    global _moteur_instance

    if _moteur_instance is None:
        _moteur_instance = MoteurCoupole(gear_ratio)

    return _moteur_instance


def cleanup_moteur():
    """Nettoie l'instance singleton du moteur."""
    global _moteur_instance

    if _moteur_instance is not None:
        _moteur_instance.nettoyer()
        _moteur_instance = None


# Test si exécuté directement
if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    print("\n" + "=" * 60)
    print("TEST DU MOTEUR COUPOLE")
    print("=" * 60 + "\n")

    print(f"Bibliothèque GPIO détectée: {GPIO_LIB}\n")

    if GPIO_LIB is None:
        print("✗ Aucune bibliothèque GPIO disponible")
        print("  Installez lgpio (Pi 5) ou RPi.GPIO (Pi 1-4)")
        exit(1)

    try:
        moteur = MoteurCoupole()

        print("Test 1: 10 pas horaire")
        moteur.definir_direction(1)
        for i in range(10):
            moteur.faire_un_pas(0.01)
            print(f"  Pas {i + 1}/10")

        print("\nTest 2: 10 pas anti-horaire")
        moteur.definir_direction(-1)
        for i in range(10):
            moteur.faire_un_pas(0.01)
            print(f"  Pas {i + 1}/10")

        print("\n✓ Tests terminés avec succès")

        moteur.nettoyer()

    except Exception as e:
        print(f"\n✗ Erreur: {e}")
        import traceback

        traceback.print_exc()


# """
# Contrôleur pour le moteur pas à pas - VERSION SINGLETON CORRIGÉE
# """
# import time
#
# from core.system_diagnostics import diagnostics
#
#
#
# class MoteurCoupole:
#     """Contrôleur moteur avec pattern Singleton pour GPIO"""
#
#     # ✅ VARIABLES DE CLASSE SINGLETON
#     _gpio_instance = None
#     _gpio_initialized = False
#     _pins_configured = False
#
#     def __init__(self,
#                  dir_pin: int = 17,
#                  step_pin: int = 18,
#                  ms1_pin: int = 27,
#                  ms2_pin: int = 22,
#                  steps_per_revolution: int = 200,
#                  microstepping: int = 4,
#                  gear_ratio: float = None) -> None:
#         """Initialise le contrôleur avec Singleton GPIO."""
#
#         # Configuration des pins
#         self.DIR = dir_pin
#         self.STEP = step_pin
#         self.MS1 = ms1_pin
#         self.MS2 = ms2_pin
#
#         # Paramètres moteur
#         self.steps_per_revolution = steps_per_revolution
#         self.microstepping = microstepping
#
#         # ✅ CHARGER LA VRAIE VALEUR SI AUCUNE N'EST FOURNIE
#         if gear_ratio is None:
#             from core.config import MOTOR_GEAR_RATIO
#             self.gear_ratio = MOTOR_GEAR_RATIO
#             print(f"🔧 Gear ratio chargé depuis config: {self.gear_ratio}")
#         else:
#             self.gear_ratio = gear_ratio
#             print(f"🔧 Gear ratio fourni: {self.gear_ratio}")
#
#         # ✅ RECALCULER AVEC LA BONNE VALEUR
#         self.steps_per_dome_revolution = int(steps_per_revolution * microstepping * self.gear_ratio)
#
#         # État
#         self.position_actuelle = 0
#         self.direction = 1
#         self.vitesse = 0.0
#         self.en_mouvement = False
#         self.stop_requested = False
#
#         # # ✅ INITIALISATION SINGLETON
#         # if not MoteurCoupole._gpio_initialized:
#         #     self._initialize_gpio_singleton()
#         MoteurCoupole._gpio_initialized = True
#
#         # Utiliser l'instance partagée
#         self.gpio = MoteurCoupole._gpio_instance
#
#         print(f"🔧 === MOTEUR COUPOLE SINGLETON ===")
#         print(f"🔧 Pins: DIR={dir_pin}, STEP={step_pin}")
#         print(f"🔧 Config: {steps_per_revolution} pas/tour × {microstepping}")
#         print(f"🔧 Gear ratio RÉEL utilisé: {self.gear_ratio}")  # ✅ Debug
#         print(f"🔧 Steps par tour coupole: {self.steps_per_dome_revolution}")
#
#         # Logger la config au démarrage
#         diagnostics.log_motor_operation(
#             "init",
#             gear_ratio=self.gear_ratio,
#             steps_per_dome_rev=self.steps_per_dome_revolution
#         )
#
#         print(f"🔧 [DIAGNOSTIC] Gear ratio: {self.gear_ratio}")
#         print(f"🔧 [DIAGNOSTIC] Steps/tour: {self.steps_per_dome_revolution}")
#
#
#     # @classmethod
#     # def _initialize_gpio_singleton(cls):
#     #     """Initialise GPIO une seule fois pour toutes les instances."""
#     #     print("🔧 Initialisation GPIO Singleton...")
#     #
#     #     try:
#     #         # ✅ IMPORT DYNAMIQUE DU BON GPIO
#     #         from core.utils.gpio_manager import GPIO, get_gpio_mode
#     #
#     #         mode = get_gpio_mode()
#     #         print(f"🔧 Mode GPIO détecté: {mode}")
#     #
#     #         # Configuration GPIO
#     #         GPIO.setmode(GPIO.BCM)
#     #         GPIO.setup(17, GPIO.OUT)  # DIR
#     #         GPIO.setup(18, GPIO.OUT)  # STEP
#     #         GPIO.setup(27, GPIO.OUT)  # MS1
#     #         GPIO.setup(22, GPIO.OUT)  # MS2
#     #
#     #         # Sauvegarder l'instance
#     #         cls._gpio_instance = GPIO
#     #         cls._pins_configured = True
#     #
#     #         print(f"✅ GPIO Singleton initialisé avec {mode}")
#     #
#     #         # Configuration microstepping par défaut
#     #         GPIO.output(27, 0)  # MS1
#     #         GPIO.output(22, 1)  # MS2 (1/4 microstepping)
#     #
#     #         print("✅ Microstepping configuré (1/4)")
#     #
#     #     except Exception as e:
#     #         print(f"❌ Erreur initialisation GPIO Singleton: {e}")
#     #         raise
#
#     def definir_direction(self, sens: int) -> None:
#         """Définit la direction sans reconfiguration GPIO."""
#         self.direction = sens
#         try:
#             if sens > 0:
#                 self.gpio.output(self.DIR, 1)
#                 print("🔥 Direction HORAIRE")
#             else:
#                 self.gpio.output(self.DIR, 0)
#                 print("🔥 Direction ANTI-HORAIRE")
#         except Exception as e:
#             print(f"⚠️ Erreur direction: {e}")
#
#
#     def faire_un_pas(self, delai: float = 0.01) -> None:
#         """Effectue un pas sans fuite mémoire."""
#         try:
#             # ✅ SÉCURITÉ DÉLAI
#             delai = max(delai, 0.001)  # Minimum 1ms
#
#             # Pas moteur
#             self.gpio.output(self.STEP, 1)
#             time.sleep(delai / 2)  # Délai partagé
#             self.gpio.output(self.STEP, 0)
#             time.sleep(delai / 2)
#
#             # Mise à jour position (sans allocation mémoire excessive)
#             self.position_actuelle += self.direction
#             if self.position_actuelle >= self.steps_per_dome_revolution:
#                 self.position_actuelle -= self.steps_per_dome_revolution
#             elif self.position_actuelle < 0:
#                 self.position_actuelle += self.steps_per_dome_revolution
#
#         except Exception as e:
#             print(f"❌ Erreur pas moteur: {e}")
#             raise  # Re-lancer pour gestion niveau supérieur
#
#     def definir_vitesse(self, vitesse_tours_par_jour: float) -> None:
#         """Définit la vitesse de rotation."""
#         self.vitesse = vitesse_tours_par_jour
#
#     def correction_rapide(self, degrees: float, direction: int = 1) -> bool:
#         """
#         Effectue une rotation rapide pour correction.
#
#         Args:
#             degrees: Nombre de degrés à parcourir
#             direction: 1 pour horaire, -1 pour anti-horaire
#
#         Returns:
#             bool: True si succès
#         """
#
#         # LOG DIAGNOSTIC
#         diagnostics.log_motor_operation(
#             "correction_rapide",
#             degrees=degrees,
#             direction=direction,
#             gear_ratio=self.gear_ratio,
#             steps=int(abs(degrees) / 360 * self.steps_per_dome_revolution)
#         )
#
#         # Vérification critique
#         if self.gear_ratio != 2230:
#             print(f"⚠️ ATTENTION: Gear ratio={self.gear_ratio} au lieu de 2230!")
#
#         print(f"\n{'=' * 60}")
#         print(f"🚀 CORRECTION RAPIDE APPELÉE")
#         print(f"📐 Correction de {degrees:.3f}° {'HORAIRE' if direction > 0 else 'ANTI-HORAIRE'}")
#         print(f"📍 Gear ratio : {self.gear_ratio}")
#
#
#         # Calculer le nombre de pas
#         steps_per_dome_rev_fast = int(
#             self.steps_per_revolution *
#             self.microstepping *
#             self.gear_ratio
#         )
#
#         steps_needed = int(abs(degrees) / 360 * steps_per_dome_rev_fast)
#
#         # Délai court pour mouvement rapide (100 µs au lieu de 2ms)
#         # Cela donne une vitesse 20x plus rapide
#         delay = 0.0001  # 0.1ms
#
#         print(f"📊 Pas nécessaires: {steps_needed}")
#         print(f"⏱️ Délai: {delay * 1000:.3f}ms")
#         print(f"⚡ Fréquence: {1 / (delay * 2):.0f} Hz")
#
#         # Estimer la durée
#         duration_estimate = steps_needed * delay * 2
#         print(f"⏳ Durée estimée: {duration_estimate:.1f}s")
#
#         # Sécurité : vérifier que ce n'est pas trop long
#         max_duration = 60  # secondes
#         if duration_estimate > max_duration:
#             print(f"⚠️ Durée trop longue, limitation à {max_duration}s")
#             steps_needed = int(max_duration / (delay * 2))
#
#         # Définir la direction
#         self.definir_direction(direction)
#         sens = "HORAIRE" if direction == 1 else "ANTI-HORAIRE"
#         print(f"direction de correction {direction} - {sens}")
#         print(f"🔄 Convention: 1=Horaire(+Az), -1=Anti-horaire(-Az)")
#
#         # Exécuter la rotation rapide
#         print("🔄 Rotation en cours...")
#         start_time = time.time()
#
#         for i in range(steps_needed):
#             self.gpio.output(self.STEP, 1)
#             time.sleep(delay)
#             self.gpio.output(self.STEP, 0)
#             time.sleep(delay)
#
#             # Mise à jour position
#             self.position_actuelle += direction
#             if self.position_actuelle >= self.steps_per_dome_revolution:
#                 self.position_actuelle -= self.steps_per_dome_revolution
#             elif self.position_actuelle < 0:
#                 self.position_actuelle += self.steps_per_dome_revolution
#
#         # Résultat
#         duration = time.time() - start_time
#         actual_degrees = (steps_needed / steps_per_dome_rev_fast) * 360
#         speed = actual_degrees / duration if duration > 0 else 0
#
#         print(f"✅ Correction terminée:")
#         print(f"✅ Correction terminée: {actual_degrees:.2f}° en {duration:.1f}s ({speed:.1f}°/s)")
#         print(f"{'=' * 60}\n")
#
#         return True
#
#
#     def rotation_continue(self, delai_initial: float = 0.01) -> None:
#         """Rotation continue à la vitesse spécifiée - VERSION ROBUSTE."""
#         self.en_mouvement = True
#         self.stop_requested = False
#
#         print(f"🔄 === ROTATION CONTINUE ROBUSTE ===")
#         print(f"🔄 Vitesse demandée: {self.vitesse:.6f} tours/jour")
#         print(f"🔄 gear_ratio utilisé: {self.gear_ratio}")
#
#         if self.vitesse > 0:
#             # Calcul du délai pour la vitesse sidérale
#             tours_par_seconde = self.vitesse / (24 * 3600)
#             pas_par_seconde = tours_par_seconde * self.steps_per_dome_revolution
#
#             if pas_par_seconde > 0:
#                 delai = 1.0 / pas_par_seconde / 2 # Divisé par 2 car ON+OFF
#             else:
#                 delai = delai_initial
#
#             # ✅ SÉCURITÉS ANTI-CRASH
#             delai = max(delai, 0.001)  # Minimum 1ms
#             delai = min(delai, 60.0)  # Maximum 60s
#
#             # LOG DIAGNOSTIC
#             diagnostics.log_motor_operation(
#                 "suivi_sideral",
#                 speed=self.vitesse,
#                 delay_ms=delai * 1000,
#                 gear_ratio=self.gear_ratio
#             )
#
#             print(f"🔄 Suivi sidéral: {self.vitesse:.6f} tours/jour, délai={delai * 1000:.2f}ms")
#
#             try:
#                 compteur_pas = 0
#                 while not self.stop_requested:
#                     # ✅ VÉRIFICATION PÉRIODIQUE STOP
#                     if compteur_pas % 100 == 0:  # Toutes les 100 itérations
#                         if self.stop_requested:
#                             break
#
#                     # ✅ FAIRE UN PAS AVEC GESTION D'ERREUR
#                     try:
#                         self.faire_un_pas(delai)
#                         compteur_pas += 1
#                     except Exception as e:
#                         print(f"⚠️ Erreur pas {compteur_pas}: {e}")
#                         time.sleep(0.1)  # Pause en cas d'erreur
#
#                     # ✅ LIBÉRATION MÉMOIRE PÉRIODIQUE
#                     if compteur_pas % 1000 == 0:  # Toutes les 1000 itérations
#                         import gc
#                         gc.collect()  # Force garbage collection
#                         print(f"🔄 {compteur_pas} pas effectués")
#
#             except KeyboardInterrupt:
#                 print("🔄 Rotation interrompue par utilisateur")
#             except Exception as e:
#                 print(f"⚠️ Erreur rotation continue: {e}")
#                 import traceback
#                 traceback.print_exc()
#
#         self.en_mouvement = False
#         print("🔄 Rotation terminée")
#
#     def arreter_rotation(self) -> None:
#         """Arrête la rotation."""
#         self.stop_requested = True
#         while self.en_mouvement:
#             time.sleep(0.1)
#
#     @classmethod
#     def nettoyer_singleton(cls) -> None:
#         """Nettoie le Singleton GPIO (pour arrêt application)."""
#         if cls._gpio_instance:
#             try:
#                 cls._gpio_instance.cleanup()
#                 cls._gpio_instance = None
#                 cls._gpio_initialized = False
#                 cls._pins_configured = False
#                 print("✅ GPIO Singleton nettoyé")
#             except Exception as e:
#                 print(f"⚠️ Erreur nettoyage Singleton: {e}")
#
#     def nettoyer(self) -> None:
#         """Nettoie cette instance (sans affecter les autres)."""
#         self.stop_requested = True
#         # Ne pas nettoyer le GPIO partagé
#         print("✅ Instance moteur nettoyée")
#
#     # debug vitesse moteur
#     def debug_vitesse_complete(self):
#         """Debug complet des calculs de vitesse"""
#         print(f"🔧 === DEBUG VITESSE MOTEUR ===")
#         print(f"🔧 gear_ratio actuel: {self.gear_ratio}")
#         print(f"🔧 steps_per_revolution: {self.steps_per_revolution}")
#         print(f"🔧 microstepping: {self.microstepping}")
#         print(f"🔧 steps_per_dome_revolution: {self.steps_per_dome_revolution}")
#
#         # Test avec vitesse sidérale
#         vitesse_test = 15.0 / 360.0  # 0.0417 tours/heure
#         print(f"🔧 Vitesse test: {vitesse_test:.6f} tours/h")
#
#         # Calcul selon votre méthode rotation_continue
#         if vitesse_test > 0:
#             pas_par_seconde = (vitesse_test / 24 / 3600) * self.steps_per_dome_revolution
#             delai = 0.5 / pas_par_seconde if pas_par_seconde > 0 else 0.01
#             print(f"🔧 Pas par seconde calculé: {pas_par_seconde:.8f}")
#             print(f"🔧 Délai calculé: {delai:.8f}s")
#             print(f"🔧 Fréquence: {1 / delai:.2f} Hz")
#
