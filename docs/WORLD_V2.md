# MindCrafted 2.0: campañas continuas

Esta entrega implementa una región persistente por lección con jugador, colisiones,
cámara, NPC, misiones, diálogo asociado a eventos, puertas, reinicio, recompensas,
guardado y observaciones BKT por regla. `CampaignSession` conecta hasta 24 regiones
en el mismo canvas, con progreso independiente por lección y recompensas de campaña.
El jugador resuelve puzzles sobre el mapa.
La conversación se muestra debajo del mapa; no transporta al jugador a una arena.

## Ejecutar

```sh
.venv/bin/pip install -r requirements-dev.txt
# Chromium del sistema, o instalar el navegador de Playwright:
.venv/bin/python -m playwright install chromium
.venv/bin/python -m pytest -q
.venv/bin/python -m mindcrafted.generator.world_tools demo --output output/world-demo
# Nuevo grafo de dependencias: solver, recuperación y E2E reales:
.venv/bin/python -m mindcrafted.generator.world_tools check --archetype node_connect --output output/node-connect
# Tres pilares V2.1 dentro de una región, sin bosses ni selector:
.venv/bin/python -m mindcrafted.generator.world_tools check --pillars --output output/three-pillars
# Campaña histórica de tres regiones y boss de transferencia:
.venv/bin/python -m mindcrafted.generator.world_tools check --campaign --output output/campaign-demo
```

Abrir `output/world-demo/index.html`. Incluye los tres puzzles prehechos y los assets
necesarios para funcionar sin API ni servidor. WASD/flechas para caminar; E para
interactuar; R para reiniciar el puzzle actual; H para una pista; Esc para pausar.
También hay controles táctiles. Es una demo de desarrollo, **no una generación
aprobada por un juez IA**.
`output/campaign-demo/index.html` contiene la campaña completa y funciona sin IA,
servidor ni conexión. La salida de cada región activa la siguiente conservando el
canvas. `campaign.json` registra las comprobaciones reales; `world*.png` muestra
el inicio, las transiciones y el final en móvil.

```sh
# Genera capturas y un informe de pruebas reales, sin inventar una nota de IA:
.venv/bin/python -m mindcrafted.generator.world_tools check --output output/world-demo
```

El comando anterior puede terminar correctamente con `approved: false`: ejecuta
schema, worldGraph, solver, educational, runtime y E2E, pero no llama al juez.
`judge: not_run` explica la diferencia. La publicación normal exige todas las pruebas
y el juez; la exportación manual de la demo está separada de esa publicación.

## Contratos y arquetipos

`mindcrafted/engine/world/world-v2.schema.json` es el JSON Schema versionado.
`world_schema.py` es su definición tipada; un test exige que ambas coincidan.
Los objetos rechazan propiedades no declaradas. No hay campos para JS, HTML,
callbacks, imports, scripts ni ejecución de código proporcionado por el modelo.
Cada WorldSpec contiene exactamente una región, como exige su runtime. El contrato
`campaign-v2.schema.json` agrupa regiones, hashes y fuentes. IDs de puzzle repetidos
en distintas lecciones permanecen aislados.

| Arquetipo | Acción física | Árbitro determinista |
| --- | --- | --- |
| `switch_sequence` | Caminar hasta interruptores y energizar etapas | Restricciones de precedencia entre etapas |
| `route_network` | Cambiar cables en routers y enviar paquetes | Destino, ausencia de ciclos de entrega y capacidad acumulada |
| `push_blocks` | Empujar módulos hasta puestos con necesidades distintas | Movimiento, colisión y compatibilidad módulo→puesto |
| `machine_configuration` | Instalar componentes y ajustar parámetros en ranuras y selectores del mapa | Requisitos, dependencias, exclusiones, rangos y capacidad compartida |
| `resource_balance` | Reasignar cargas entre receptores físicos y activar el reparto | Compatibilidad conceptual, capacidad agregada y disponibilidad |
| `node_connect` | Seleccionar un componente, caminar al destino y alternar un enlace dirigido | Compatibilidad conceptual, grados, ciclos y caminos obligatorios |

Los contratos, pruebas y límites de los tres pilares están en
[NODE_CONNECT.md](NODE_CONNECT.md), [RESOURCE_BALANCE.md](RESOURCE_BALANCE.md) y
[MACHINE_CONFIGURATION.md](MACHINE_CONFIGURATION.md). Reutiliza WorldEngine, guardado, misiones,
flags, diálogos y BKT; no abre un encuentro independiente.

