/* Physical taxonomy: objects travel to the zone whose criterion they meet. */
(function (root) {
  'use strict';
  const {finiteState: finite} = typeof module !== 'undefined' ? require('./finite-state.js') : root.MindCraftedWorld;
  const domains = m => Object.fromEntries(m.items.map(i => [i.id, [null, ...m.zones.map(z => z.id)]]));
  const initial = m => finite.initial(domains(m));
  const accepts = (rule, item) => rule.requires.every(p => item.properties.includes(p)) &&
    !(rule.excludes || []).some(p => item.properties.includes(p));
  function result(m, placement, ignoredRule = null) {
    finite.check(domains(m), placement);
    const rules = Object.fromEntries([...m.classificationRules, ...m.goals].map(r => [r.ruleId, true]));
    const misplaced = new Set(), zones = new Set();
    for (const item of m.items) for (const rule of m.classificationRules) {
      if (rule.zone !== placement[item.id] || rule.ruleId === ignoredRule || accepts(rule, item)) continue;
      rules[rule.ruleId] = false; misplaced.add(item.id); zones.add(rule.zone);
    }
    const unassigned = Object.keys(placement).filter(id => placement[id] === null).sort();
    for (const goal of m.goals) if (goal.ruleId !== ignoredRule) rules[goal.ruleId] &&= !unassigned.length;
    return {ok: Object.values(rules).every(Boolean), rules, configuration: {...placement},
      misplaced: [...misplaced].sort(), affectedZones: [...zones].sort(), unassigned};
  }
  function transition(m, state, action) {
    if (!state || typeof state !== 'object' || Object.keys(state).length !== 2 || !('configuration' in state) || !('carrying' in state))
      throw new Error('STATE_ERROR: falta la ubicación o el objeto transportado');
    const {configuration, carrying} = state, choices = domains(m);
    finite.check(choices, configuration);
    if (carrying !== null && (!Object.hasOwn(choices, carrying) || configuration[carrying] !== null))
      throw new Error('STATE_ERROR: objeto transportado inválido');
    const size = action ? Object.keys(action).length : 0;
    if (size === 1 && action.type === 'reset') return {configuration: initial(m), carrying: null};
    if (size === 1 && action.type === 'submit') return {configuration: {...configuration}, carrying};
    const control = action?.controlId, zone = m.zones.some(z => z.id === control);
    if (size !== 2 || action.type !== 'control' || typeof control !== 'string' || !(zone || Object.hasOwn(choices, control)))
      throw new Error('ACTION_ERROR: acción no declarada');
    if (!zone) return {configuration: {...configuration, [control]: null}, carrying: carrying === control ? null : control};
    if (carrying !== null) return {configuration: {...configuration, [carrying]: control}, carrying: null};
    const stored = m.items.map(i => i.id).filter(id => configuration[id] === control).at(-1);
    return stored ? {configuration: {...configuration, [stored]: null}, carrying: stored} : {configuration: {...configuration}, carrying: null};
  }
  const classificationZones = {domains, initial, result, transition};
  Object.assign(root.MindCraftedWorld ||= {}, {classificationZones});
  if (typeof module !== 'undefined') module.exports = {classificationZones};
})(typeof window === 'undefined' ? globalThis : window);
