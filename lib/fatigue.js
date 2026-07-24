// Fatigue scoring engine — ported EXACTLY from the original Backstop client app.

const BREAKING = ['SL', 'CU', 'KC', 'SW', 'SC'];
const WEIGHTS = { velocity: 0.25, spin: 0.25, release: 0.25, extension: 0.15, bb_mix: 0.1 };

export const PITCH_NAMES = {
  FF: '4-Seam Fastball', SI: 'Sinker', FC: 'Cutter', SL: 'Slider', ST: 'Sweeper',
  CU: 'Curveball', KC: 'Knuckle Curve', CH: 'Changeup', FS: 'Split-Finger', SC: 'Screwball', SW: 'Sweeper',
};
const METRIC_LABEL = { release: 'Release drift', velocity: 'Velocity', spin: 'Spin', extension: 'Extension' };
const DRIVER_SHORT = { release: 'Rel', velocity: 'Velo', spin: 'Spin', extension: 'Ext' };

function median(arr) {  if (!arr.length) return null;
  const s = [...arr].sort((a, b) => a - b);
  const t = Math.floor(s.length / 2);
  return s.length % 2 === 0 ? (s[t - 1] + s[t]) / 2 : s[t];
}

function nameKey(s) {
  if (!s) return '';
  let v = String(s).toLowerCase().replace(/[.]/g, '').trim();
  if (v.includes(',')) { const parts = v.split(','); v = `${(parts[1] || '').trim()} ${(parts[0] || '').trim()}`; }
  const tokens = v.replace(/[^a-z\s]/g, ' ').split(/\s+/).filter((t) => t && !['jr', 'sr', 'ii', 'iii', 'iv'].includes(t)).sort();
  return tokens.join(' ');
}

function bbMixPct(pitches) {
  if (!pitches.length) return 0;
  return (pitches.filter((p) => p.pitch_type && BREAKING.includes(p.pitch_type)).length / pitches.length) * 100;
}

function byPitchType(pitches) {
  const groups = {};
  for (const p of pitches) {
    if (p.pitch_type) { (groups[p.pitch_type] = groups[p.pitch_type] || []).push(p); }
  }
  const out = {};
  for (const [pt, rows] of Object.entries(groups)) {
    const byDate = {};
    for (const r of rows) { (byDate[r.game_date] = byDate[r.game_date] || []).push(r); }
    const metricAvg = (key) => {
      const perGame = [];
      for (const rs of Object.values(byDate)) {
        const m = median(rs.map((x) => x[key]).filter((v) => typeof v === 'number' && Number.isFinite(v)));
        if (m !== null) perGame.push(m);
      }
      return perGame.length ? perGame.reduce((a, b) => a + b, 0) / perGame.length : null;
    };
    out[pt] = {
      velocity: metricAvg('velocity'),
      spin_rate: metricAvg('spin_rate'),
      release_pos_x: metricAvg('release_pos_x'),
      release_pos_z: metricAvg('release_pos_z'),
      extension: metricAvg('extension'),
      count: rows.length,
      appearance_count: Object.keys(byDate).length,
    };
  }
  return out;
}

export function category(score) {
  if (score >= 80) return { category: 'EXTREME', color: 'red' };
  if (score >= 60) return { category: 'HIGH', color: 'orange' };
  if (score >= 40) return { category: 'MODERATE', color: 'yellow' };
  if (score >= 20) return { category: 'LOW', color: 'lightgreen' };
  if (score >= 10) return { category: 'MINIMAL', color: 'green' };
  return { category: 'NONE', color: 'gray' };
}

const isFlagged = (p) => p.velocity_score >= 3 || p.spin_score >= 3 || p.release_score >= 3 || p.extension_score >= 3;

