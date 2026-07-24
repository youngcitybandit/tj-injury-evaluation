// CSV parsing + flexible column mapping. Ported faithfully from the original client app.

export function parseCSV(text) {
  const rows = [];
  let row = [];
  let field = '';
  let inQuotes = false;
  text = String(text || '').replace(/\r\n/g, '\n').replace(/\r/g, '\n');
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (inQuotes) {
      if (c === '"') {
        if (text[i + 1] === '"') { field += '"'; i++; }
        else inQuotes = false;
      } else field += c;
    } else {
      if (c === '"') inQuotes = true;
      else if (c === ',') { row.push(field); field = ''; }
      else if (c === '\n') { row.push(field); rows.push(row); row = []; field = ''; }
      else field += c;
    }
  }
  if (field.length > 0 || row.length > 0) { row.push(field); rows.push(row); }
  return rows;
}

const norm = (s) => String(s).toLowerCase().replace(/[^a-z0-9]/g, '');

function buildRows(text) {
  const rows = parseCSV(text).filter((r) => r.length && r.some((c) => String(c).trim() !== ''));
  if (rows.length === 0) return { headers: [], objects: [] };
  const headers = rows[0].map((h) => String(h).trim());
  const normMap = {};
  headers.forEach((h) => { normMap[norm(h)] = h; });
  const objects = rows.slice(1).map((cells) => {
    const o = {};
    headers.forEach((h, idx) => { o[h] = cells[idx] || ''; });
    return o;
  });
  return { headers, objects, normMap };
}

function getter(normMap) {
  return (rowObj, aliases) => {
    for (const a of aliases) {
      if (rowObj[a] && String(rowObj[a]).trim()) return String(rowObj[a]).trim();
    }
    for (const a of aliases) {
      const n = norm(a);
      if (normMap[n] && rowObj[normMap[n]]) {
        const v = String(rowObj[normMap[n]]).trim();
        if (v) return v;
      }
    }
    return '';
  };
}

const numOrNull = (v) => {
  const n = Number(v);
  return v !== '' && Number.isFinite(n) ? n : null;
};

