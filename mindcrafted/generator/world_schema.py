"""Strict, data-only WorldSpec v2 schema. Export with world_tools schema."""

from pydantic import BaseModel, ConfigDict, Field
from typing import Annotated, Literal, Union
import re


Id = Annotated[str, Field(pattern=r"^[a-zA-Z][a-zA-Z0-9_-]{0,63}$")]
Text = Annotated[str, Field(min_length=1, max_length=2000)]
Coord = Annotated[int, Field(ge=0, le=256)]


class Data(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Point(Data):
    x: Coord
    y: Coord


class Rule(Data):
    id: Id
    skill: Text
    description: Text
    evidence: Annotated[str, Field(min_length=15, max_length=2000)]


class Knowledge(Data):
    concept: Text
    learning_action: Annotated[str, Field(min_length=15, max_length=2000)]
    requiredRules: Annotated[list[Rule], Field(min_length=1, max_length=12)]


class Switch(Data):
    id: Id
    label: Text


class OrderRule(Data):
    before: Id
    after: Id
    ruleId: Id


class Sequence(Data):
    archetype: Literal["switch_sequence"]
    switches: Annotated[list[Switch], Field(min_length=4, max_length=7)]
    constraints: Annotated[list[OrderRule], Field(min_length=1, max_length=12)]


class NetworkNode(Data):
    id: Id
    label: Text
    capacity: Annotated[int, Field(ge=1, le=100)]
    ruleId: Id


class Edge(Data):
    source: Id
    target: Id


class Packet(Data):
    id: Id
    source: Id
    target: Id
    amount: Annotated[int, Field(ge=1, le=100)]
    ruleId: Id


class Network(Data):
    archetype: Literal["route_network"]
    nodes: Annotated[list[NetworkNode], Field(min_length=3, max_length=10)]
    edges: Annotated[list[Edge], Field(min_length=2, max_length=24)]
    packets: Annotated[list[Packet], Field(min_length=1, max_length=6)]


class ConnectionNode(Data):
    id: Id
    label: Text
    kind: Id


class ConnectionEdge(Edge):
    id: Id


class KindPair(Data):
    sourceKind: Id
    targetKind: Id


class CompatibleConnections(Data):
    kind: Literal["compatible"]
    allowed: Annotated[list[KindPair], Field(min_length=1, max_length=32)]
    ruleId: Id


class ConnectionDegree(Data):
    kind: Literal["degree"]
    node: Id
    direction: Literal["in", "out"]
    min: Annotated[int, Field(ge=0, le=7)]
    max: Annotated[int, Field(ge=0, le=7)]
    ruleId: Id


class AcyclicConnections(Data):
    kind: Literal["acyclic"]
    ruleId: Id


ConnectionRule = Annotated[Union[CompatibleConnections, ConnectionDegree, AcyclicConnections], Field(discriminator="kind")]


class ConnectionGoal(Edge):
    ruleId: Id


class NodeConnect(Data):
    archetype: Literal["node_connect"]
    schemaVersion: Literal[1]
    nodes: Annotated[list[ConnectionNode], Field(min_length=3, max_length=8)]
    edges: Annotated[list[ConnectionEdge], Field(min_length=2, max_length=12)]
    connectionRules: Annotated[list[ConnectionRule], Field(min_length=1, max_length=12)]
    goals: Annotated[list[ConnectionGoal], Field(min_length=1, max_length=8)]


class ResourceLoad(ConnectionNode):
    amount: Annotated[int, Field(ge=1, le=100)]


class ResourceCapacity(Data):
    target: Id
    min: Annotated[int, Field(ge=0, le=600)]
    max: Annotated[int, Field(ge=1, le=600)]


class ResourceLimits(Data):
    kind: Literal["capacity"]
    limits: Annotated[list[ResourceCapacity], Field(min_length=1, max_length=4)]
    ruleId: Id


class ResourceComplete(Data):
    kind: Literal["all_assigned"]
    ruleId: Id


class ResourceBalance(Data):
    archetype: Literal["resource_balance"]
    schemaVersion: Literal[1]
    loads: Annotated[list[ResourceLoad], Field(min_length=2, max_length=6)]
    targets: Annotated[list[ConnectionNode], Field(min_length=2, max_length=4)]
    allocationRules: Annotated[list[Annotated[Union[CompatibleConnections, ResourceLimits], Field(discriminator="kind")]], Field(min_length=2, max_length=8)]
    goals: Annotated[list[ResourceComplete], Field(min_length=1, max_length=1)]


class MachineSlot(Switch):
    components: Annotated[list[Id], Field(min_length=2, max_length=4)]


class ParameterValue(Switch):
    quantity: Annotated[int, Field(ge=0, le=100)] | None


class MachineParameter(Switch):
    values: Annotated[list[ParameterValue], Field(min_length=2, max_length=5)]
    initial: Id


class ConfigurationCondition(Data):
    control: Id
    values: Annotated[list[Id | None], Field(min_length=1, max_length=5)]


class ConfigurationRequired(Data):
    kind: Literal["required"]
    condition: ConfigurationCondition
    ruleId: Id


class ConfigurationDependency(Data):
    kind: Literal["dependency"]
    when: ConfigurationCondition
    then: ConfigurationCondition
    ruleId: Id


class ConfigurationExclusion(Data):
    kind: Literal["exclusion"]
    left: ConfigurationCondition
    right: ConfigurationCondition
    ruleId: Id


class ConfigurationRange(Data):
    kind: Literal["range"]
    control: Id
    min: Annotated[int, Field(ge=0, le=100)]
    max: Annotated[int, Field(ge=0, le=100)]
    ruleId: Id


class ConfigurationCost(Data):
    value: Id
    amount: Annotated[int, Field(ge=0, le=100)]


class ConfigurationTerm(Data):
    control: Id
    costs: Annotated[list[ConfigurationCost], Field(min_length=2, max_length=5)]


class ConfigurationCapacity(Data):
    kind: Literal["capacity"]
    terms: Annotated[list[ConfigurationTerm], Field(min_length=1, max_length=8)]
    max: Annotated[int, Field(ge=0, le=800)]
    unit: Text
    ruleId: Id


ConfigurationRule = Annotated[Union[ConfigurationRequired, ConfigurationDependency, ConfigurationExclusion,
                                   ConfigurationRange, ConfigurationCapacity], Field(discriminator="kind")]


class ConfigurationTradeoff(Data):
    control: Id
    preferredValues: Annotated[list[Id], Field(min_length=1, max_length=4)]
    reason: Text


class MachineConfiguration(Data):
    archetype: Literal["machine_configuration"]
    schemaVersion: Literal[1]
    machine: Switch
    components: Annotated[list[Switch], Field(min_length=2, max_length=8)]
    slots: Annotated[list[MachineSlot], Field(min_length=1, max_length=4)]
    parameters: Annotated[list[MachineParameter], Field(min_length=1, max_length=4)]
    configurationRules: Annotated[list[ConfigurationRule], Field(min_length=1, max_length=12)]
    goals: Annotated[list[ConfigurationRequired], Field(min_length=1, max_length=8)]
    tradeoffs: Annotated[list[ConfigurationTradeoff], Field(max_length=4)] = []


class ClassificationItem(Switch):
    clue: Text
    properties: Annotated[list[Id], Field(min_length=1, max_length=6)]


class ZoneMembership(Data):
    kind: Literal["membership"]
    zone: Id
    requires: Annotated[list[Id], Field(min_length=1, max_length=3)]
    excludes: Annotated[list[Id], Field(max_length=3)] = []
    ruleId: Id


class AllClassified(Data):
    kind: Literal["all_classified"]
    ruleId: Id


class ClassificationZones(Data):
    archetype: Literal["classification_zones"]
    schemaVersion: Literal[1]
    properties: Annotated[list[Switch], Field(min_length=2, max_length=10)]
    items: Annotated[list[ClassificationItem], Field(min_length=3, max_length=6)]
    zones: Annotated[list[Switch], Field(min_length=2, max_length=4)]
    classificationRules: Annotated[list[ZoneMembership], Field(min_length=2, max_length=8)]
    goals: Annotated[list[AllClassified], Field(min_length=1, max_length=1)]


class TimelineStage(Switch):
    optional: bool = False
    duration: Annotated[int, Field(ge=1, le=100)] = 1


class TimelinePrecedence(Data):
    kind: Literal["precedence"]
    before: Id
    after: Id
    ruleId: Id


class TimelinePrerequisite(Data):
    kind: Literal["prerequisite"]
    stage: Id
    requires: Annotated[list[Id], Field(min_length=1, max_length=3)]
    ruleId: Id


class TimelineBranch(Data):
    kind: Literal["one_of"]
    stages: Annotated[list[Id], Field(min_length=2, max_length=3)]
    ruleId: Id


class TimelineDuration(Data):
    kind: Literal["duration"]
    max: Annotated[int, Field(ge=1, le=600)]
    unit: Text
    ruleId: Id


TimelineRule = Annotated[Union[TimelinePrecedence, TimelinePrerequisite, TimelineBranch, TimelineDuration],
                         Field(discriminator="kind")]


class TimelineGoal(Data):
    kind: Literal["complete"]
    stages: Annotated[list[Id], Field(min_length=2, max_length=6)]
    order: Literal["strict", "partial"]
    ruleId: Id


class TimelinePath(Data):
    archetype: Literal["timeline_path"]
    schemaVersion: Literal[1]
    stages: Annotated[list[TimelineStage], Field(min_length=4, max_length=6)]
    timelineRules: Annotated[list[TimelineRule], Field(min_length=2, max_length=10)]
    goals: Annotated[list[TimelineGoal], Field(min_length=1, max_length=1)]


class Block(Point):
    id: Id
    kind: Id
    ruleId: Id


class Goal(Point):
    id: Id
    label: Text
    accepts: Annotated[list[Id], Field(min_length=1, max_length=6)]
    ruleId: Id


class Blocks(Data):
    archetype: Literal["push_blocks"]
    board: Annotated[list[Annotated[str, Field(pattern=r"^[.#]{4,10}$")]], Field(min_length=4, max_length=9)]
    spawn: Point
    blocks: Annotated[list[Block], Field(min_length=1, max_length=4)]
    goals: Annotated[list[Goal], Field(min_length=2, max_length=6)]


Mechanics = Annotated[Union[Sequence, Network, Blocks, NodeConnect, ResourceBalance, MachineConfiguration,
                            ClassificationZones, TimelinePath], Field(discriminator="archetype")]


class BlueprintPuzzle(Data):
    id: Id
    title: Text
    objective: Text
    knowledge: Knowledge
    mechanics: Mechanics
    hint: Text
    introduction: Text
    reflection: Text
    role: Literal["challenge", "boss"] = "challenge"


class Blueprint(Data):
    title: Text
    introduction: Text
    puzzles: Annotated[list[BlueprintPuzzle], Field(min_length=1, max_length=3)]


class Player(Point):
    controllable: Literal[True]
    spawnRegion: Id


class Entity(Point):
    id: Id
    type: Literal["npc", "console", "switch", "router", "connection_node", "resource_load", "resource_target", "machine_slot", "machine_parameter", "classification_item", "classification_zone", "timeline_stage", "door", "exit", "goal"]
    label: Text
    puzzleId: Id | None = None
    controlId: Id | None = None
    dialogueId: Id | None = None
    requiresFlag: Id | None = None


class Region(Data):
    id: Id
    title: Text
    width: Annotated[int, Field(ge=8, le=100)]
    height: Annotated[int, Field(ge=8, le=30)]
    tiles: Annotated[list[str], Field(min_length=8, max_length=30)]
    entities: Annotated[list[Entity], Field(min_length=1, max_length=100)]


class Trigger(Data):
    event: Literal["entity.interacted", "puzzle.solved"]
    entityId: Id | None = None
    puzzleId: Id | None = None


class Line(Data):
    speaker: Text
    text: Text


class Effect(Data):
    type: Literal["setFlag", "startQuest"]
    target: Id


class Dialogue(Data):
    id: Id
    trigger: Trigger
    speaker: Id
    lines: Annotated[list[Line], Field(min_length=1, max_length=8)]
    onComplete: Annotated[list[Effect], Field(max_length=8)]


class Quest(Data):
    id: Id
    title: Text
    puzzleId: Id
    giver: Id


class Anchor(Data):
    region: Id
    anchorEntity: Id
    offset: Point


class Success(Data):
    setFlags: Annotated[list[Id], Field(min_length=1, max_length=8)]
    xp: Annotated[int, Field(ge=0, le=1000)]
    openEntity: Id
    dialogue: Id


class Failure(Data):
    autoReset: bool
    hintAfterAttempts: Annotated[int, Field(ge=1, le=10)]
    worldEffect: Literal["power_loss"]


class Difficulty(Data):
    level: Literal["normal", "calm", "study", "hard"] = "normal"
    minSolutionSteps: Annotated[int, Field(ge=1, le=250)]
    maxSolutionSteps: Annotated[int, Field(ge=1, le=250)]
    randomSuccessProbabilityMax: Annotated[float, Field(gt=0, le=0.1)]


class Puzzle(BlueprintPuzzle):
    runtime: Literal["world"]
    archetype: Literal["switch_sequence", "route_network", "push_blocks", "node_connect", "resource_balance", "machine_configuration", "classification_zones", "timeline_path"]
    mandatory: Literal[True]
    resettable: Literal[True]
    world: Anchor
    success: Success
    failure: Failure
    difficulty: Difficulty
    prerequisites: Annotated[list[Id], Field(max_length=24)] = []


class BossVariable(Data):
    id: Id
    label: Text
    values: Annotated[list[Annotated[int, Field(ge=1, le=100)]], Field(min_length=2, max_length=3)]


class BossCase(Data):
    when: Id | bool | None
    value: Annotated[int, Field(ge=1, le=100)]


class BossOutput(Data):
    variable: Id
    kind: Literal["edge_present", "configuration_value", "stage_visited"]
    controlId: Id
    cases: Annotated[list[BossCase], Field(min_length=2, max_length=6)]
    ruleId: Id
    evidence: Annotated[str, Field(min_length=15, max_length=2000)]


class BossBinding(Data):
    variable: Id
    kind: Literal["resource_capacity", "machine_capacity"]
    ruleId: Id
    targetId: Id | None
    evidence: Annotated[str, Field(min_length=15, max_length=2000)]


class BossPhase(Data):
    id: Id
    next: Id | None
    exports: Annotated[list[BossOutput], Field(max_length=2)]
    bindings: Annotated[list[BossBinding], Field(max_length=2)]


class BossPhaseBlueprint(BossPhase):
    puzzle: BlueprintPuzzle


class BossPhaseSpec(BossPhase):
    puzzleId: Id


class BossCompletion(Data):
    flag: Id
    xpBonus: Annotated[int, Field(ge=0, le=200)]
    description: Text


class BossContract(Data):
    schemaVersion: Literal[1]
    id: Id
    title: Text
    requiredSkills: Annotated[list[Text], Field(min_length=2, max_length=24)]
    requiredConcepts: Annotated[list[Text], Field(min_length=2, max_length=4)]
    sharedState: Annotated[list[BossVariable], Field(max_length=3)]
    failurePolicy: Literal["retry_current", "checkpoint"]
    hintPolicy: Literal["current_phase"]
    completion: BossCompletion


class BossBlueprint(BossContract):
    introduction: Text
    phases: Annotated[list[BossPhaseBlueprint], Field(min_length=2, max_length=4)]


class BossSpec(BossContract):
    phases: Annotated[list[BossPhaseSpec], Field(min_length=2, max_length=4)]


class WorldSpec(Data):
    version: Literal[2]
    id: Id
    title: Text
    introduction: Text
    priorSkills: Annotated[list[Text], Field(max_length=24)] = []
    bosses: Annotated[list[BossSpec], Field(max_length=1)] = []
    player: Player
    regions: Annotated[list[Region], Field(min_length=1, max_length=1)]
    puzzles: Annotated[list[Puzzle], Field(min_length=1, max_length=24)]
    quests: Annotated[list[Quest], Field(min_length=1, max_length=24)]
    dialogues: Annotated[list[Dialogue], Field(min_length=1, max_length=64)]


BOSS_BLUEPRINT_SCHEMA = BossBlueprint.model_json_schema()
WORLD_SCHEMA = WorldSpec.model_json_schema()
BLUEPRINT_SCHEMA = Blueprint.model_json_schema()

CampaignId = Annotated[str, Field(pattern=re.compile(r"^(?!\.{1,2}$)(?!.*\.\.)[a-zA-Z0-9_.-]{1,128}$"))]
Digest = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]