function getBaseline(pitches, mode = 'rolling') {
  const dates = [...new Set(pitches.map((p) => p.game_date))].sort();
  if (dates.length < 1) return null;
  const current = dates[dates.length - 1];
  const prior = dates.slice(0, -1);
  if (prior.length === 0) {
    const cur = pitches.filter((p) => p.game_date === current).sort((a, b) => a.pitch_no - b.pitch_no);
    const t = Math.min(15, Math.max(5, Math.floor(cur.length / 3)));
    const first = cur.slice(0, t);
    return {
      current_game_date: current, baseline_dates: [current], games_in_baseline: 1,
      baseline_method: 'intra_game', asterisk_count: 3, byPitchType: byPitchType(first), bb_mix_pct: bbMixPct(first),
    };
  }
  const sel = mode === 'first3' ? prior.slice(0, 3) : prior.slice(-3);
  const method = (mode === 'first3' ? 'first' : 'rolling') + '_' + sel.length + '_game';
  const asterisk = Math.max(0, 3 - sel.length);
  const base = pitches.filter((p) => sel.includes(p.game_date));
  return {
    current_game_date: current, baseline_dates: sel, games_in_baseline: sel.length,
    baseline_method: method, asterisk_count: asterisk, byPitchType: byPitchType(base), bb_mix_pct: bbMixPct(base),
  };
}

function scorePitch(pitch, baseline, bbMixScore = 0) {
  const r = { velocity_score: 0, spin_score: 0, release_score: 0, extension_score: 0 };
  let a = 0;
  const bp = pitch.pitch_type ? baseline.byPitchType[pitch.pitch_type] : undefined;
  if (!bp) {
    return { ...r, total_score: 0, fatigue_score_100: 0, fatigue_category: 'NONE', fatigue_level: 0, risk_category: 'NO BASELINE', pitch_no: pitch.pitch_no, pitch_type: pitch.pitch_type };
  }
  if (bp.velocity !== null && pitch.velocity !== null) {
    const d = bp.velocity - pitch.velocity;
    r.velocity_score = d >= 3 ? 5 : d >= 2.25 ? 4 : d >= 1.5 ? 3 : 0;
  }
  if (bp.spin_rate !== null && pitch.spin_rate !== null) {
    const d = bp.spin_rate - pitch.spin_rate;
    r.spin_score = d >= 300 ? 5 : d >= 225 ? 4 : d >= 150 ? 3 : 0;
  }
  if (bp.release_pos_x !== null && bp.release_pos_z !== null && pitch.release_pos_x !== null && pitch.release_pos_z !== null) {
    const d = 12 * Math.sqrt((pitch.release_pos_x - bp.release_pos_x) ** 2 + (pitch.release_pos_z - bp.release_pos_z) ** 2);
    r.release_score = d >= 3 ? 5 : d >= 2.5 ? 4 : d >= 2 ? 3 : 0;
  }
  if (bp.extension !== null && pitch.extension !== null) {
    const d = (bp.extension - pitch.extension) * 12;
    r.extension_score = d >= 5 ? 5 : d >= 3 ? 4 : d >= 2.5 ? 3 : 0;
  }
  a = r.velocity_score * WEIGHTS.velocity + r.spin_score * WEIGHTS.spin + r.release_score * WEIGHTS.release + r.extension_score * WEIGHTS.extension + bbMixScore * WEIGHTS.bb_mix;
  const active = Object.values(r).filter((v) => v > 0).length;
  if (active >= 4) a *= 2; else if (active === 3) a *= 1.75; else if (active === 2) a *= 1.5;
  if (Object.values(r).filter((v) => v >= 4).length >= 3) a *= 2.25;
  if (r.extension_score >= 3 && r.release_score >= 3) a *= 1.25;
  const score100 = Math.min(100, 20 * a);
  const maxm = Math.max(r.velocity_score, r.spin_score, r.release_score, r.extension_score);
  let level; let risk;
  if (maxm >= 5) { level = 5; risk = 'HIGHER RISK'; }
  else if (maxm >= 4) { level = 4; risk = 'HIGH RISK'; }
  else if (maxm >= 3) { level = 3; risk = 'RISK'; }
  else if (a >= 2) { level = 1; risk = 'MINIMAL RISK'; }
  else { level = 0; risk = 'NO RISK'; }
  return { ...r, total_score: a, fatigue_score_100: score100, fatigue_category: category(score100).category, fatigue_level: level, risk_category: risk, pitch_no: pitch.pitch_no, pitch_type: pitch.pitch_type };
}

