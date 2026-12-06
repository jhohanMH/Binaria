---
name: oracle-preregister
description: Prerregistrar y publicar en GitHub un experimento de ORACLE ANTES de ejecutarlo (universo, ventanas, familias, rejillas, criterios, consecuencias). Úsala siempre antes de un cribado, una selección, un congelamiento o una confirmación.
---
# Prerregistro de un experimento de ORACLE

1. **Redacta** `docs/research/PREREGISTRATION_<ID>.md` con:
   - qué se prueba y por qué (mecanismo);
   - datos y ventanas exactas: las protegidas se abren solo en modo `allow_only` con motivo;
   - familias y rejillas completas: todas las variantes cuentan;
   - costes;
   - regla de selección, criterios de aprobación con multiplicidad, y consecuencias de cada
     resultado fijadas de antemano.
2. **Si hay estrategia congelada:** escribe su archivo en `config/strategies/` con las huellas
   SHA-256 del código.
3. **Publica antes de ejecutar:** commit con atribución y `git push origin main`. Comprueba con
   `git ls-remote origin main` que el commit está publicado.
4. **Ejecuta una sola vez.** Publica el resultado de inmediato, sea cual sea. No lo reescribas: las
   correcciones van en una adenda nueva.
5. **Registra:** la decisión en `docs/DECISIONS.md` y el resultado en `docs/EXPERIMENT_LOG.md`.
