"""Single registry of deterministic archetypes. No archetype list is repeated elsewhere.

Editable modules share one contract: CONTROLS, validate, initial, transition,
simulate(m, state, ignored_rule), states(m), actions(m, state) and solve(puzzle).
"""
from . import classification_zones, machine_configuration, node_connect, resource_balance, timeline_path

EDITABLE = {"resource_balance": resource_balance, "machine_configuration": machine_configuration,
            "classification_zones": classification_zones, "timeline_path": timeline_path}
MODULES = {"node_connect": node_connect, **EDITABLE}
NAMES = tuple(MODULES)

SCHEMA_VERSION = "world-blueprint-2"


def controls(mechanics):
    """Physical objects of an editable archetype with their entity type."""
    return [(control, kind) for group, kind in EDITABLE[mechanics["archetype"]].CONTROLS for control in mechanics[group]]


CONTROL_TYPES = {name: {kind for _, kind in module.CONTROLS} for name, module in EDITABLE.items()}
CONTROL_TYPES.update(node_connect={"connection_node"}, switch_sequence={"switch"},
                     route_network={"router"}, push_blocks={"goal"})


def schema_version(archetype=None):
    return SCHEMA_VERSION + ("/" + archetype.replace("_", "-") + "-1" if archetype in MODULES else "")