function gameScore(pitches) {
  if (pitches.length === 0) {
    return { score: 0, category: 'NO DATA', color: 'gray', max_score: 0, breakdown: { total_pitches: 0, high_fatigue_count: 0, level_5_count: 0, level_4_count: 0, level_3_count: 0, base_score: 0, severity_bonus: 0 } };
  }
  const total = pitches.length;
  const flagged = pitches.filter(isFlagged).length;
  const maxm = (p) => Math.max(p.velocity_score, p.spin_score, p.release_score, p.extension_score);
  const l5 = pitches.filter((p) => maxm(p) >= 5).length;
  const l4 = pitches.filter((p) => maxm(p) === 4).length;
  const l3 = pitches.filter((p) => maxm(p) === 3).length;
  const peak = Math.max(...pitches.map((p) => p.fatigue_score_100));
  const base = (flagged / total) * 100;
  const bonus = 1.5 * l5;
  const score = Math.min(100, Math.round(base + bonus));
  const { category: cat, color } = category(score);
  return { score, category: cat, color, max_score: Math.round(10 * peak) / 10, breakdown: { total_pitches: total, high_fatigue_count: flagged, level_5_count: l5, level_4_count: l4, level_3_count: l3, base_score: Math.round(10 * base) / 10, severity_bonus: Math.round(10 * bonus) / 10 } };
}

function computeGame(pitches) {
  const baseline = getBaseline(pitches);
  if (!baseline) return null;
  const current = pitches.filter((p) => p.game_date === baseline.current_game_date).sort((a, b) => a.pitch_no - b.pitch_no);
  const prior = pitches.filter((p) => p.game_date < baseline.current_game_date);
  for (const pt of new Set(current.map((p) => p.pitch_type))) {
    if (!pt || baseline.byPitchType[pt]) continue;
    const priorType = prior.filter((p) => p.pitch_type === pt);
    if (priorType.length > 0) baseline.byPitchType[pt] = byPitchType(priorType)[pt];
  }
  const currentBB = bbMixPct(current);
  const bbMixScore = 3 * (baseline.bb_mix_pct - currentBB >= 10 ? 1 : 0);
  const scored = current.map((p) => scorePitch(p, baseline, bbMixScore));
  const n = scored.filter((s) => s.risk_category !== 'NO BASELINE');
  const levels = n.map((s) => s.fatigue_level);
  return {
    game_date: baseline.current_game_date,
    baseline_method: baseline.baseline_method,
    asterisk_count: baseline.asterisk_count,
    total_pitches: n.length,
    high_fatigue_count: n.filter(isFlagged).length,
    avg_fatigue_level: levels.length ? levels.reduce((a, b) => a + b, 0) / levels.length : 0,
    max_fatigue_level: levels.length ? Math.max(...levels) : 0,
    bb_mix_current_pct: currentBB,
    bb_mix_delta: currentBB - baseline.bb_mix_pct,
    bb_mix_scored: bbMixScore > 0,
    driver_flags: {
      velocity: n.filter((s) => s.velocity_score >= 3).length,
      spin: n.filter((s) => s.spin_score >= 3).length,
      release: n.filter((s) => s.release_score >= 3).length,
      extension: n.filter((s) => s.extension_score >= 3).length,
    },
    flagged_by_type: n.reduce((acc, s) => {
      const t = s.pitch_type || '?';
      acc[t] = acc[t] || { flagged: 0, total: 0 };
      acc[t].total += 1;
      if (isFlagged(s)) acc[t].flagged += 1;
      return acc;
    }, {}),
    days_rest: null,
    cadence_alerts: [],
    game_score: gameScore(n),
    pitches: scored,
  };
}

function buildTimeline(pitches) {
  const dates = [...new Set(pitches.map((p) => p.game_date))].sort();
  const timeline = [];
  for (const d of dates) {
    const g = computeGame(pitches.filter((p) => p.game_date <= d));
    if (g) timeline.push(g);
  }
  const medianPitches = median(timeline.map((t) => t.total_pitches)) ?? 0;
  for (let i = 0; i < timeline.length; i++) {
    const g = timeline[i];
    const prev = i > 0 ? timeline[i - 1] : null;
    const alerts = [];
    if (prev) {
      const rest = Math.round((Date.parse(g.game_date + 'T00:00:00Z') - Date.parse(prev.game_date + 'T00:00:00Z')) / 864e5) - 1;
      g.days_rest = rest;
      if (rest <= 0) alerts.push('Back-to-back outing (0 days rest)');
      if (prev.game_score.score >= 80 && rest <= 2) alerts.push(`Quick return after extreme outing (${prev.game_score.score} score, ${rest} day${rest === 1 ? '' : 's'} rest)`);
      else if (prev.game_score.score >= 60 && rest <= 1) alerts.push(`Short rest after high-fatigue outing (${prev.game_score.score} score)`);
    }
    if (medianPitches > 0 && g.total_pitches >= 1.5 * medianPitches) alerts.push(`Max-effort workload (${g.total_pitches} pitches vs typical ${Math.round(medianPitches)})`);
    g.cadence_alerts = alerts;
  }
  return timeline;
}