El compilador coloca cada puzzle en un distrito de la región. La compuerta física
se abre al resolverlo; no se abre desde el diálogo ni por aprobación del LLM.
En resource_balance y machine_configuration un fallo conserva la configuración editable; en los archetypes anteriores
reinicia los controles y conserva los intentos; R permite recuperar cajas
atascadas sin borrar misiones anteriores. Las pistas y la información de capacidad
están disponibles sin requerir llamadas de red.

Los solvers están acotados: hasta 7 interruptores, 4096 configuraciones completas de
rutas, 4096 grafos de conexiones, 4096 repartos/configuraciones de cada nuevo
archetype y 180000 estados de bloques. Un puzzle que excede
el presupuesto se rechaza.
La prueba educativa elimina restricciones por `ruleId` y exige que cambie el conjunto
de soluciones. La evidencia debe aparecer literalmente en el material, normalizando
espacios y mayúsculas.

`randomSuccessProbability` mide soluciones válidas entre configuraciones completas
equiprobables (permutaciones de interruptores, elecciones de rutas o asignaciones de
bloques a metas, o subconjuntos de enlaces de `node_connect`). Este último también
reporta `randomSuccessRate` con 256 ensayos reproducibles. No pretende demostrar
una probabilidad universal sobre cualquier
estrategia de clics. Los nuevos archetypes calculan además el ratio de
configuraciones completas y toman el máximo, para no diluirlo con opciones vacías.
La evaluación semántica del juez sigue siendo necesaria: una
restricción causal por sí sola no demuestra calidad pedagógica ni diversión.

## Generación y publicación

El Studio envía `course.gameplay: world`. Se conserva `POST /api/generate`, el job,
la consulta del estado y `/api/play/{course}/{chunk}/package`. La generación rápida
de aventura usa el nuevo flujo por defecto; `world_native=False` permite usar el
generador anterior de forma explícita. Los paquetes ya existentes siguen usando
sus respectivos reproductores.

```text
Material + contexto
    → PuzzleBlueprint (reglas, evidencia, misión, mecánica y diálogos)
    → compilador WorldSpec v2
    → schema + referencias + solver + recorrido espacial + prueba educativa
    → reproducción del recorrido en Node con el motor real
    → Playwright/Chromium con entradas de teclado, recarga y móvil
    → juez IA: 4 categorías de 25 puntos, mínimo 85 y ninguna objeción
    → publicación del World Package
    → KnowledgeGraph con citas y posiciones en la fuente
    → contexto acotado para la siguiente lección
    → boss final que combina habilidades anteriores
    → composición de campaña + recorrido real entre regiones
```

Cada candidato pasa todos los controles deterministas antes de llegar al juez.
Hay hasta tres intentos de diseño/reparación. Un fallo determinista siempre veta la
publicación, incluso si el juez dice `approved: true`. El escritor vuelve a comprobar
el hash y el contrato después de la espera del juez.
El contexto entre lecciones se obtiene sin nuevas llamadas de IA: conserva hasta
12 reglas, 6000 caracteres de citas y 12000 caracteres JSON. Las citas de repaso
se incorporan al material efectivo sin superar 60000 caracteres. Esto describe
contenido presentado anteriormente; no afirma que el alumno ya lo domine.

El rol histórico `role: boss` (distinto del nuevo BossBlueprint multiphase) exige de 2 a 4 habilidades previas, al menos seis acciones y las mismas
pruebas de causalidad, solución y recuperación. La última lección solicita este
rol. `difficulty: hard` también exige seis acciones verificables. El boss prehecho
transfiere capacidad y entrega a cinco emisores y tres routers; no añade combate.

El fallback solo reutiliza una versión previamente aprobada de **los mismos apuntes**,
con evidencia, hash, juez y pruebas nuevamente comprobados. Si no existe, el job
falla de forma explícita y no publica un puzzle ajeno al material.

Los tests de integración usan respuestas de modelo controladas y un juez simulado;
las pruebas del motor y navegador sí se ejecutan realmente. No se ha medido la tasa
de aprobación ni la calidad educativa de un proveedor LLM real en esta entrega.

La compatibilidad actual conserva `games/<chunk>/game.pkg.json` y añade:

```text
games/<chunk>/campaign/
  campaign.json
  world.json
  knowledge.json
  quests.json
  dialogues.json
  quality.json
  puzzles/<id>.json
  regions/<id>.json
```

