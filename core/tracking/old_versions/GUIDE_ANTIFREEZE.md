# 🧊 Résolution du Problème de Gel de l'Interface

## 📋 Diagnostic du Blocage

### Symptômes Observés
- Interface se fige après le compte à rebours de 300s
- Boutons ne répondent plus
- Application complètement bloquée

### Cause Identifiée
Le blocage survient quand `_do_correction()` appelle `tracking_session.check_and_correct()` qui :
1. Lit l'encodeur (opération SPI potentiellement bloquante)
2. Contrôle le moteur (opération GPIO potentiellement lente)
3. N'a pas de timeout → blocage infini si problème hardware

## 🔧 Solutions à Implémenter

### Solution 1 : Exécution Asynchrone avec Timeout

**Modifications dans main_screen.py :**

#### A. Ajouter dans `__init__` (ligne ~85)
```python
# NOUVEAU: Executor pour opérations bloquantes
from concurrent.futures import ThreadPoolExecutor
self.executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="hardware")
self.correction_in_progress = False  # Flag anti-collision
```

#### B. Remplacer `_do_correction()` (lignes ~370-380)
```python
def _do_correction(self):
    """Version protégée contre le blocage."""
    if self.correction_in_progress:
        self._append_log("⚠️ Correction déjà en cours")
        return
    
    if not self.tracking_session or not self.tracking_session.running:
        return
    
    self.correction_in_progress = True
    
    try:
        # Import nécessaire
        import threading
        import queue
        
        # Queue pour récupérer le résultat
        result_queue = queue.Queue()
        
        def run_correction():
            try:
                result = self.tracking_session.check_and_correct()
                result_queue.put(result)
            except Exception as e:
                result_queue.put((False, f"Erreur: {str(e)}"))
        
        # Lancer dans un thread
        thread = threading.Thread(target=run_correction)
        thread.daemon = True
        thread.start()
        
        # Attendre avec timeout
        thread.join(timeout=5.0)  # Timeout de 5 secondes
        
        if thread.is_alive():
            # Timeout dépassé
            self._append_log("❌ Timeout correction (>5s) - Opération annulée")
            # Le thread va continuer en arrière-plan mais on continue
        else:
            # Récupérer le résultat
            try:
                correction_applied, log_msg = result_queue.get_nowait()
                self._append_log(log_msg)
            except queue.Empty:
                self._append_log("⚠️ Pas de résultat de correction")
                
    except Exception as e:
        self._append_log(f"❌ Erreur correction: {str(e)}")
    finally:
        self.correction_in_progress = False
```

### Solution 2 : Protection des Timers

#### C. Modifier `_handle_start()` (lignes ~230-250)

**Avant la création des timers, ajouter :**
```python
# Nettoyer les anciens timers s'ils existent
if hasattr(self, '_status_timer') and self._status_timer:
    try:
        self._status_timer.stop()
    except:
        pass
    self._status_timer = None
    
if hasattr(self, '_corr_timer') and self._corr_timer:
    try:
        self._corr_timer.stop()
    except:
        pass
    self._corr_timer = None

# Petite pause pour laisser les timers se nettoyer
await asyncio.sleep(0.1)
```

#### D. Protéger `_update_status()` (lignes ~340-365)
```python
def _update_status(self):
    """Version protégée de update_status."""
    try:
        if not self.tracking_session or not self.tracking_session.running:
            return
        
        # Code existant de mise à jour...
        status = self.tracking_session.get_status()
        # ... reste du code ...
        
    except Exception as e:
        # Log l'erreur mais ne pas crasher
        import logging
        logging.error(f"Erreur update_status: {e}")
        # Ne pas propager l'exception
```

### Solution 3 : Timeout dans check_and_correct()

**Dans tracker.py, modifier `check_and_correct()` :**

```python
def check_and_correct(self) -> Tuple[bool, str]:
    """Version avec timeouts sur les opérations hardware."""
    import signal
    import time
    
    # Classe pour gérer le timeout
    class TimeoutException(Exception):
        pass
    
    def timeout_handler(signum, frame):
        raise TimeoutException("Operation timeout")
    
    # ... début du code existant ...
    
    try:
        # PROTECTION: Lecture encodeur avec timeout
        old_handler = signal.signal(signal.SIGALRM, timeout_handler)
        signal.alarm(2)  # Timeout 2 secondes
        
        try:
            dome_az = self.dome_tracker.get_current_azimuth()
        finally:
            signal.alarm(0)
            signal.signal(signal.SIGALRM, old_handler)
        
        # ... calculs ...
        
        if abs(delta) >= self.seuil:
            # PROTECTION: Mouvement moteur avec timeout
            signal.alarm(3)  # Timeout 3 secondes pour le mouvement
            
            try:
                # Code de mouvement moteur
                for _ in range(steps):
                    self.moteur.faire_un_pas(0.0015)
            finally:
                signal.alarm(0)
        
    except TimeoutException:
        log_msg = "❌ Timeout opération hardware"
        return False, log_msg
    
    # ... reste du code ...
```

