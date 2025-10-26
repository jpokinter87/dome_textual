#!/usr/bin/env python3
"""
PATCH D'URGENCE - Stabilisation Encodeur et Protection Corrections Infinies
"""

# ============================================================================
# PROBLÈME : L'encodeur a des sauts erratiques (118.1° → 106.9°)
# causant des corrections infinies
# ============================================================================

# À AJOUTER dans dome_control.py

import time
from collections import deque
from datetime import datetime

class EncoderStabilizer:
    """Stabilise les lectures encodeur avec filtrage agressif."""
    
    def __init__(self):
        self.history = deque(maxlen=10)  # Historique plus long
        self.last_stable = None
        self.last_time = datetime.now()
        self.error_count = 0
        
    def get_stable_reading(self, encoder):
        """Lecture stabilisée avec détection de sauts."""
        try:
            # Faire 3 lectures rapides
            readings = []
            for _ in range(3):
                val = float(encoder.get_position()) % 360.0
                readings.append(val)
                time.sleep(0.01)
            
            # Prendre la médiane
            readings.sort()
            current = readings[1]
            
            # Si première lecture
            if self.last_stable is None:
                self.last_stable = current
                self.history.append(current)
                return current
            
            # Calculer le temps écoulé
            now = datetime.now()
            dt = (now - self.last_time).total_seconds()
            self.last_time = now
            
            # Vitesse maximale de rotation : 3°/seconde
            max_change = 3.0 * dt
            
            # Vérifier le saut
            delta = current - self.last_stable
            if delta > 180:
                delta -= 360
            elif delta < -180:
                delta += 360
                
            # Si saut trop important pour le temps écoulé
            if abs(delta) > max_change and abs(delta) > 2.0:
                self.error_count += 1
                print(f"⚠️ SAUT DÉTECTÉ: {self.last_stable:.1f}° → {current:.1f}° en {dt:.1f}s")
                
                # Si trop d'erreurs, faire moyenne de l'historique
                if self.error_count > 2 and len(self.history) > 3:
                    # Moyenne circulaire
                    angles = list(self.history)[-5:]
                    x = sum(math.cos(math.radians(a)) for a in angles) / len(angles)
                    y = sum(math.sin(math.radians(a)) for a in angles) / len(angles)
                    avg = math.degrees(math.atan2(y, x)) % 360
                    print(f"   → Utilisation moyenne historique: {avg:.1f}°")
                    return avg
                else:
                    # Garder la dernière valeur stable
                    return self.last_stable
            
            # Valeur acceptée
            self.error_count = 0
            self.history.append(current)
            self.last_stable = current
            return current
            
        except Exception as e:
            print(f"❌ Erreur lecture: {e}")
            return self.last_stable if self.last_stable else 0.0

# ============================================================================
# À MODIFIER dans tracker.py - Protection contre corrections infinies
# ============================================================================

# Dans check_and_correct(), AVANT d'appliquer la correction :

def validate_correction_safety(self, delta):
    """Valide qu'une correction est sûre."""
    
    # Historique des corrections
    if not hasattr(self, 'correction_history'):
        self.correction_history = deque(maxlen=5)
    
    # Si correction > 10°, c'est suspect
    if abs(delta) > 10.0:
        print(f"⚠️ CORRECTION SUSPECTE: {delta:+.1f}°")
        
        # Vérifier l'historique
        if len(self.correction_history) >= 2:
            # Si les 2 dernières étaient dans l'autre sens
            last_two = list(self.correction_history)[-2:]
            if all(c > 0 for c in last_two) and delta < -10:
                print("❌ OSCILLATION DÉTECTÉE - Correction bloquée")
                return False
            elif all(c < 0 for c in last_two) and delta > 10:
                print("❌ OSCILLATION DÉTECTÉE - Correction bloquée")
                return False
        
        # Limiter à 5° max
        if abs(delta) > 5.0:
            print(f"   → Limitation à ±5°")
            delta = 5.0 if delta > 0 else -5.0
    
    self.correction_history.append(delta)
    return True, delta

# ============================================================================
# CONFIGURATION D'URGENCE dans main_screen.py
# ============================================================================

# Paramètres de sécurité à utiliser :
SAFE_CONFIG = {
    "seuil": 0.5,        # Pas trop sensible
    "intervalle": 120,    # 2 minutes minimum
    "max_correction": 5.0, # Maximum 5° par correction
    "stabilizer_samples": 5, # Moyenner sur 5 lectures
}

# ============================================================================
# TEST RAPIDE
# ============================================================================

import math

def test_stabilizer():
    """Test du stabilisateur."""
    
    class MockEncoder:
        def __init__(self):
            self.pos = 118.0
            self.glitch_count = 0
            
        def get_position(self):
            self.glitch_count += 1
            # Simuler un glitch toutes les 5 lectures
            if self.glitch_count % 5 == 0:
                return 106.9  # Saut de -11°
            return self.pos + (self.glitch_count * 0.1)
    
    encoder = MockEncoder()
    stabilizer = EncoderStabilizer()
    
    print("Test stabilisateur avec glitches:")
    for i in range(10):
        val = stabilizer.get_stable_reading(encoder)
        print(f"  {i+1}: {val:.1f}°")
        time.sleep(0.1)

if __name__ == "__main__":
    test_stabilizer()