`knowledge.json` contiene conceptos, habilidades, reglas, acciones, citas literales
con posiciones y relaciones verificadas. Se distinguen `source_fact`,
`design_inference` y `narrative_fiction`. El grafo deriva del diseño validado y
conserva trazabilidad; no demuestra por sí solo la corrección semántica del diseño.

El curso añade `campaign/game.pkg.json`, `campaign/index.html`, `campaign.json` y
`knowledge.json`. El paquete JSON incluye todos los datos de juego y se reemplaza
atómicamente después de comprobar las transiciones en Chromium. Los archivos
auxiliares se reemplazan individualmente: no hay una transacción de directorio.

La API conserva los contratos V1 y añade `POST /api/v2/generate`,
`GET /api/v2/campaigns/{course_id}` y su variante `/package`.
`/play?course={course_id}` abre la campaña; los enlaces existentes por lección
también reanudan la campaña cuando la región corresponde al paquete publicado.

## Motor, progreso y pruebas

`world/core.js` contiene WorldEngine, SaveSystem y árbitros puros compartidos
entre el navegador y las pruebas Node. EventBus, FlagSystem, QuestSystem y DialogueSystem
están extraídos en archivos propios dentro de `engine/world/`. Conservan las interfaces
del motor y acceden a su estado autoritativo, también después de cargar una partida.
Cada mundo tiene un bus interno para sus sistemas; el bus público compartido de campaña
recibe observaciones sin activar misiones o diálogos de otra región con los mismos IDs.
La capa DOM/canvas está en `world/runtime.js`.
El motor emite `entity.interacted`, `npc.dialogue.completed`, `puzzle.solved`,
`puzzle.failed`, `puzzle.reset`, `world.flag.set`, `quest.started`, `quest.completed`,
`learning.observation` y `region.completed`.

El guardado está separado por curso, lección y hash del mundo, o por hash de campaña.
Una recarga conserva la región actual y no permite saltar una región previa sin
completar. Puertas, XP e inventario
se reconstruyen a partir de soluciones válidas, no de flags aisladas del guardado.
Una carga duplicada no duplica recompensas y una posición corrupta tras una puerta
cerrada se descarta. Un puzzle terminado no vuelve a producir observaciones BKT.
La telemetría conserva rutas correctas/incorrectas, congestión, pistas, tiempo,
reinicios e intentos por habilidad, además de acciones correctas/incorrectas,
pasos y tiempo en milisegundos. Los diálogos completados conservan sus flags.
Las pistas tienen nivel 0 (ninguna), 1 (conceptual), 2 (estrategia según el estado),
3 (acción concreta) y 4 (ayuda explícita). El nivel inicial no muestra la pista
escrita por el diseñador. Las utilidades que exponen el motor solo se activan en paquetes
de prueba; la publicación normal no expone `window.worldEngine`.

La red conserva los cables y cargas del último envío fallido hasta reiniciar o
cambiar una conexión. La sobrecarga aparece en el router y la consola; resolver
enciende sus luces y abre la compuerta física. Al cargar, ese feedback se recalcula
desde las rutas, sin confiar en cargas o éxitos almacenados. La telemetría de rutas
correctas exige llegar al destino sin atravesar nodos congestionados; las observaciones
BKT de entrega y capacidad siguen evaluándose por separado.

El E2E `tests/test_world_native_routing.py` usa el reproductor servido por la API real
con transporte ASGI aislado: NPC → misión → cableado → congestión → recarga → pista →
reset → solución → energía/puerta → reacción del NPC → cruzar la puerta → recarga.
Solo utiliza teclado para jugar; comprueba píxeles de consola/puerta/mapa y conserva
la identidad de WorldEngine y del canvas durante cada recorrido. Pruebas negativas
inyectan y retiran iframe, overlay y otro canvas, o esconden/repintan el mapa, y exigen
que el detector falle. El E2E del QualityGate utiliza el mismo observador de continuidad
para detectar UI separada incluso si desaparece antes del final.

`tests/test_world_systems.py` cubre aislamiento de eventos, rehidratación, feedback
manipulado, niveles de pista, veto de un solver fallido ante juez perfecto y 256
configuraciones aleatorias reproducibles de red, comparadas con el solver Python.
Cada fallo aleatorio se reinicia, resuelve y carga en el motor JS. La tasa se refiere
a esas configuraciones, no a todas las estrategias posibles de un jugador.

Los arquetipos iniciales y los nuevos pilares tienen regresiones de fallo y recuperación
contra el motor real. Las siete reproducciones de la revisión inicial ya son tests
obligatorios, sin `xfail`. Se corrigió además la limpieza de PDF de dos páginas y
se recuperaron contratos V1 en nuevos archivos, preservando los borrados anteriores.