class DifficultyParameters(Data):
    choiceCount: Annotated[int, Field(ge=1, le=1000000)]
    constraintCount: Annotated[int, Field(ge=1, le=1000)]
    conceptCombinationCount: Annotated[int, Field(ge=1, le=24)]
    initialHintLevel: Literal[1]


class DifficultyVariant(Data):
    level: Literal['EASY', 'NORMAL', 'HARD']
    parameters: DifficultyParameters
    worldHash: Digest
    world: WorldSpec


class DifficultyPolicyConfig(Data):
    version: Literal[1] = 1
    low: Annotated[float, Field(ge=0, le=1)] = 0.45
    high: Annotated[float, Field(ge=0, le=1)] = 0.85
    minEvidence: Annotated[int, Field(ge=2, le=20)] = 2
    cooldown: Annotated[int, Field(ge=2, le=20)] = 2
    minDifficulty: Literal['EASY', 'NORMAL', 'HARD'] = 'EASY'
    maxDifficulty: Literal['EASY', 'NORMAL', 'HARD'] = 'HARD'
    maxStepChange: Literal[1] = 1


class AdaptiveRegion(Data):
    policyVersion: Literal[1]
    objective: Text
    base: Literal['EASY', 'NORMAL', 'HARD']
    policy: DifficultyPolicyConfig = Field(default_factory=DifficultyPolicyConfig)
    variants: Annotated[list[DifficultyVariant], Field(min_length=3, max_length=3)]


class CampaignRegion(Data):
    id: CampaignId
    worldHash: Digest
    sourceHash: Digest
    world: WorldSpec
    adaptive: AdaptiveRegion | None = None


class CampaignSpec(Data):
    format: Literal["mindcrafted-campaign"]
    version: Literal[2]
    id: CampaignId
    title: Text
    regions: Annotated[list[CampaignRegion], Field(min_length=1, max_length=24)]


CAMPAIGN_SCHEMA = CampaignSpec.model_json_schema()
