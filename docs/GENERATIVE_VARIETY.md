# Variedad generativa — V2.8

La variedad se consigue ampliando lo que el sistema sabe reconocer en el material, no
eligiendo al azar. Hay cinco mecánicas y un único registro: `generator/archetypes.py`.

## Prioridad del selector

```text
AJUSTE EDUCATIVO > AJUSTE CONCEPTUAL > RESOLUBILIDAD > DESEMPATE POR DIVERSIDAD
```

1. Cada perfil exige relaciones literales de la fuente y mínimos estructurales.
2. La intención del objetivo suma 0,04: ordena candidatos próximos, no crea evidencia.
3. El compilador y el solver rechazan lo que no se pueda resolver.
4. El historial solo decide entre puntuaciones idénticas y tras dos repeticiones.

Si dos mecánicas quedan a menos de 0,05, el resultado es
`AMBIGUOUS_MECHANIC_SELECTION`. Si ninguna cumple, `NO_ELIGIBLE_MECHANIC`.

## Qué reconoce el análisis

`knowledge_features.py` es una gramática acotada en español e inglés. Lo que no
reconoce produce menos relaciones, nunca relaciones inventadas.

| Estructura | Ejemplos | Mecánica |
| --- | --- | --- |
| Pertenencia | «X es un tipo de Y», «X es un Y porque…», «Y incluye a, b y c», «Tipos de Y: …» | `classification_zones` |
| Precedencia | «X ocurre antes de Y», «tras X, Y», «X da paso a Y», listas numeradas con encabezado de proceso, «primero… luego…» | `timeline_path` |
| Dependencia | «X depende de Y», «X requiere Y», «X → Y» | `node_connect` |
| Consumo y capacidad | cantidades con un límite en la misma frase | `resource_balance` |
| Componentes y modos | requisitos e incompatibilidades | `machine_configuration` |

Una lista numerada sin encabezado de proceso no se interpreta como secuencia. Un orden
contradictorio tiene profundidad cero y no se convierte en puzzle.

## Medición

`generator/diversity.py` observa al selector sobre `tests/fixtures/diversity/materials.json`:
25 materiales originales de varias asignaturas.

| Métrica | Uso |
| --- | --- |
| `mechanicShare`, `dominantShare` | Falla si una mecánica alcanza el 80 % |
| `longestConsecutiveRun` | Repeticiones seguidas; se aceptan si son la mejor opción |
| `avoidableRepeats` | Repeticiones con empate exacto; deben ser cero |
| `withoutMechanic`, `ambiguous` | Objetivos sin mecánica o sin decisión |
| `meanEducationalFit` | Ajuste medio de lo seleccionado |

`verify` lanza `DIVERSITY_ERROR` cuando el corpus colapsa. El corpus es pequeño y está
escrito para el proyecto: mide el selector, no la variedad de generaciones de un modelo real.