OpenCode corrigió el cliente de generación: identidades de caché basadas en el hash
de la clave completa y URL normalizada; prioridad de modelo de etapa, selección
explícita y configuración global. Las pruebas usan clientes controlados sin gasto
en proveedores externos.

`pytest.ini` recoge también los tres contratos con nombres no convencionales. Se
añadió únicamente el import que faltaba en `not_exam.py`; sus condiciones se mantienen.
Los borrados preexistentes de la suite anterior se preservaron. Los tests nuevos
incluyen contratos de PDF/PPTX, API, paquetes y BKT relacionados con esta migración;
esto no equivale a recuperar toda la cobertura histórica borrada.

## V2.2 — Elegibilidad y selector determinista

Los tres pilares quedaron congelados en `306d485`, sincronizado con `main`,
con **366 tests aprobados** antes de esta fase. El selector posterior se describe
en [MECHANIC_SELECTOR.md](MECHANIC_SELECTOR.md).

El flujo nuevo es fuente → grafo de estructura educativa → objetivo/subgrafo →
features → perfiles de elegibilidad → selección → Blueprint → compilador → gate.
`AUTO` puede devolver `NO_ELIGIBLE_MECHANIC` o `AMBIGUOUS_MECHANIC_SELECTION`;
no fuerza un puzzle ni llama a un Planner IA. Conserva authoring forzado compatible
y la entrada legacy existente. Cada objetivo puede seleccionar una mecánica distinta.

El QualityGate incluye `mechanicEligibility` y razones/evidencia por puzzle.
Los contratos de generación restringen los schemas a `allowedMechanics` y aportan
`eligibleMechanics` y `recommendedMechanic`. Una sugerencia IA no puede superar
el veto determinista.

```sh
.venv/bin/python -m mindcrafted.generator.world_tools check --selector-demo --output output/mechanic-selector
```

La demo selecciona los tres pilares por objetivo y los ejecuta en el mismo canvas.
La suite incluye E2E de AUTO con mocks y campaña mixta, además de resultados con
fragmentos académicos y un capítulo completo de OSTEP. Los límites lingüísticos
y de cobertura se documentan explícitamente; no equivalen a validación pedagógica.
El milestone del selector precede al Boss multiphase; no crea otro selector.

## Límites y siguientes fases

- La auditoría completa y la separación legacy/canónico están en `WORLD_V2_AUDIT.md`.
- Los tres pilares `node_connect`, `resource_balance` y `machine_configuration`
  incorporan contratos, solver, simulación, recuperación, persistencia, BKT,
  generación con mocks y E2E. La campaña mixta verifica aislamiento y transiciones.
  La generación con LLM real sigue como Integration Gate pendiente.
- El sistema compuesto de 2–4 fases se documenta en
  [MULTIPHASE_BOSSES.md](MULTIPHASE_BOSSES.md). Reutiliza los tres pilares, verifica
  todas las transiciones y conserva práctica previa, recuperación y BKT por fase.
  `world_tools check --boss-demo 3` exporta la campaña de desarrollo completa.
- Structured Outputs en el protocolo y la separación retry/repair están
  implementados en [V2.1.1](RELIABLE_AI_GENERATION.md); la aprobación de generación
  real depende de la evidencia enlazada allí. La Agent API restringida se describe
  en [AGENT_API.md](AGENT_API.md). La detección semántica de spoilers sigue pendiente.
- Planificación espacial libre, campañas ramificadas y misiones con dependencias
  entre regiones. La campaña actual avanza por regiones en orden.
- Enemigos y secretos. No forman parte de esta versión.
- `custom_world_puzzle`: actualmente se rechaza; requiere una extensión declarativa
  y más validadores antes de habilitarse. No se permite JavaScript generado.
- Pruebas pedagógicas con estudiantes y modelos reales.

## Skills seleccionadas

Se consultó el catálogo oficial con la skill `skill-installer`. No se instalaron
skills globales: la petición era buscarlas y verificarlas. Las dependencias Python
de tests sí se instalaron en `.venv` y se declararon en requirements.