function driversLabel(g) {
  const parts = Object.entries(g.driver_flags).filter(([, v]) => v > 0).sort((a, b) => b[1] - a[1]).map(([k, v]) => `${DRIVER_SHORT[k]} ${v}`);
  if (g.bb_mix_scored) parts.push('BB mix');
  return parts.join(' \u00b7 ') || '-';
}

function driverRanking(timeline) {
  const s = {
    release: { label: 'Release point drift', flags: 0, games: 0 },
    velocity: { label: 'Velocity decline', flags: 0, games: 0 },
    spin: { label: 'Spin rate decline', flags: 0, games: 0 },
    extension: { label: 'Extension reduction', flags: 0, games: 0 },
    bb_mix: { label: 'Breaking-ball mix decline', flags: 0, games: 0 },
  };
  for (const g of timeline) {
    for (const m of ['velocity', 'spin', 'release', 'extension']) {
      const f = g.driver_flags[m]; s[m].flags += f; if (f > 0) s[m].games += 1;
    }
    if (g.bb_mix_scored) { s.bb_mix.flags += 1; s.bb_mix.games += 1; }
  }
  const total = Object.values(s).reduce((a, b) => a + b.flags, 0);
  return Object.entries(s).map(([key, v]) => ({ key, label: v.label, flags: v.flags, share: total ? Math.round((v.flags / total) * 1000) / 10 : 0, games_present: v.games })).sort((a, b) => b.flags - a.flags);
}

function pitchTypeSummary(timeline) {
  const s = {};
  for (const g of timeline) {
    for (const [pt, v] of Object.entries(g.flagged_by_type)) {
      s[pt] = s[pt] || { flagged: 0, total: 0 }; s[pt].flagged += v.flagged; s[pt].total += v.total;
    }
  }
  const total = Object.values(s).reduce((a, b) => a + b.flagged, 0);
  return Object.entries(s).map(([pt, v]) => ({ pitch_type: pt, pitch_name: PITCH_NAMES[pt] || pt, flagged: v.flagged, total: v.total, flag_rate: v.total ? Math.round((v.flagged / v.total) * 1000) / 10 : 0, share_of_flags: total ? Math.round((v.flagged / total) * 1000) / 10 : 0 })).sort((a, b) => b.flagged - a.flagged);
}

function firstSignals(timeline) {
  const s = {};
  for (const g of timeline) {
    for (const p of g.pitches) {
      if (p.risk_category === 'NO BASELINE' || !p.pitch_type) continue;
      const metrics = { velocity: p.velocity_score, spin: p.spin_score, release: p.release_score, extension: p.extension_score };
      for (const [m, val] of Object.entries(metrics)) {
        if (val < 3) continue;
        s[p.pitch_type] = s[p.pitch_type] || {};
        if (!s[p.pitch_type][m]) s[p.pitch_type][m] = { first_date: g.game_date, total: 0 };
        s[p.pitch_type][m].total += 1;
      }
    }
  }
  return Object.entries(s).map(([pt, metrics]) => {
    const seq = Object.entries(metrics).map(([m, v]) => ({ metric: m, label: METRIC_LABEL[m] || m, first_date: v.first_date, total_flags: v.total }))
      .sort((a, b) => (a.first_date === b.first_date ? b.total_flags - a.total_flags : (a.first_date < b.first_date ? -1 : 1)));
    return { pitch_type: pt, pitch_name: PITCH_NAMES[pt] || pt, sequence: seq, first_signal: seq[0]?.metric ?? null };
  }).sort((a, b) => {
    const la = a.sequence[0]?.first_date ?? '9999';
    const lb = b.sequence[0]?.first_date ?? '9999';
    return la < lb ? -1 : (la > lb ? 1 : 0);
  });
}

