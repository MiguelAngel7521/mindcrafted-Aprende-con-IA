# Estado de MindCrafted 2.0

Actualizado el 22 de diciembre de 2026. Código verificado: `34a0177`, con 788 pruebas superadas en
local ([informe](FINAL_TEST_REPORT.md)). La integración continua pasó completa sobre `0ec2b85`
([ejecución](https://github.com/MiguelAngel7521/mindcrafted-Aprende-con-IA/actions/runs/51222566207)). Los commits posteriores
solo cambian documentación.

**Veredicto: IMPLEMENTED — EXTERNAL GATES PENDING.** Todo lo que depende del código está
hecho y probado, en local y en GitHub. Falta una comprobación que depende de una cuenta
externa: una campaña aprobada por un modelo real.

`DONE` hecho y probado en local · `NOT_VERIFIED` sin comprobar · `BLOCKED_EXTERNAL` depende
de una cuenta externa.

## Módulos

| Módulo | Estado | Pruebas principales | Qué le falta |
| --- | --- | --- | --- |
| Motor World V2, un solo canvas | DONE | `test_world_*`, `test_archetype_browser` | — |
| Ocho mecánicas con solver y recuperación | DONE | Una por mecánica, más navegador | — |
| Selector de mecánicas y variedad | DONE | `test_mechanic_selector*`, `test_generative_variety` | Medir la variedad de un modelo real |
| Encuentros finales por fases | DONE | `test_multiphase_boss`, `test_boss_*` | — |
| Material propio → aventura sin IA | DONE | `test_material_flow`, `test_studio_browser` | Solo clasifica, ordena y conecta |
| Personajes y pistas contextuales | DONE | `test_npc_*` | Redacción por IA en vivo: `NOT_VERIFIED` |
| BKT y dificultad adaptativa | DONE | `test_adaptive_difficulty` | Calibrar con datos de estudiantes |
| Experiencia de juego | DONE | `test_demo_campaign` | — |
| Campaña de demostración | DONE | `test_demo_campaign` | — |
| Agente y planificador | DONE con respuestas simuladas | `test_agent_*`, `test_ai_planner`, `test_planner_new_mechanics` | Ver siguiente fila |
| Campaña aprobada por un modelo real | BLOCKED_EXTERNAL | `test_real_gate` comprueba el mecanismo | Una clave de proveedor |
| Guardado y seguridad | DONE | `test_save_robustness`, `test_security` | Sin cuentas ni control de acceso |
| Integración continua | DONE | `.github/workflows/ci.yml` | — |

## Dependencia externa

**FIRST VERIFIED AI CAMPAIGN: BLOCKED_EXTERNAL.** No hay ninguna clave configurada. Con
`API_KEY` en `.env`:

```bash
.venv/bin/python -m mindcrafted.generator.real_gate --runs 3
```

Solo el código 0 de ese comando permite cambiar esta fila. Las campañas con proveedor
simulado quedan como `TEST_ONLY` y no pueden aprobarse.

GitHub Actions no arrancó el 9 de noviembre de 2026 por un problema de facturación. El 22 de
diciembre volvió a ejecutarse y pasó completo.

## Riesgos conocidos

- **Aprendizaje sin medir.** Las pruebas demuestran que los retos se pueden resolver y que
  las reglas importan. No demuestran que un estudiante aprenda.
- **Gramática acotada.** El análisis reconoce estructuras concretas en español e inglés. Una
  prosa sin grupos, procesos ni dependencias se queda sin retos, y se avisa.
- **Red de confianza.** Cualquiera con acceso al servidor puede crear y borrar aventuras.
- **Un proceso.** Los trabajos en curso viven en memoria; un reinicio los interrumpe.
- **Guardado por contenido.** Si una aventura cambia, su partida empieza de nuevo.
- **`publish-pypi.yml`** no puede funcionar: el repositorio no tiene metadatos de paquete.
  Solo se activa con una etiqueta `v*` o a mano. Se ha dejado como estaba.

## Siguiente tarea

1. Crear `.env` a partir de `.env.example` y ejecutar `real_gate --runs 3`.
2. Si aprueba, guardar el informe como evidencia y actualizar este documento. Si no, las
   categorías de `output/real-gate/real-gate.json` indican qué reparar.