| Prioridad | Skill oficial | Aplicación |
| --- | --- | --- |
| 1 | [playwright](https://github.com/openai/skills/blob/main/skills/.curated/playwright/SKILL.md) | Recorridos de juego reales, regresiones del DOM, capturas y móvil |
| 2 | [security-best-practices](https://github.com/openai/skills/blob/main/skills/.curated/security-best-practices/SKILL.md) | Revisión del backend Python y del frontend JS que consume contenido de IA |
| 3 | [pdf](https://github.com/openai/skills/blob/main/skills/.curated/pdf/SKILL.md) | Revisar contenido y presentación del material educativo de entrada |

`playwright-interactive` es opcional para depuración visual persistente. Para esta
suite reproducible se utilizó Playwright desde Python. La skill `imagegen` no es
necesaria para este cambio: se reutilizaron el sprite y la fuente existentes.


## V2.4 — Agent API restringida

[AGENT_API.md](AGENT_API.md) documenta el dispatcher existente extendido con
orquestación configurable, comandos estructurados, reparación acotada, Boss
compuesto y publicación autorizada por la aplicación. Reutiliza todos los gates
y mantiene TEST_ONLY_JUDGE separado de aprobación IA real. No introduce Planner,
NPC dinámicos ni nuevos archetypes. El flujo es opt-in y conserva los endpoints V1.

## V2.5 — AI Planner

[AI_PLANNER.md](AI_PLANNER.md) describe CampaignPlan, evidencia de fuente,
prerrequisitos, regiones y quests, selección por ajuste educativo y planificación
de Boss con habilidades realmente practicadas. Usa Agent API y su reparación
existente; cada mundo conserva solver, QualityGate, Judge y publicación protegida.
El Planner no ejecuta gameplay ni aprueba campañas por sí mismo.

## V2.6 — NPC y pistas contextuales

[DYNAMIC_NPCS.md](DYNAMIC_NPCS.md) documenta contexto acotado de estado real,
memoria estructurada, hints 0–4, lectura BKT y perfiles del Planner. DialogueSystem
conserva sus efectos estáticos; la IA solo propone redacción restringida. La respuesta
contextual es inmediata y funciona offline. No se cambian dificultad ni archetypes.

## V2.7 — Future adaptive practice

Optional validated EASY/NORMAL/HARD catalogs select a future practice region from
read-only BKT and repeated performance. Active puzzles, objectives and Boss phases
stay frozen, including reload. See [ADAPTIVE_DIFFICULTY.md](ADAPTIVE_DIFFICULTY.md)
for policy, catalog validation, publication limits and browser trajectories.

## V2.8 — Más mecánicas y material propio

[GENERATIVE_VARIETY.md](GENERATIVE_VARIETY.md) añade `classification_zones` y
`timeline_path` y mide la variedad. [MATERIAL_FLOW.md](MATERIAL_FLOW.md) describe cómo
unos apuntes se convierten en una aventura sin necesidad de un modelo.

## V2.9 — Experiencia de juego

Todo sigue ocurriendo en **un canvas y un WorldEngine**. La interfaz vive alrededor del
mapa y nunca resuelve un reto.

| Elemento | Dónde | Comportamiento |
| --- | --- | --- |
| Inicio, pausa y nueva partida | `runtime.js`, `#menu` | Cualquier tecla de juego empieza. En pausa el mundo no responde. Borrar el avance pide confirmación |
| Objetivo, mapa y progreso | Franja sobre el mapa | El mapa se dibuja con elementos SVG creados por código |
| Paisaje y personajes | `scenery.js` | Un lugar por región y seis personajes originales dibujados con rectángulos |
| Consecuencias | Capa de suelo | Cada zona resuelta recupera el color; la puerta física se abre |
| Epílogo | `#completion` | Aparece solo con todas las regiones completadas |
| Sonido | Cabecera | Tonos sintetizados; se puede silenciar y se recuerda |

El compilador coloca decorados sólidos en celdas que no estorban (`scatter` en `world.py`);
el solver y el recorrido real los tienen en cuenta. El arte se sirve desde `/art` y se
incrusta en las exportaciones para que funcionen sin servidor.

**Guardado.** El avance está ligado al hash del mundo. Un guardado de otra versión o de un
paquete modificado se ignora y la partida empieza limpia: es preferible a restaurar un
estado que ya no corresponde. Puertas, XP y finales se recalculan a partir de soluciones
válidas; `tests/test_save_robustness.py` daña 1500 guardados con semilla fija y comprueba
que ninguno concede progreso.

**Demostración.** `/play?demo=1` abre la campaña de `mindcrafted/demo/`. Se reconstruye con
`python -m mindcrafted.generator.demo_campaign` y una prueba exige que el paquete incluido
sea exactamente el que producen sus apuntes.