## 🚀 Application Immédiate

### Méthode Rapide (Minimal)

Si vous voulez une correction rapide sans modifier tout le code :

**Dans main_screen.py, remplacer uniquement `_do_correction()` :**

```python
def _do_correction(self):
    """Version minimale anti-blocage."""
    if not self.tracking_session or not self.tracking_session.running:
        return
    
    # Protection basique avec try/except
    try:
        # Limiter le temps d'exécution
        import func_timeout
        
        @func_timeout.func_set_timeout(5)  # 5 secondes max
        def do_check():
            return self.tracking_session.check_and_correct()
        
        try:
            correction_applied, log_msg = do_check()
            self._append_log(log_msg)
        except func_timeout.FunctionTimedOut:
            self._append_log("❌ Correction timeout (>5s)")
            
    except ImportError:
        # Si func_timeout pas installé, version basique
        try:
            correction_applied, log_msg = self.tracking_session.check_and_correct()
            self._append_log(log_msg)
        except Exception as e:
            self._append_log(f"❌ Erreur: {str(e)}")
```

**Installation de func_timeout si nécessaire :**
```bash
pip install func_timeout
```

## ✅ Tests de Validation

### Test 1 : Simulation de Blocage
```python
# Créer un mock qui bloque
class MockSession:
    def check_and_correct(self):
        import time
        time.sleep(10)  # Simule un blocage
        return True, "Test"

# Remplacer temporairement
app.tracking_session = MockSession()

# L'interface ne doit PAS geler après 5 secondes
```

### Test 2 : Vérifier les Logs
Après implémentation, les logs doivent montrer :
- "❌ Timeout correction (>5s)" si blocage
- Pas d'arrêt complet de l'application
- Interface reste responsive

## 🎯 Checklist de Validation

- [ ] `_do_correction()` modifié avec protection timeout
- [ ] Timers nettoyés avant recréation dans `_handle_start()`
- [ ] `_update_status()` protégé avec try/except
- [ ] Test de 10 minutes sans gel
- [ ] Logs montrent les timeouts si problème hardware

## 💡 Recommandations Supplémentaires

### 1. Augmenter l'Intervalle
```python
self.intervalle = 60  # ou même 120 secondes
```
Plus l'intervalle est long, moins il y a de risques de collision.

### 2. Mode Debug
Ajouter un mode debug pour tracer les blocages :
```python
# Dans _do_correction()
import time
start_time = time.time()
# ... code ...
elapsed = time.time() - start_time
if elapsed > 1.0:
    self._append_log(f"⚠️ Correction lente: {elapsed:.1f}s")
```

### 3. Watchdog
Implémenter un watchdog qui redémarre les composants bloqués :
```python
# Dans __init__
self.last_update = datetime.now()

# Dans _update_status
self.last_update = datetime.now()

# Vérifier périodiquement
if (datetime.now() - self.last_update).total_seconds() > 30:
    self._append_log("⚠️ Interface gelée détectée, récupération...")
    self._recover()
```

## 🚨 Solution d'Urgence

Si rien ne fonctionne, utilisez cette version simplifiée qui évite complètement le blocage :

```python
def _do_correction(self):
    """Version ultra-safe."""
    try:
        # Ne rien faire si une correction est déjà en cours
        if hasattr(self, '_correction_running'):
            if self._correction_running:
                return
        
        self._correction_running = True
        
        # Déléguer à un thread sans attendre
        import threading
        
        def correction_thread():
            try:
                if self.tracking_session and self.tracking_session.running:
                    result = self.tracking_session.check_and_correct()
                    self.call_from_thread(self._append_log, str(result[1]))
            except:
                pass
            finally:
                self._correction_running = False
        
        thread = threading.Thread(target=correction_thread)
        thread.daemon = True
        thread.start()
        
    except:
        self._correction_running = False
```

---

**Version:** 1.0.1 ANTIFREEZE  
**Priorité:** 🔴 CRITIQUE  
**Impact:** Résout le gel complet de l'interface
