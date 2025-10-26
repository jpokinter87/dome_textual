#!/usr/bin/env python3
"""
Gestionnaire de synchronisation pour le système de suivi de coupole.
VERSION FINALE CORRIGÉE

Ce module gère:
- La synchronisation initiale entre télescope et coupole
- Le calcul et maintien de l'offset de référence
- La conversion entre positions absolues et relatives
- La validation des mouvements
"""

import math
import json
import logging
from datetime import datetime
from typing import Dict, Optional, Tuple
from dataclasses import dataclass, asdict


@dataclass
class PositionData:
    """Structure pour stocker les données de position."""
    timestamp: str
    azimut_objet: float  # Azimut céleste de l'objet
    altitude_objet: float  # Altitude de l'objet
    azimut_telescope: float  # Azimut réel du télescope (depuis monture)
    position_encodeur: float  # Position brute de l'encodeur coupole
    correction_parallaxe: float  # Correction de parallaxe calculée
    offset_systeme: float  # Offset système (encodeur - telescope)
    position_coupole_cible: float  # Position cible pour la coupole


class SyncManager:
    """
    Gestionnaire de synchronisation entre télescope et coupole.
    
    Ce gestionnaire maintient la cohérence entre:
    - Les coordonnées célestes calculées
    - La position réelle du télescope
    - La position de l'encodeur de la coupole
    """
    
    def __init__(self, config_file: str = "sync_config.json"):
        """
        Args:
            config_file: Fichier de configuration pour sauvegarder les paramètres
        """
        self.config_file = config_file
        self.logger = logging.getLogger(__name__)
        
        # Paramètres de synchronisation
        self.offset_encodeur: Optional[float] = None
        self.offset_azimut: Optional[float] = None
        self.position_reference: Optional[PositionData] = None
        self.derniere_position: Optional[PositionData] = None
        
        # Limites et seuils
        self.limite_mouvement_max = 180.0  # Mouvement max en degrés
        self.seuil_alarme = 45.0  # Seuil d'alarme pour grands mouvements
        
        # Charger la configuration si elle existe
        self.charger_config()
    
    def synchroniser_initial(
        self,
        azimut_telescope_reel: float,
        position_encodeur_actuelle: float,
        azimut_objet_calcule: float,
        altitude_objet: float,
        correction_parallaxe: float
    ) -> Dict:
        """
        Effectue la synchronisation initiale au démarrage du suivi.
        
        Cette méthode doit être appelée quand:
        1. L'utilisateur a pointé manuellement le télescope sur l'objet
        2. L'utilisateur a centré manuellement la coupole sur le télescope
        3. L'utilisateur démarre le suivi automatique
        
        Args:
            azimut_telescope_reel: Azimut réel du télescope (lu sur la monture)
            position_encodeur_actuelle: Position actuelle de l'encodeur
            azimut_objet_calcule: Azimut de l'objet calculé par le logiciel
            altitude_objet: Altitude de l'objet
            correction_parallaxe: Correction de parallaxe calculée
            
        Returns:
            Dictionnaire avec les paramètres de synchronisation
        """
        # Calculer l'offset entre le télescope réel (avec correction) et l'encodeur
        # L'encodeur doit pointer vers: azimut_telescope + correction_parallaxe
        position_theorique_coupole = azimut_telescope_reel + correction_parallaxe
        self.offset_encodeur = position_encodeur_actuelle - position_theorique_coupole
        
        # Calculer l'offset entre l'azimut calculé et l'azimut réel
        self.offset_azimut = azimut_telescope_reel - azimut_objet_calcule
        
        # Normaliser les offsets entre -180 et +180
        self.offset_encodeur = self._normaliser_angle(self.offset_encodeur)
        self.offset_azimut = self._normaliser_angle(self.offset_azimut)
        
        # Créer la position de référence
        self.position_reference = PositionData(
            timestamp=datetime.now().isoformat(),
            azimut_objet=azimut_objet_calcule,
            altitude_objet=altitude_objet,
            azimut_telescope=azimut_telescope_reel,
            position_encodeur=position_encodeur_actuelle,
            correction_parallaxe=correction_parallaxe,
            offset_systeme=self.offset_encodeur,
            position_coupole_cible=position_encodeur_actuelle
        )
        
        # Sauvegarder la configuration
        self.sauvegarder_config()
        
        # Log de la synchronisation
        self.logger.info(f"✅ Synchronisation initiale effectuée:")
        self.logger.info(f"  - Azimut télescope réel: {azimut_telescope_reel:.1f}°")
        self.logger.info(f"  - Correction parallaxe: {correction_parallaxe:.2f}°")
        self.logger.info(f"  - Position théorique coupole: {position_theorique_coupole:.1f}°")
        self.logger.info(f"  - Position encodeur actuelle: {position_encodeur_actuelle:.1f}°")
        self.logger.info(f"  - Offset encodeur: {self.offset_encodeur:+.1f}°")
        self.logger.info(f"  - Offset azimut: {self.offset_azimut:+.1f}°")
        
        return {
            "offset_encodeur": self.offset_encodeur,
            "offset_azimut": self.offset_azimut,
            "position_reference": asdict(self.position_reference),
            "status": "synchronized"
        }
    
    def calculer_position_cible(
        self,
        azimut_objet: float,
        altitude_objet: float,
        correction_parallaxe: float,
        utiliser_offset_azimut: bool = True
    ) -> Tuple[float, Dict]:
        """
        Calcule la position cible pour la coupole.
        
        Args:
            azimut_objet: Azimut calculé de l'objet céleste
            altitude_objet: Altitude de l'objet
            correction_parallaxe: Correction de parallaxe à appliquer
            utiliser_offset_azimut: Si True, applique l'offset d'azimut
            
        Returns:
            Tuple (position_cible, infos_debug)
        """
        if self.offset_encodeur is None:
            raise ValueError("❌ Synchronisation non effectuée! Appelez synchroniser_initial() d'abord.")
        
        # Appliquer l'offset d'azimut si demandé
        if utiliser_offset_azimut and self.offset_azimut is not None:
            azimut_telescope = azimut_objet + self.offset_azimut
        else:
            azimut_telescope = azimut_objet
        
        # Calculer la position cible avec correction de parallaxe et offset
        position_cible = azimut_telescope + correction_parallaxe + self.offset_encodeur
        
        # Normaliser entre 0 et 360
        while position_cible < 0:
            position_cible += 360
        while position_cible >= 360:
            position_cible -= 360
        
        # Créer les infos de debug
        infos = {
            "azimut_objet": azimut_objet,
            "azimut_telescope": azimut_telescope,
            "correction_parallaxe": correction_parallaxe,
            "offset_encodeur": self.offset_encodeur,
            "offset_azimut": self.offset_azimut,
            "position_cible": position_cible,
            "timestamp": datetime.now().isoformat()
        }
        
        # Mettre à jour la dernière position
        self.derniere_position = PositionData(
            timestamp=infos["timestamp"],
            azimut_objet=azimut_objet,
            altitude_objet=altitude_objet,
            azimut_telescope=azimut_telescope,
            position_encodeur=position_cible,
            correction_parallaxe=correction_parallaxe,
            offset_systeme=self.offset_encodeur,
            position_coupole_cible=position_cible
        )
        
        return position_cible, infos
    
    def valider_mouvement(
        self,
        position_actuelle: float,
        position_cible: float,
        force: bool = False
    ) -> Tuple[bool, str, float]:
        """
        Valide qu'un mouvement est sûr avant de l'exécuter.
        
        Args:
            position_actuelle: Position actuelle de la coupole
            position_cible: Position cible calculée
            force: Si True, ignore les limites de sécurité
            
        Returns:
            Tuple (est_valide, message, amplitude_mouvement)
        """
        # Calculer l'amplitude du mouvement par le chemin le plus court
        delta = position_cible - position_actuelle
        
        # Normaliser pour trouver le chemin le plus court
        while delta > 180:
            delta -= 360
        while delta < -180:
            delta += 360
            
        amplitude = abs(delta)
        
        # Vérifier les limites
        if not force:
            if amplitude > self.limite_mouvement_max:
                return (
                    False, 
                    f"❌ Mouvement trop important: {amplitude:.1f}° > {self.limite_mouvement_max:.1f}°",
                    amplitude
                )
            
            if amplitude > self.seuil_alarme:
                message = f"⚠️ Grand mouvement détecté: {amplitude:.1f}°"
                self.logger.warning(message)
                # On permet le mouvement mais avec avertissement
                return (True, message, amplitude)
        
        # Mouvement normal
        if amplitude > 1.0:
            message = f"✅ Mouvement validé: {amplitude:.1f}° ({self._direction_mouvement(delta)})"
        else:
            message = f"✅ Ajustement mineur: {amplitude:.2f}°"
        
        return (True, message, amplitude)
    
    def recalibrer_offset(
        self,
        azimut_telescope_reel: float,
        position_encodeur_actuelle: float,
        correction_parallaxe: float = 0
    ) -> Dict:
        """
        Recalibre l'offset pendant le suivi.
        
        Cette méthode peut être appelée si l'utilisateur détecte une dérive
        et ajuste manuellement la position.
        
        Args:
            azimut_telescope_reel: Nouvel azimut du télescope
            position_encodeur_actuelle: Nouvelle position de l'encodeur
            correction_parallaxe: Correction de parallaxe actuelle
            
        Returns:
            Nouveaux paramètres de calibration
        """
        ancien_offset = self.offset_encodeur
        
        # Recalculer l'offset en tenant compte de la correction
        position_theorique = azimut_telescope_reel + correction_parallaxe
        self.offset_encodeur = position_encodeur_actuelle - position_theorique
        self.offset_encodeur = self._normaliser_angle(self.offset_encodeur)
        
        delta_offset = self.offset_encodeur - ancien_offset
        
        self.logger.info(f"🔧 Recalibration effectuée:")
        self.logger.info(f"  - Ancien offset: {ancien_offset:+.1f}°")
        self.logger.info(f"  - Nouvel offset: {self.offset_encodeur:+.1f}°")
        self.logger.info(f"  - Variation: {delta_offset:+.1f}°")
        
        self.sauvegarder_config()
        
        return {
            "ancien_offset": ancien_offset,
            "nouvel_offset": self.offset_encodeur,
            "variation": delta_offset
        }
    
    def obtenir_diagnostic(self) -> Dict:
        """
        Retourne un diagnostic complet de l'état du système.
        
        Returns:
            Dictionnaire avec toutes les informations de diagnostic
        """
        diagnostic = {
            "synchronise": self.offset_encodeur is not None,
            "offset_encodeur": self.offset_encodeur,
            "offset_azimut": self.offset_azimut,
            "limites": {
                "mouvement_max": self.limite_mouvement_max,
                "seuil_alarme": self.seuil_alarme
            }
        }
        
        if self.position_reference:
            diagnostic["position_reference"] = asdict(self.position_reference)
        
        if self.derniere_position:
            diagnostic["derniere_position"] = asdict(self.derniere_position)
            
            # Calculer la dérive depuis la référence
            if self.position_reference:
                derive_azimut = self.derniere_position.azimut_objet - self.position_reference.azimut_objet
                derive_altitude = self.derniere_position.altitude_objet - self.position_reference.altitude_objet
                diagnostic["derive"] = {
                    "azimut": derive_azimut,
                    "altitude": derive_altitude
                }
        
        return diagnostic
    
    def _normaliser_angle(self, angle: float) -> float:
        """
        Normalise un angle entre -180 et +180 degrés.
        
        Args:
            angle: Angle en degrés
            
        Returns:
            Angle normalisé entre -180 et +180
        """
        while angle > 180:
            angle -= 360
        while angle < -180:
            angle += 360
        return angle
    
    def _direction_mouvement(self, delta: float) -> str:
        """
        Détermine la direction d'un mouvement.
        
        Args:
            delta: Différence d'angle (normalisée)
            
        Returns:
            Description textuelle de la direction
        """
        if abs(delta) < 1:
            return "stationnaire"
        elif delta > 0:
            return "sens horaire ⟲"
        else:
            return "sens anti-horaire ⟳"
    
    def charger_config(self):
        """Charge la configuration depuis le fichier JSON."""
        try:
            with open(self.config_file, 'r') as f:
                config = json.load(f)
                self.offset_encodeur = config.get("offset_encodeur")
                self.offset_azimut = config.get("offset_azimut")
                self.logger.info(f"✅ Configuration chargée: offset_enc={self.offset_encodeur:.1f}°, offset_az={self.offset_azimut:.1f}°")
        except FileNotFoundError:
            self.logger.info("ℹ️ Aucune configuration existante")
        except Exception as e:
            self.logger.error(f"❌ Erreur chargement config: {e}")
    
    def sauvegarder_config(self):
        """Sauvegarde la configuration dans le fichier JSON."""
        try:
            config = {
                "offset_encodeur": self.offset_encodeur,
                "offset_azimut": self.offset_azimut,
                "derniere_sync": datetime.now().isoformat()
            }
            with open(self.config_file, 'w') as f:
                json.dump(config, f, indent=2)
            self.logger.debug("✅ Configuration sauvegardée")
        except Exception as e:
            self.logger.error(f"❌ Erreur sauvegarde config: {e}")


