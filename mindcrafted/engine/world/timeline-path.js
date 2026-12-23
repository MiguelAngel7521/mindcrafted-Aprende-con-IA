/* Causal processes walked in order; the route is the player's answer. */
(function (root) {
  'use strict';
  function check(m, path) {
    if (!Array.isArray(path) || new Set(path).size !== path.length || !path.every(id => m.stages.some(s => s.id === id)))
      throw new Error('STATE_ERROR: recorrido con etapas desconocidas o repetidas');
  }
  function result(m, path, ignoredRule = null) {
    check(m, path);
    const rules = Object.fromEntries([...m.timelineRules, ...m.goals].map(r => [r.ruleId, true]));
    const position = new Map(path.map((id, i) => [id, i]));
    const duration = m.stages.reduce((sum, s) => sum + (position.has(s.id) ? s.duration ?? 1 : 0), 0);
    const failures = [], affected = new Set();
    for (const rule of [...m.timelineRules, ...m.goals]) {
      if (rule.ruleId === ignoredRule) continue;
      let ok, stages;
      if (rule.kind === 'precedence') {
        stages = [rule.before, rule.after];
        ok = !(stages.every(id => position.has(id)) && position.get(rule.before) > position.get(rule.after));
      } else if (rule.kind === 'prerequisite') {
        stages = [rule.stage, ...rule.requires];
        ok = !position.has(rule.stage) || rule.requires.every(id => position.has(id) && position.get(id) < position.get(rule.stage));
      } else if (rule.kind === 'one_of') {
        stages = [...rule.stages]; ok = stages.filter(id => position.has(id)).length === 1;
      } else if (rule.kind === 'duration') {
        stages = m.stages.map(s => s.id).filter(id => position.has(id)); ok = duration <= rule.max;
      } else {
        stages = rule.stages.filter(id => !position.has(id)); ok = !stages.length;
      }
      rules[rule.ruleId] &&= ok;
      if (!ok) { stages.forEach(id => affected.add(id)); failures.push({kind: rule.kind, ruleId: rule.ruleId, stages}); }
    }
    return {ok: Object.values(rules).every(Boolean), rules, configuration: [...path], failures,
      affectedStages: [...affected].sort(), duration};
  }
  function transition(m, path, action) {
    check(m, path);
    const size = action ? Object.keys(action).length : 0;
    if (size === 1 && action.type === 'reset') return [];
    if (size === 1 && action.type === 'submit') return [...path];
    if (size !== 2 || action.type !== 'control' || !m.stages.some(s => s.id === action.controlId))
      throw new Error('ACTION_ERROR: acción no declarada');
    if (!path.includes(action.controlId)) return [...path, action.controlId];
    return path.at(-1) === action.controlId ? path.slice(0, -1) : [...path];
  }
  const timelinePath = {initial: () => [], result, transition};
  Object.assign(root.MindCraftedWorld ||= {}, {timelinePath});
  if (typeof module !== 'undefined') module.exports = {timelinePath};
})(typeof window === 'undefined' ? globalThis : window);