function analyzePitcher(name, pitches, injuries) {
  const sorted = [...pitches].sort((a, b) => (a.game_date === b.game_date ? a.pitch_no - b.pitch_no : (a.game_date < b.game_date ? -1 : 1)));
  const timeline = buildTimeline(sorted);
  const pitcherId = sorted[0]?.pitcher_id || '';
  const latest = timeline[timeline.length - 1];
  const injury = injuries.find((i) => (pitcherId && i.pitcher_id === pitcherId) || (nameKey(i.pitcher_name) && nameKey(i.pitcher_name) === nameKey(name))) || null;

  const leadGames = (injury ? timeline.filter((t) => t.game_date <= injury.injury_date) : timeline).slice(-6);
  const leadUp = injury ? {
    injury_type: injury.injury_type,
    injury_date: injury.injury_date,
    high_count: leadGames.filter((g) => g.game_score.score >= 60).length,
    total: leadGames.length,
    games: leadGames.map((g) => ({ date: g.game_date, days_rest: g.days_rest, drivers: driversLabel(g), score: g.game_score.score, category: g.game_score.category })),
    alerts: leadGames.flatMap((g) => g.cadence_alerts.map((a) => ({ date: g.game_date, alert: a }))),
  } : null;

  const latestFlagged = latest ? latest.pitches.filter(isFlagged).map((p) => ({
    pitch_no: p.pitch_no, pitch_type: p.pitch_type,
    velocity_score: p.velocity_score, spin_score: p.spin_score, release_score: p.release_score, extension_score: p.extension_score,
    fatigue_score_100: Math.round(p.fatigue_score_100), fatigue_category: p.fatigue_category,
  })) : [];

  return {
    pitcher: name,
    pitcher_id: pitcherId,
    games: timeline.length,
    pitches: sorted.length,
    latest_game: latest?.game_date || null,
    latest_score: latest?.game_score.score ?? 0,
    latest_category: latest?.game_score.category || 'NONE',
    season_peak: timeline.length ? Math.max(...timeline.map((t) => t.game_score.score)) : 0,
    timeline: timeline.map((g) => ({
      game_date: g.game_date, days_rest: g.days_rest, total_pitches: g.total_pitches,
      score: g.game_score.score, category: g.game_score.category, high_fatigue_count: g.high_fatigue_count,
      asterisk_count: g.asterisk_count, baseline_method: g.baseline_method,
      drivers: driversLabel(g), bb_mix_delta: Math.round(g.bb_mix_delta * 10) / 10, cadence_alerts: g.cadence_alerts,
    })),
    drivers: driverRanking(timeline),
    pitch_types: pitchTypeSummary(timeline),
    first_signals: firstSignals(timeline),
    lead_up: leadUp,
    latest_flagged: latestFlagged,
  };
}

// ---------- Risk flags (ported from risk-flag-analysis.tsx) ----------
const RISK_FLAGS = [
  { name: 'Fastball Velocity Drop', description: 'Drop >1.5 mph over last 3 starts (UCL, shoulder, flexor strain)', threshold: 1.5, operator: 'gt', field: 'velocity_avg' },
  { name: 'Spin Rate Drop', description: 'Drop >150 RPM across primary pitches (finger, elbow, shoulder strain)', threshold: 150, operator: 'gt', field: 'spin_rate_avg' },
  { name: 'Command Deterioration - High Walk Rate', description: 'Walk rate (BB/9) above threshold (oblique or lat strain)', threshold: 4.5, operator: 'gt', field: 'walks' },
  { name: 'High ERA - Performance Decline', description: 'ERA indicating overall performance deterioration', threshold: 4.5, operator: 'gt', field: 'era' },
  { name: 'High WHIP - Control Issues', description: 'WHIP above threshold indicating control problems', threshold: 1.4, operator: 'gt', field: 'whip' },
  { name: 'Excessive Workload - High Pitch Count', description: 'Average pitch count indicating overuse', threshold: 100, operator: 'gt', field: 'pitch_count_avg' },
  { name: 'Excessive Innings - Fatigue Risk', description: 'Innings pitched indicating potential fatigue', threshold: 180, operator: 'gt', field: 'innings_pitched' },
  { name: 'Age-Related Risk', description: 'Age above threshold for increased injury risk', threshold: 30, operator: 'gt', field: 'age' },
  { name: 'Low Strikeout Rate', description: 'Strikeout rate (K/9) below threshold may indicate loss of stuff/velocity', threshold: 7, operator: 'lt', field: 'strikeouts' },
];

