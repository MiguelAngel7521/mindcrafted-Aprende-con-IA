"""Regenerate the published JSON Schemas from their single Python source."""
import json
from pathlib import Path

from .world_schema import (BOSS_BLUEPRINT_SCHEMA, CAMPAIGN_SCHEMA, WORLD_SCHEMA, ClassificationZones,
                           MachineConfiguration, NodeConnect, ResourceBalance, TimelinePath)

DIRECTORY = Path(__file__).resolve().parents[1] / "engine/world"
SCHEMAS = {"world-v2": WORLD_SCHEMA, "campaign-v2": CAMPAIGN_SCHEMA, "boss-blueprint": BOSS_BLUEPRINT_SCHEMA,
           **{name: model.model_json_schema() for name, model in {
               "node-connect": NodeConnect, "resource-balance": ResourceBalance,
               "machine-configuration": MachineConfiguration, "classification-zones": ClassificationZones,
               "timeline-path": TimelinePath}.items()}}


def main():
    for name, schema in SCHEMAS.items():
        (DIRECTORY / f"{name}.schema.json").write_text(
            json.dumps(schema, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
