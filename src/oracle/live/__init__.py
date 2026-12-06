"""ORACLE Live: motor de ejecución para Binance USDⓈ-M Futures.

Modos: ``paper`` (exchange simulado local con datos reales o sintéticos; NO es Binance), ``testnet``
(testnet.binancefuture.com), ``demo`` (Binance Demo Trading) y ``live`` (dinero real). El modo
``live`` está BLOQUEADO salvo que exista un certificado de preparación válido
(``oracle.live.gate``); la decisión de la misión final es NOT READY, así que no existe ninguno.

Las credenciales se leen SOLO de variables de entorno (``ORACLE_BINANCE_API_KEY`` /
``ORACLE_BINANCE_API_SECRET``); nunca de archivos versionados.
"""