function rateValue(stat, flag) {
  const ip = Number(stat.innings_pitched);
  switch (flag.field) {
    case 'walks': return ip > 0 ? (9 * Number(stat.walks)) / ip : null;
    case 'strikeouts': return ip > 0 ? (9 * Number(stat.strikeouts)) / ip : null;
    case 'whip': {
      if (Number(stat.whip) > 0) return Number(stat.whip);
      const h = Number(stat.hits_allowed);
      return ip > 0 && h > 0 ? (h + Number(stat.walks)) / ip : null;
    }
    default: return Number(stat[flag.field]);
  }
}

function riskFlagAnalysis(injuries, stats) {
  const has = (field) => stats.some((s) => Number(s[field]) > 0);
  const availability = {};
  RISK_FLAGS.forEach((f) => {
    availability[f.name] = f.field === 'whip'
      ? (has('whip') || (has('hits_allowed') && has('walks') && has('innings_pitched')))
      : has(f.field);
  });

  const analysis = [];
  injuries.forEach((inj) => {
    const injYear = new Date(inj.injury_date).getFullYear();
    const prior = stats.filter((s) => s.pitcher_id === inj.pitcher_id && s.year === injYear - 1);
    const twoPrior = stats.filter((s) => s.pitcher_id === inj.pitcher_id && s.year === injYear - 2);
    if (prior.length === 0) return;
    const t = prior[0];
    const r = twoPrior.length > 0 ? twoPrior[0] : null;
    const triggered = [];
    RISK_FLAGS.forEach((f) => {
      if (!availability[f.name]) return;
      let fire = false;
      if (f.name === 'Fastball Velocity Drop' && r) fire = Number(r.velocity_avg) - Number(t.velocity_avg) > f.threshold;
      else if (f.name === 'Spin Rate Drop' && r) fire = Number(r.spin_rate_avg) - Number(t.spin_rate_avg) > f.threshold;
      else {
        const val = rateValue(t, f);
        if (val === null) return;
        if (f.operator === 'gt') fire = val > f.threshold;
        else if (f.operator === 'lt') fire = val < f.threshold;
        else if (f.operator === 'eq') fire = val === f.threshold;
      }
      if (fire) triggered.push(f.name);
    });
    analysis.push({
      pitcher_name: inj.pitcher_name, injury_type: inj.injury_type, injury_date: inj.injury_date, games_missed: inj.games_missed,
      flagsTriggered: triggered, couldHaveBeenPrevented: triggered.length > 0, riskScore: triggered.length,
      velocityDrop: r ? Math.round((Number(r.velocity_avg) - Number(t.velocity_avg)) * 10) / 10 : 0,
      spinRateDrop: r ? Math.round(Number(r.spin_rate_avg) - Number(t.spin_rate_avg)) : 0,
    });
  });
  analysis.sort((a, b) => b.riskScore - a.riskScore);

  const preventable = analysis.filter((a) => a.couldHaveBeenPrevented);
  const flags = RISK_FLAGS.map((f) => {
    const triggered = analysis.filter((a) => a.flagsTriggered.includes(f.name)).length;
    const total = analysis.length;
    return { ...f, available: availability[f.name], triggered, effectiveness: total > 0 ? Math.round((triggered / total) * 1000) / 10 : 0 };
  }).sort((a, b) => Number(b.available) - Number(a.available) || b.effectiveness - a.effectiveness);

  return {
    flags,
    analysis,
    summary: {
      total: analysis.length,
      preventable: preventable.length,
      preventablePct: analysis.length ? Math.round((preventable.length / analysis.length) * 1000) / 10 : 0,
      avgRisk: analysis.length ? Math.round((analysis.reduce((a, b) => a + b.riskScore, 0) / analysis.length) * 10) / 10 : 0,
    },
  };
}

// ---------- Overview / injuries ----------
function overview(injuries) {
  const total = injuries.length;
  const pitchers = new Set(injuries.map((i) => i.pitcher_id || i.pitcher_name)).size;
  const avgMissed = total ? injuries.reduce((a, i) => a + (Number(i.games_missed) || 0), 0) / total : 0;
  const counts = {};
  injuries.forEach((i) => { const t = i.injury_type || 'Unknown'; counts[t] = (counts[t] || 0) + 1; });
  let most = { type: '-', count: 0 };
  for (const [t, c] of Object.entries(counts)) if (c > most.count) most = { type: t, count: c };
  return { totalInjuries: total, affectedPitchers: pitchers, avgGamesMissed: Math.round(avgMissed * 10) / 10, mostCommon: most };
}

