# timeline_path — World V2

**El orden se deduce de lo que cada etapa necesita.** Las etapas son balizas del mapa.
Recorrerlas construye el proceso; una etapa activada antes de sus requisitos corta la
cadena.

## Contrato

Definición canónica: `TimelinePath` en `generator/world_schema.py`.
Exportación: `engine/world/timeline-path.schema.json`.

| Campo | Significado y límites |
| --- | --- |
| `stages` | 4–6 etapas con `label`, `optional` y `duration` |
| `timelineRules` | 2–10 restricciones declarativas con `ruleId` |
| `goals` | `complete`: etapas obligatorias, con `order` `strict` o `partial` |

| Regla | Condición |
| --- | --- |
| `precedence` | Si ambas etapas aparecen, `before` va primero |
| `prerequisite` | `stage` solo puede aparecer después de todas las de `requires` |
| `one_of` | Exactamente una de las alternativas opcionales |
| `duration` | La suma de duraciones no supera `max` |

## Diagnóstico

| Código | Situación |
| --- | --- |
| `CYCLIC_SEQUENCE` | Las dependencias forman un ciclo |
| `MISSING_PREREQUISITE` | Una regla cita una etapa inexistente |
| `UNREACHABLE_STAGE` | Una etapa nunca puede formar parte de un recorrido válido |
| `AMBIGUOUS_REQUIRED_ORDER` | Se declara orden estricto, pero el material admite varios |
| `SOURCE_TOO_WEAK_FOR_TIMELINE_PATH` | No hay una cadena consistente de cuatro etapas |

## Interacción

El estado es la lista de etapas recorridas. **E** añade la etapa; **E** sobre la última
retrocede. La consola comprueba el proceso y explica dónde se cortó. **Z** deshace,
**R** reinicia. Las balizas se colocan en un orden estable que nunca coincide con la
solución.

En un boss, `stage_visited` transmite a una fase posterior qué alternativa se eligió.

```bash
python -m mindcrafted.generator.world_tools check --archetype timeline_path --output output/timeline
```
