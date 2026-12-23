# classification_zones — World V2

**Clasificar es comprobar características, no reconocer nombres.** El alumno recoge
objetos del mapa, lee su ficha y los lleva a la zona cuyo criterio cumplen. Las
características y los criterios proceden del material.

## Contrato

Definición canónica: `ClassificationZones` en `generator/world_schema.py`.
Exportación: `engine/world/classification-zones.schema.json`.

| Campo | Significado y límites |
| --- | --- |
| `properties` | 2–10 características académicas del catálogo |
| `items` | 3–6 objetos con `label`, `clue` (lo que lee el alumno) y sus `properties` |
| `zones` | 2–4 destinos físicos |
| `classificationRules` | 1 regla `membership` o más por zona: `requires`, `excludes`, `ruleId` |
| `goals` | `all_classified`: ningún objeto queda sin ubicar |

Las `properties` son internas: la interfaz solo enseña la ficha. Una ficha que
nombra su zona se rechaza con `SPOILER_ERROR`.

## Diagnóstico

| Código | Situación |
| --- | --- |
| `ITEM_WITHOUT_VALID_ZONE` | Un objeto no cumple el criterio de ninguna zona |
| `AMBIGUOUS_CLASSIFICATION` | Un objeto cumple el criterio de varias |
| `CONTRADICTORY_RULES` | Una zona exige y excluye la misma característica |
| `REFERENCE_ERROR` | IDs duplicados, reservados o inexistentes; zona sin criterio |
| `SOURCE_TOO_WEAK_FOR_CLASSIFICATION_ZONES` | El material no agrupa suficientes elementos |

## Interacción

Estado: `{configuration: {objeto: zona | null}, carrying: objeto | null}`.

- **E junto a un objeto**: lo recoge. Si ya estaba colocado, vuelve a la mano.
- **E junto a una zona**: deja lo que lleva o retira lo último que guardó.
- **E en la consola**: comprueba el archivo completo.
- **Z** deshace; **R** reinicia; **H** pide una pista.

Un fallo conserva la colocación, ilumina las zonas afectadas y no señala qué objeto
está mal: eso lo hace la pista de nivel 3. Todo estado alcanzable tiene salida sin
reiniciar. El objeto transportado y el historial de deshacer sobreviven a una recarga.

## Prueba determinista

`solve` recorre todas las colocaciones (máximo 4096), exige que cada regla tenga un
contraejemplo al retirarla y limita el éxito al azar al 10 %. Python y JavaScript se
comparan en `tests/test_classification_zones.py`; el recorrido real con teclado está
en `tests/test_archetype_browser.py`.

```bash
python -m mindcrafted.generator.world_tools check --archetype classification_zones --output output/classification
```