function topInjuriesByYear(injuries) {
  const byType = {};
  const yearSet = new Set();
  injuries.forEach((i) => {
    const t = i.injury_type || 'Unknown';
    const y = (i.injury_date || '').slice(0, 4) || 'Unknown';
    yearSet.add(y);
    byType[t] = byType[t] || { total: 0, years: {} };
    byType[t].total += 1;
    byType[t].years[y] = (byType[t].years[y] || 0) + 1;
  });
  const arr = Object.entries(byType).map(([type, v]) => ({ injury_type: type, total: v.total, years: v.years })).sort((a, b) => b.total - a.total);
  return { top: arr.slice(0, 5), years: [...yearSet].sort() };
}

function dataMapping(injuries, stats, pitches) {
  const present = (rows, fn) => rows.some(fn);
  return {
    injuries: [
      { field: 'pitcher_id (mlbID)', present: present(injuries, (r) => r.pitcher_id) },
      { field: 'pitcher_name (playerName)', present: present(injuries, (r) => r.pitcher_name) },
      { field: 'injury_type', present: present(injuries, (r) => r.injury_type) },
      { field: 'injury_date', present: present(injuries, (r) => r.injury_date) },
      { field: 'ageAtInjury', present: present(injuries, (r) => r.age_at_injury > 0) },
      { field: 'gamesMissed', present: present(injuries, (r) => r.games_missed > 0) },
      { field: 'severity', present: present(injuries, (r) => r.severity && r.severity !== 'Unknown') },
      { field: 'team', present: present(injuries, (r) => r.team) },
      { field: 'position', present: present(injuries, (r) => r.position) },
    ],
    stats: [
      { field: 'player_id', present: present(stats, (r) => r.pitcher_id) },
      { field: 'name', present: present(stats, (r) => r.pitcher_name) },
      { field: 'year', present: present(stats, (r) => r.year > 0) },
      { field: 'player_age', present: present(stats, (r) => r.age > 0) },
      { field: 'p_game', present: present(stats, (r) => r.games > 0) },
      { field: 'p_formatted_ip', present: present(stats, (r) => r.innings_pitched > 0) },
      { field: 'p_era', present: present(stats, (r) => r.era > 0) },
      { field: 'strikeout', present: present(stats, (r) => r.strikeouts > 0) },
      { field: 'walk', present: present(stats, (r) => r.walks > 0) },
      { field: 'fastball_avg_speed', present: present(stats, (r) => r.velocity_avg > 0) },
      { field: 'fastball_avg_spin', present: present(stats, (r) => r.spin_rate_avg > 0) },
    ],
    pitches: [
      { field: 'pitcher', present: present(pitches, (r) => r.pitcher_id) },
      { field: 'player_name', present: present(pitches, (r) => r.pitcher_name) },
      { field: 'game_date', present: present(pitches, (r) => r.game_date) },
      { field: 'pitch_type', present: present(pitches, (r) => r.pitch_type) },
      { field: 'release_speed', present: present(pitches, (r) => r.velocity !== null) },
      { field: 'release_spin_rate', present: present(pitches, (r) => r.spin_rate !== null) },
      { field: 'release_pos_x', present: present(pitches, (r) => r.release_pos_x !== null) },
      { field: 'release_pos_z', present: present(pitches, (r) => r.release_pos_z !== null) },
      { field: 'release_extension', present: present(pitches, (r) => r.extension !== null) },
    ],
  };
}

export function computeAnalysis(injuries, stats, pitches) {
  const groups = {};
  for (const p of pitches) {
    const key = p.pitcher_name || p.pitcher_id || 'Unknown';
    (groups[key] = groups[key] || []).push(p);
  }
  const fatigue = Object.entries(groups)
    .map(([name, ps]) => analyzePitcher(name, ps, injuries))
    .sort((a, b) => b.latest_score - a.latest_score);

  return {
    counts: { injuries: injuries.length, stats: stats.length, pitches: pitches.length, pitchers: fatigue.length },
    overview: overview(injuries),
    topInjuries: topInjuriesByYear(injuries),
    fatigue,
    riskFlags: riskFlagAnalysis(injuries, stats),
    mapping: dataMapping(injuries, stats, pitches),
  };
}
