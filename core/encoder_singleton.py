"""
core/encoder_singleton.py

Singleton pour gérer une instance unique d'encodeur magnétique EMS22A.
"""

import threading
import logging
from typing import Optional


class EncoderSingleton:
    """
    Singleton pour gérer une instance unique d'encodeur EMS22A.

    Cette classe assure qu'une seule instance de l'encodeur est créée
    et partagée dans toute l'application, évitant les conflits d'accès SPI.
    """

    _instance: Optional['EncoderManager'] = None
    _lock = threading.Lock()
    _initialized = False

    @classmethod
    def get_instance(cls):
        """
        Retourne l'instance unique de l'encodeur.

        Returns:
            Instance de EncoderManager

        Raises:
            ImportError: Si le module d'encodeur n'est pas disponible
            RuntimeError: Si l'encodeur ne peut pas être initialisé
        """
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:  # Double-check locking
                    try:
                        from core.encoder_manager import EncoderManager

                        cls._instance = EncoderManager()
                        cls._instance.start()
                        cls._initialized = True

                        logger = logging.getLogger("EncoderSingleton")
                        logger.info("✓ Instance singleton d'encodeur EMS22A créée")

                    except ImportError as e:
                        raise ImportError(
                            f"Module EncoderManager non disponible : {e}"
                        ) from e
                    except Exception as e:
                        raise RuntimeError(
                            f"Impossible d'initialiser l'encodeur : {e}"
                        ) from e

        return cls._instance

    @classmethod
    def cleanup(cls):
        """
        Nettoie l'instance singleton et libère les ressources SPI.

        Cette méthode doit être appelée avant la fermeture de l'application.
        """
        if cls._instance is not None:
            logger = logging.getLogger("EncoderSingleton")
            try:
                cls._instance.stop()
                logger.info("Instance singleton d'encodeur nettoyée")
            except Exception as e:
                logger.error(f"Erreur lors du nettoyage: {e}")
            finally:
                cls._instance = None
                cls._initialized = False

    @classmethod
    def is_initialized(cls) -> bool:
        """
        Vérifie si l'encodeur est initialisé.

        Returns:
            True si l'encodeur est initialisé, False sinon
        """
        return cls._initialized


# """
# core/encoder_singleton.py
#
# Singleton pour gérer une instance unique d'encodeur magnétique.
# """
#
# import threading
# from typing import Optional
#
#
# class EncoderSingleton:
#     """
#     Singleton pour gérer une instance unique d'encodeur.
#
#     Cette classe assure qu'une seule instance de l'encodeur est créée
#     et partagée dans toute l'application, évitant les conflits d'accès I2C.
#     """
#
#     _instance: Optional['EncoderManager'] = None
#     _lock = threading.Lock()
#     _initialized = False
#
#     @classmethod
#     def get_instance(cls):
#         """
#         Retourne l'instance unique de l'encodeur.
#
#         Returns:
#             Instance de l'encodeur magnétique
#
#         Raises:
#             ImportError: Si le module d'encodeur n'est pas disponible
#             RuntimeError: Si l'encodeur ne peut pas être initialisé
#         """
#         if cls._instance is None:
#             with cls._lock:
#                 if cls._instance is None:  # Double-check locking
#                     try:
#                         # Import dynamique pour éviter les erreurs si le module n'existe pas
#                         from core.encoder_manager import EncoderManager
#
#                         cls._instance = EncoderManager()
#                         cls._instance.start()
#                         cls._initialized = True
#                     except ImportError as e:
#                         raise ImportError(
#                             f"Module d'encodeur non disponible : {e}"
#                         ) from e
#                     except Exception as e:
#                         raise RuntimeError(
#                             f"Impossible d'initialiser l'encodeur : {e}"
#                         ) from e
#
#         return cls._instance
#
#     @classmethod
#     def cleanup(cls):
#         """
#         Nettoie l'instance singleton et libère les ressources.
#
#         Cette méthode doit être appelée avant la fermeture de l'application
#         pour garantir une libération propre des ressources I2C.
#         """
#         if cls._instance is not None:
#             try:
#                 cls._instance.stop()
#             except Exception:
#                 pass  # Ignorer les erreurs lors du nettoyage
#             finally:
#                 cls._instance = None
#                 cls._initialized = False
#
#     @classmethod
#     def is_initialized(cls) -> bool:
#         """
#         Vérifie si l'encodeur est initialisé.
#
#         Returns:
#             True si l'encodeur est initialisé, False sinon
#         """
#         return cls._initialized
#
#
# # # core/encoder_singleton.py
# #
# # import threading
# # from typing import Optional
# # from core.unified_encoder_manager import UnifiedEncoderManager
# #
# # class EncoderSingleton:
# #     """Singleton pour gérer une instance unique d'encodeur."""
# #
# #     _instance: Optional['UnifiedEncoderManager'] = None
# #     _lock = threading.Lock()
# #     _initialized = False
# #
# #     @classmethod
# #     def get_instance(cls) -> UnifiedEncoderManager:
# #         """Retourne l'instance unique de l'encodeur."""
# #         if cls._instance is None:
# #             with cls._lock:
# #                 if cls._instance is None:  # Double-check
# #                     cls._instance = UnifiedEncoderManager()
# #                     cls._instance.start()
# #                     cls._initialized = True
# #         return cls._instance
# #
# #     @classmethod
# #     def cleanup(cls):
# #         """Nettoie l'instance singleton."""
# #         if cls._instance:
# #             cls._instance.stop()
# #             cls._instance = None
# #             cls._initialized = False