export function mapCSV(text, type) {  const { headers, objects, normMap } = buildRows(text);
  const d = getter(normMap || {});
  let records = [];

  if (type === 'pitches') {
    records = objects.map((s, t) => ({
      pitcher_id: d(s, ['pitcher', 'pitcher_id', 'player_id', 'mlbID']),
      pitcher_name: d(s, ['player_name', 'pitcher_name', 'playerName', 'name']),
      game_date: d(s, ['game_date', 'date']),
      game_type: d(s, ['game_type']) || null,
      pitch_type: d(s, ['pitch_type']) || null,
      velocity: numOrNull(d(s, ['release_speed', 'velocity', 'effective_speed'])),
      spin_rate: numOrNull(d(s, ['release_spin_rate', 'spin_rate'])),
      release_pos_x: numOrNull(d(s, ['release_pos_x'])),
      release_pos_z: numOrNull(d(s, ['release_pos_z'])),
      extension: numOrNull(d(s, ['release_extension', 'extension'])),
      pitch_no: numOrNull(d(s, ['game_pitch_count', 'pitch_no', 'pitch_number'])) ?? (t + 1),
    }))
      .filter((e) => e.game_date && (e.pitcher_id || e.pitcher_name))
      .filter((e) => !e.game_type || !['S', 'E'].includes(e.game_type))
      .sort((a, b) => (a.game_date === b.game_date ? a.pitch_no - b.pitch_no : (a.game_date < b.game_date ? -1 : 1)));
  } else if (type === 'injuries') {
    records = objects.map((e) => ({
      pitcher_id: d(e, ['mlbID', 'MLBID', 'mlbid', 'mlb_id', 'pitcher_id', 'id', 'playerId', 'player_id']),
      pitcher_name: d(e, ['playerName', 'pitcher_name', 'name', 'player', 'Name', 'Player', 'PLAYER', 'PITCHER_NAME', 'Player Name', 'Pitcher Name', 'full_name', 'fullName']),
      injury_type: d(e, ['injuryType', 'injury_type', 'Injury Type', 'Injury / Surgery', 'Injury/Surgery', 'injury_surgery', 'surgery', 'injury', 'type', 'Injury', 'Type', 'INJURY_TYPE']),
      injury_date: d(e, ['injuryDate', 'injury_date', 'Injury Date', 'Injury / Surgery Date', 'Injury/Surgery Date', 'injury_surgery_date', 'date', 'Date', 'DATE', 'INJURY_DATE']),
      age_at_injury: Number(d(e, ['ageAtInjury', 'age_at_injury', 'age'])) || 0,
      games_missed: Number(d(e, ['gamesMissed', 'games_missed', 'missed'])) || 0,
      severity: d(e, ['severity', 'level']) || 'Unknown',
      position: d(e, ['position', 'pos']) || 'P',
      team: d(e, ['team', 'club', 'organization']),
    })).filter((e) => e.pitcher_id || e.pitcher_name);
  } else {
    // stats
    records = objects.map((e) => ({
      pitcher_id: d(e, ['player_id', 'mlbID', 'MLBID', 'mlbid', 'mlb_id', 'pitcher_id', 'id', 'playerId']),
      pitcher_name: (() => {
        const f = d(e, ['first_name', 'firstName', 'fname']);
        const l = d(e, ['last_name', 'lastName', 'lname']);
        return (f && l ? `${f} ${l}`.trim() : (f || l || '')) || d(e, ['playerName', 'pitcher_name', 'name', 'player', 'Name', 'Player', 'PLAYER', 'PITCHER_NAME', 'Player Name', 'Pitcher Name', 'full_name', 'fullName']);
      })(),
      year: Number(d(e, ['year', 'season'])) || 0,
      age: Number(d(e, ['player_age', 'age'])) || 0,
      games: Number(d(e, ['p_game', 'games', 'g', 'gamesPlayed'])) || 0,
      innings_pitched: Number(d(e, ['p_formatted_ip', 'innings_pitched', 'ip', 'inningsPitched'])) || 0,
      era: Number(d(e, ['p_era', 'era', 'ERA'])) || 0,
      whip: Number(d(e, ['whip', 'WHIP'])) || 0,
      strikeouts: Number(d(e, ['strikeout', 'strikeouts', 'so', 'k', 'K'])) || 0,
      walks: Number(d(e, ['walk', 'walks', 'bb', 'BB'])) || 0,
      hits_allowed: Number(d(e, ['hits_allowed', 'h', 'hits', 'H'])) || 0,
      home_runs: Number(d(e, ['home_runs', 'hr', 'HR'])) || 0,
      pitch_count_avg: Number(d(e, ['pitch_count_avg', 'pitchCount', 'pc'])) || 0,
      velocity_avg: Number(d(e, ['fastball_avg_speed', 'ff_avg_speed', 'velocity_avg', 'velocity', 'velo', 'mph'])) || 0,
      spin_rate_avg: Number(d(e, ['fastball_avg_spin', 'ff_avg_spin', 'spin_rate_avg', 'spinRate', 'rpm'])) || 0,
    })).filter((e) => e.pitcher_id && e.pitcher_id !== '');
  }

  return { headers, records };
}

// Auto-detect the CSV type from its header row.
export function sniffType(text) {
  const rows = parseCSV(text).filter((r) => r.length && r.some((c) => String(c).trim() !== ''));
  if (!rows.length) return null;
  const n = rows[0].map((h) => norm(h));
  const hasAny = (...keys) => keys.some((k) => n.includes(k));
  // Pitch-level (Statcast) data: ANY pitch signal wins first — these columns never appear in injury/season sheets.
  if (hasAny('pitchtype', 'pitchname', 'releasespeed', 'releasespinrate', 'releaseextension', 'releaseposx', 'releaseposz', 'effectivespeed', 'gamepitchcount', 'platex', 'platez')) return 'pitches';
  // Injury / surgery tracking sheets (various schemas).
  if (hasAny('injurytype', 'injury', 'injurydate', 'gamesmissed', 'ageatinjury', 'injurysurgery', 'injurysurgerydate', 'daystoinjury', 'ilretrodate', 'ilduration')) return 'injuries';
  // Season-stat (Baseball Savant) lines.
  if (hasAny('fastballavgspeed', 'fastballavgspin', 'pformattedip', 'pera', 'pgame') || (hasAny('year', 'season') && hasAny('strikeout', 'walk', 'era', 'whip'))) return 'stats';
  return null;
}