def exemple_utilisation():
    """Exemple d'utilisation du gestionnaire de synchronisation."""
    
    # Configuration du logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s [%(levelname)s] %(message)s',
        datefmt='%H:%M:%S'
    )
    
    print("=" * 80)
    print("EXEMPLE D'UTILISATION DU GESTIONNAIRE DE SYNCHRONISATION (VERSION FINALE)")
    print("=" * 80)
    
    # Créer le gestionnaire
    sync = SyncManager()
    
    # Import du module de correction
    from correction_parallaxe_fixed import CorrectionParallaxe
    corr_calc = CorrectionParallaxe()
    
    # Données du problème réel rencontré
    print("\n1. SITUATION INITIALE (données du terrain):")
    print("-" * 60)
    azimut_calcule = 299.5  # Ce que le logiciel a calculé
    azimut_monture = 317.0  # Ce que la monture indique réellement
    position_encodeur = 85.9  # Position actuelle de l'encodeur (déjà centrée)
    altitude = 71.8
    
    # Calcul de la correction avec la vraie position du télescope
    correction_parallaxe = corr_calc.calculer_correction_simple(azimut_monture, altitude)
    
    print(f"Azimut calculé (logiciel): {azimut_calcule:.1f}°")
    print(f"Azimut réel (monture): {azimut_monture:.1f}°")
    print(f"Position encodeur (centrée manuellement): {position_encodeur:.1f}°")
    print(f"Altitude objet: {altitude:.1f}°")
    print(f"Correction parallaxe: {correction_parallaxe:.2f}°")
    
    # Synchronisation initiale
    print("\n2. SYNCHRONISATION INITIALE:")
    print("-" * 60)
    result = sync.synchroniser_initial(
        azimut_telescope_reel=azimut_monture,
        position_encodeur_actuelle=position_encodeur,
        azimut_objet_calcule=azimut_calcule,
        altitude_objet=altitude,
        correction_parallaxe=correction_parallaxe
    )
    
    print(f"Position théorique coupole: {azimut_monture + correction_parallaxe:.1f}°")
    print(f"Offset encodeur calculé: {result['offset_encodeur']:+.1f}°")
    print(f"Offset azimut calculé: {result['offset_azimut']:+.1f}°")
    
    # Calcul de position après 5 minutes (simulation)
    print("\n3. SUIVI APRÈS 5 MINUTES:")
    print("-" * 60)
    # L'objet s'est déplacé
    nouvel_azimut = 303.2  # Nouveau calcul astronomique
    nouvelle_altitude = 72.5
    nouvelle_correction = corr_calc.calculer_correction_simple(
        nouvel_azimut + result['offset_azimut'],  # Azimut réel estimé
        nouvelle_altitude
    )
    
    position_cible, infos = sync.calculer_position_cible(
        azimut_objet=nouvel_azimut,
        altitude_objet=nouvelle_altitude,
        correction_parallaxe=nouvelle_correction
    )
    
    print(f"Nouvel azimut objet (calculé): {nouvel_azimut:.1f}°")
    print(f"Azimut télescope (avec offset): {infos['azimut_telescope']:.1f}°")
    print(f"Correction parallaxe: {nouvelle_correction:.2f}°")
    print(f"Position cible coupole: {position_cible:.1f}°")
    
    # Validation du mouvement
    print("\n4. VALIDATION DU MOUVEMENT:")
    print("-" * 60)
    valide, message, amplitude = sync.valider_mouvement(
        position_actuelle=position_encodeur,
        position_cible=position_cible
    )
    
    print(f"Mouvement de {position_encodeur:.1f}° vers {position_cible:.1f}°")
    print(f"Amplitude: {amplitude:.1f}°")
    print(f"Statut: {message}")
    
    # Test de grande amplitude (protection)
    print("\n5. TEST DE PROTECTION GRAND MOUVEMENT:")
    print("-" * 60)
    valide_grand, message_grand, amplitude_grand = sync.valider_mouvement(
        position_actuelle=10,
        position_cible=200,  # 190° de mouvement
        force=False
    )
    print(f"Test mouvement de 190°: {message_grand}")
    print(f"Mouvement autorisé: {'Non ✅' if not valide_grand else 'Oui ❌ (problème!)'}")
    
    print("\n" + "=" * 80)
    print("FIN DE L'EXEMPLE")
    print("=" * 80)


if __name__ == "__main__":
    exemple_utilisation()
