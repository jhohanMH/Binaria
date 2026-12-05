# Metodología de investigación

## Postura
La hipótesis nula de todo el proyecto es que **no existe ventaja explotable después del pago**. Una configuración solo se acepta si sobrevive a intentos deliberados de destruirla. Las conclusiones positivas, negativas o inconclusas son igualmente válidas si están respaldadas.

## Ciclo de vida de una hipótesis
`PROPUESTA → REGISTRADA → EN_INVESTIGACION → VALIDADA_INTERNAMENTE → PENDIENTE_VALIDACION_PROSPECTIVA → VALIDADA_PROSPECTIVAMENTE`, con `RECHAZADA` accesible desde cualquier estado y terminal.

Reglas impuestas por el código (`oracle.research.hypothesis_registry`):
- **Prerregistro:** solo se investiga una hipótesis REGISTRADA. Registrar exige definición matemática, resultado esperado, prueba propuesta, requisitos de datos, horizontes y variables. La especificación queda congelada con su hash.
- **Sin cambios retrospectivos:** modificar una hipótesis registrada exige otra nueva con `supersedes`.
- **Evidencia obligatoria:** validar, o rechazar tras investigar, exige referencias de experimentos.
- **Nada se borra:** el registro es de solo anexión y está encadenado por hashes.

## Fuentes de conocimiento
- Cada afirmación lleva tipo de fuente (`BOOK`, `PAPER`, `DOCUMENTATION`, `USER_DIRECTIVE`, `DISCOVERY_ENGINE`, `RESEARCHER`).
- Se separan afirmaciones del autor, resultados académicos, interpretación propia, hipótesis no verificadas y evidencia de ORACLE.
- Una referencia sin página (`section: null`) indica que la obra no se ha consultado aún.
- Se buscará deliberadamente evidencia **contraria** a cada hipótesis.
- No se reproduce material protegido ni se elude DRM; si el usuario aporta libros, se trabaja con citas breves y fichas propias.

## Pruebas múltiples
Cada configuración evaluada, incluidas las fallidas, cuenta como una prueba. El número total de pruebas por familia determina la corrección (Holm-Bonferroni/FDR) y el tamaño muestral necesario (ver tabla en `FASE_0_VIABILIDAD.md` §D). El motor de descubrimiento (Fase 5) solo **propone** candidatos, que siguen el mismo ciclo de vida.

## Datos y referencias de precio
- En REAL, un resultado se mide contra el contrato de referencia (DEC-007) y nunca se extrapola a una plataforma OTC.
- Las etiquetas declaran su resolución; las de velas no validan 60 s (DEC-008).
- Antes de registrar hipótesis (Fase 2) se decidirá la referencia de precio robusta.
