# 🚨 RÉSOLUTION DÉFINITIVE - Encodeur Instable et Corrections Infinies

## Problème Critique Identifié

### Dans vos logs :
1. **13:48** : Encodeur à 118.1° → Première correction OK
2. **13:49** : Encodeur saute à 106.9° (-11.2° sans raison) → Correction de +11.44°
3. **Après** : Correction infinie dans l'autre sens (oscillation)

**Cause** : L'encodeur a des lectures erratiques qui déclenchent des corrections en cascade.

## 📁 Solutions Complètes

### Fichiers à Déployer

1. **[dome_control_final.py](outputs/dome_control_final.py)** 
   - Stabilisateur d'encodeur intégré
   - Détection et filtrage des pics
   - Moyenne pondérée sur historique

2. **[patch_urgence_encodeur.py](outputs/patch_urgence_encodeur.py)**
   - Code de protection contre oscillations
   - Limitation des corrections

## 🔧 Modifications Urgentes à Faire

### 1. Dans tracker.py - Ajouter Protection Anti-Oscillation

**Avant la ligne `if abs(delta) >= self.seuil:` (ligne ~336), ajouter :**

```python
# PROTECTION ANTI-OSCILLATION
if not hasattr(self, 'correction_history'):
    self.correction_history = []

# Détecter les oscillations
if abs(delta) > 10.0:
    self.logger.warning(f"⚠️ Grande correction détectée: {delta:+.1f}°")
    
    # Vérifier l'historique
    if len(self.correction_history) >= 2:
        last_two = self.correction_history[-2:]
        # Si inversion de sens avec grande amplitude
        if (all(c > 0 for c in last_two) and delta < -10) or \
           (all(c < 0 for c in last_two) and delta > 10):
            self.logger.error("❌ OSCILLATION DÉTECTÉE - Correction annulée")
            self.correction_history.append(0)  # Marquer comme annulée
            return False, "Oscillation détectée - correction annulée pour sécurité"
    
    # Limiter la correction
    if abs(delta) > 5.0:
        old_delta = delta
        delta = 5.0 if delta > 0 else -5.0
        self.logger.info(f"Correction limitée: {old_delta:+.1f}° → {delta:+.1f}°")

# Enregistrer la correction
self.correction_history.append(delta)
if len(self.correction_history) > 10:
    self.correction_history.pop(0)
```

### 2. Dans dome_control.py - Ajouter Log de Debug

**Après `dome_az_for_delta = read_encoder_deg(...)` (ligne ~300), ajouter :**

```python
# DEBUG : Détecter les sauts
if hasattr(self, 'last_encoder_reading'):
    jump = dome_az_for_delta - self.last_encoder_reading
    if jump > 180:
        jump -= 360
    elif jump < -180:
        jump += 360
    
    if abs(jump) > 5.0:
        self.logger.error(f"🚨 SAUT ENCODEUR: {self.last_encoder_reading:.1f}° → {dome_az_for_delta:.1f}° (Δ={jump:.1f}°)")
        # Utiliser la dernière valeur stable
        dome_az_for_delta = self.last_encoder_reading

self.last_encoder_reading = dome_az_for_delta
```

### 3. Remplacer dome_control.py Complètement

**Option recommandée : Utiliser la version stabilisée**

```bash
# Sur le Raspberry Pi
cd ~/observatoire

# Sauvegarder
cp core/tracking/dome_control.py dome_control_BACKUP_$(date +%Y%m%d).py

# Remplacer
cp dome_control_final.py core/tracking/dome_control.py
```

## ⚙️ Configuration de Sécurité

### Dans main_screen.py ou config

```python
# Paramètres OBLIGATOIRES pour éviter les problèmes
self.seuil = 0.5  # PAS 0.2 (trop sensible)
self.intervalle = 120  # PAS 60 (trop court pour diagnostiquer)
```

## 🔍 Diagnostic Hardware

### Le problème vient probablement du hardware SPI

**Vérifications à faire :**

1. **Câblage SPI**
   ```bash
   # Vérifier les connexions
   gpio readall
   ```
   - MISO, MOSI, CLK, CS doivent être stables
   - Câbles < 30cm si possible

2. **Interférences**
   - Éloigner les câbles SPI des câbles moteur
   - Ajouter condensateur 100nF près de l'encodeur
   - Vérifier la masse commune

3. **Configuration SPI**
   ```python
   # Dans l'initialisation de l'encodeur
   spi.max_speed_hz = 500000  # Réduire de 1MHz à 500kHz
   spi.mode = 0b01  # Essayer différents modes
   ```

## 🚀 Test de Validation

### Script de Test Encodeur

```python
#!/usr/bin/env python3
# test_encodeur.py

from core.encoder_singleton import EncoderSingleton
import time

encoder = EncoderSingleton.get_instance()
last = None

print("Test stabilité encodeur (Ctrl+C pour arrêter)")
print("-" * 40)

while True:
    try:
        pos = encoder.get_position()
        if last is not None:
            delta = pos - last
            if delta > 180:
                delta -= 360
            elif delta < -180:
                delta += 360
            
            if abs(delta) > 5:
                print(f"🚨 SAUT: {last:.1f}° → {pos:.1f}° (Δ={delta:.1f}°)")
            else:
                print(f"OK: {pos:.1f}° (Δ={delta:+.2f}°)")
        else:
            print(f"Init: {pos:.1f}°")
        
        last = pos
        time.sleep(0.5)
        
    except KeyboardInterrupt:
        break
```

## 📊 Résumé des Actions

### Immédiat (5 min)
1. ✅ Ajouter protection anti-oscillation dans tracker.py
2. ✅ Changer seuil à 0.5° et intervalle à 120s

### Court terme (30 min)
1. ✅ Remplacer dome_control.py par version stabilisée
2. ✅ Tester avec script de diagnostic

### Moyen terme
1. ✅ Vérifier/améliorer câblage SPI
2. ✅ Réduire vitesse SPI à 500kHz
3. ✅ Ajouter filtrage hardware (condensateur)

## ⚠️ Point Critique

**L'encodeur semble défaillant ou mal connecté.** Les sauts de 11° ne sont pas normaux.
Sans stabilisation logicielle, le système restera inutilisable.

La version `dome_control_final.py` inclut une stabilisation agressive qui devrait
permettre de fonctionner même avec un encodeur instable.

---

**Priorité : 🔴 MAXIMUM**  
**Impact : Système inutilisable sans ces corrections**
