import { NextResponse } from 'next/server';
import { v4 as uuidv4 } from 'uuid';
import fs from 'fs/promises';
import path from 'path';
import { getDb } from '@/lib/mongodb';
import { mapCSV, sniffType } from '@/lib/csv';
import { computeAnalysis } from '@/lib/fatigue';
import { LlmChat, UserMessage } from 'emergentintegrations';

export const runtime = 'nodejs';
export const dynamic = 'force-dynamic';

const CORS = {
  'Access-Control-Allow-Origin': '*',
  'Access-Control-Allow-Methods': 'GET,POST,PUT,DELETE,OPTIONS',
  'Access-Control-Allow-Headers': 'Content-Type, x-workspace-id',
};

const json = (data, status = 200) => NextResponse.json(data, { status, headers: CORS });

export async function OPTIONS() {
  return new NextResponse(null, { status: 204, headers: CORS });
}

function ws(request) {
  return request.headers.get('x-workspace-id') || 'default';
}

async function storeRecords(db, workspaceId, type, records) {
  if (type === 'pitches') {
    const coll = db.collection('pitches');
    const byPitcher = {};
    for (const r of records) {
      const key = r.pitcher_id || r.pitcher_name;
      (byPitcher[key] = byPitcher[key] || []).push(r);
    }
    for (const [key, rows] of Object.entries(byPitcher)) {
      await coll.deleteMany({ workspaceId, $or: [{ pitcher_id: rows[0].pitcher_id || '__none__' }, { pitcher_name: rows[0].pitcher_name || '__none__' }] });
      await coll.insertMany(rows.map((r) => ({ id: uuidv4(), workspaceId, ...r })));
    }
    return records.length;
  }
  if (type === 'injuries') {
    const coll = db.collection('injuries');
    for (const r of records) {
      const filter = r.pitcher_id
        ? { workspaceId, pitcher_id: r.pitcher_id, injury_date: r.injury_date, injury_type: r.injury_type }
        : { workspaceId, pitcher_name: r.pitcher_name, injury_date: r.injury_date, injury_type: r.injury_type };
      await coll.updateOne(
        filter,
        { $set: { ...r, workspaceId }, $setOnInsert: { id: uuidv4() } },
        { upsert: true },
      );
    }
    return records.length;
  }
  const coll = db.collection('stats');
  for (const r of records) {
    await coll.updateOne(
      { workspaceId, pitcher_id: r.pitcher_id, year: r.year },
      { $set: { ...r, workspaceId }, $setOnInsert: { id: uuidv4() } },
      { upsert: true },
    );
  }
  return records.length;
}

// Fast, idempotent bulk store for batch imports (upsert with dedupe keys; pitches deduped by pitcher+date+pitch_no).
async function storeBatch(db, workspaceId, type, records) {
  if (!records.length) return 0;
  const keyFor = (r) => {
    if (type === 'injuries') return r.pitcher_id
      ? { workspaceId, pitcher_id: r.pitcher_id, injury_date: r.injury_date, injury_type: r.injury_type }
      : { workspaceId, pitcher_name: r.pitcher_name, injury_date: r.injury_date, injury_type: r.injury_type };
    if (type === 'stats') return { workspaceId, pitcher_id: r.pitcher_id, year: r.year };
    return { workspaceId, pitcher_id: r.pitcher_id, game_date: r.game_date, pitch_no: r.pitch_no };
  };
  const ops = records.map((r) => ({
    updateOne: { filter: keyFor(r), update: { $set: { ...r, workspaceId }, $setOnInsert: { id: uuidv4() } }, upsert: true },
  }));
  const BATCH = 1000;
  for (let i = 0; i < ops.length; i += BATCH) {
    await db.collection(type).bulkWrite(ops.slice(i, i + BATCH), { ordered: false });
  }
  return records.length;
}

async function loadWorkspaceData(db, workspaceId) {  const [injuries, stats, pitches] = await Promise.all([
    db.collection('injuries').find({ workspaceId }, { projection: { _id: 0 } }).toArray(),
    db.collection('stats').find({ workspaceId }, { projection: { _id: 0 } }).toArray(),
    db.collection('pitches').find({ workspaceId }, { projection: { _id: 0 } }).toArray(),
  ]);
  return { injuries, stats, pitches };
}

function sheetCsvUrl(id, tab) {
  return `https://docs.google.com/spreadsheets/d/${id}/gviz/tq?tqx=out:csv&sheet=${encodeURIComponent(tab)}`;
}

export async function GET(request, { params }) {
  const { path: p = [] } = await params;
  const route = (p || []).join('/');
  try {
    if (route === '' || route === 'health') return json({ ok: true, model: 'claude-opus-4-8' });
    const db = await getDb();
    const workspaceId = ws(request);
    if (route === 'analysis') {
      const { injuries, stats, pitches } = await loadWorkspaceData(db, workspaceId);
      const analysis = computeAnalysis(injuries, stats, pitches);
      return json({ ...analysis, injuries, stats, pitches });
    }
    if (route === 'data') {
      const data = await loadWorkspaceData(db, workspaceId);
      return json(data);
    }
    if (route === 'settings') {
      const s = await db.collection('settings').findOne({ workspaceId }, { projection: { _id: 0 } });
      return json({ sheetUrl: s?.sheetUrl || '', lastSynced: s?.lastSynced || null });
    }
    if (route === 'uploads') {
      const log = await db.collection('uploads').find({ workspaceId }, { projection: { _id: 0 } }).sort({ ts: -1 }).limit(300).toArray();
      return json({ uploads: log });
    }
    return json({ error: 'Not found' }, 404);
  } catch (e) {
    console.error('GET error', route, e);
    return json({ error: e.message || 'Server error' }, 500);
  }
}

export async function POST(request, { params }) {
  const { path: p = [] } = await params;
  const route = (p || []).join('/');
  try {
    const db = await getDb();
    const workspaceId = ws(request);

    if (route === 'upload') {
      const { type, csv } = await request.json();
      if (!['injuries', 'stats', 'pitches'].includes(type)) return json({ error: 'Invalid type' }, 400);
      const { records, headers } = mapCSV(csv, type);
      if (records.length === 0) return json({ error: `No valid rows found. Headers: ${headers.join(', ')}` }, 400);
      const count = await storeRecords(db, workspaceId, type, records);
      return json({ count, type, headers });
    }

    if (route === 'upload/batch') {
      const { files } = await request.json();
      if (!Array.isArray(files) || files.length === 0) return json({ error: 'No files provided' }, 400);
      const buckets = { injuries: [], stats: [], pitches: [] };
      const results = [];
      for (const f of files) {
        try {
          const type = (f.type && ['injuries', 'stats', 'pitches'].includes(f.type)) ? f.type : sniffType(f.csv);
          if (!type) { results.push({ name: f.name, type: null, count: 0, error: 'Could not detect CSV type' }); continue; }
          const { records } = mapCSV(f.csv, type);
          if (records.length === 0) { results.push({ name: f.name, type, count: 0, error: 'No valid rows' }); continue; }
          buckets[type].push(...records);
          results.push({ name: f.name, type, count: records.length });
        } catch (err) {
          results.push({ name: f.name, type: null, count: 0, error: err.message });
        }
      }
      const totals = { injuries: 0, stats: 0, pitches: 0 };
      for (const t of ['injuries', 'stats', 'pitches']) {
        if (buckets[t].length) totals[t] = await storeBatch(db, workspaceId, t, buckets[t]);
      }
      const ts = new Date().toISOString();
      const historyDocs = results.map((r) => ({ id: uuidv4(), workspaceId, name: r.name, type: r.type, count: r.count || 0, error: r.error || null, ts }));
      if (historyDocs.length) await db.collection('uploads').insertMany(historyDocs);
      return json({ results, totals });
    }

    if (route === 'preset/load' || route === 'sample/load') {
      const files = { injuries: 'zerpa-injury.csv', stats: 'zerpa-stats.csv', pitches: 'zerpa-pitch-history.csv' };
      const result = {};
      for (const [type, file] of Object.entries(files)) {
        const text = await fs.readFile(path.join(process.cwd(), 'public', file), 'utf8');
        const { records } = mapCSV(text, type);
        result[type] = await storeRecords(db, workspaceId, type, records);
      }
      return json({ loaded: result, message: `Angel Zerpa data loaded: ${result.injuries} injury record, ${result.stats} season stat line, ${result.pitches} pitches.` });
    }

    if (route === 'sheet/sync') {
      const { url } = await request.json();
      const m = String(url || '').match(/\/spreadsheets\/d\/([a-zA-Z0-9-_]+)/);
      if (!m) return json({ error: 'Invalid Google Sheet URL' }, 400);
      const id = m[1];
      const tabMap = { injuries: ['injuries', 'injury', 'Injuries'], stats: ['stats', 'statistics', 'Stats', 'savant'], pitches: ['pitches', 'pitch_history', 'statcast', 'Pitches'] };
      const result = {}; const errors = [];
      for (const [type, tabs] of Object.entries(tabMap)) {
        let done = false;
        for (const tab of tabs) {
          try {
            const res = await fetch(sheetCsvUrl(id, tab));
            if (!res.ok) continue;
            const text = await res.text();
            if (text.includes('<!DOCTYPE html') || text.trim() === '') continue;
            const { records } = mapCSV(text, type);
            if (records.length > 0) { result[type] = await storeRecords(db, workspaceId, type, records); done = true; break; }
          } catch (err) { /* try next tab */ }
        }
        if (!done) errors.push(type);
      }
      if (Object.keys(result).length === 0) {
        return json({ error: 'Could not read any tabs. Ensure the sheet is shared ("Anyone with the link") and has tabs named injuries, stats, pitches.' }, 400);
      }
      await db.collection('settings').updateOne(
        { workspaceId },
        { $set: { workspaceId, sheetUrl: url, lastSynced: new Date().toISOString() } },
        { upsert: true },
      );
      return json({ loaded: result, missing: errors });
    }

    if (route === 'clear') {
      await Promise.all([
        db.collection('injuries').deleteMany({ workspaceId }),
        db.collection('stats').deleteMany({ workspaceId }),
        db.collection('pitches').deleteMany({ workspaceId }),
        db.collection('uploads').deleteMany({ workspaceId }),
      ]);
      return json({ cleared: true });
    }

    if (route === 'record/create') {
      const { type, record } = await request.json();
      if (!['injuries', 'stats', 'pitches'].includes(type)) return json({ error: 'Invalid type' }, 400);
      const doc = { id: uuidv4(), workspaceId, ...normalizeRecord(type, record) };
      await db.collection(type).insertOne(doc);
      const { _id, ...clean } = doc;
      return json({ record: clean });
    }

    if (route === 'record/update') {
      const { type, id, record } = await request.json();
      if (!['injuries', 'stats', 'pitches'].includes(type)) return json({ error: 'Invalid type' }, 400);
      if (!id) return json({ error: 'Missing id' }, 400);
      const res = await db.collection(type).updateOne({ workspaceId, id }, { $set: normalizeRecord(type, record) });
      if (res.matchedCount === 0) return json({ error: 'Record not found' }, 404);
      return json({ updated: true });
    }

    if (route === 'record/delete') {
      const { type, id } = await request.json();
      if (!['injuries', 'stats', 'pitches'].includes(type)) return json({ error: 'Invalid type' }, 400);
      if (!id) return json({ error: 'Missing id' }, 400);
      const res = await db.collection(type).deleteOne({ workspaceId, id });
      return json({ deleted: res.deletedCount > 0 });
    }

    if (route === 'uploads/clear') {
      await db.collection('uploads').deleteMany({ workspaceId });
      return json({ cleared: true });
    }

    if (route === 'ai/report') {
      const { pitcher_id } = await request.json();
      const { injuries, stats, pitches } = await loadWorkspaceData(db, workspaceId);
      const analysis = computeAnalysis(injuries, stats, pitches);
      const pitcher = analysis.fatigue.find((f) => f.pitcher_id === pitcher_id) || analysis.fatigue[0];
      if (!pitcher) return json({ error: 'No pitcher data available' }, 400);
      const context = buildPitcherContext(pitcher);
      const chat = new LlmChat(
        process.env.EMERGENT_LLM_KEY,
        `report-${workspaceId}-${pitcher.pitcher_id}`,
        'You are an expert MLB pitching biomechanics and injury-prevention analyst. Write concise, professional scouting-style reports grounded ONLY in the provided fatigue data. Use short paragraphs and bullet points. Do not invent numbers.',
      ).withModel('anthropic', 'claude-opus-4-8');
      const reply = await chat.sendMessage(new UserMessage({
        text: `Write an injury-risk & fatigue analysis report for the following pitcher. Cover: (1) overall fatigue trajectory, (2) primary biomechanical breakdown drivers, (3) which pitch types are breaking down and the first-signal sequence, (4) cadence/workload red flags, (5) a clear risk verdict and monitoring recommendations.\n\nDATA:\n${context}`,
      }));
      return json({ report: reply, pitcher: pitcher.pitcher });
    }

    if (route === 'ai/chat') {
      const { sessionId, message } = await request.json();
      if (!message) return json({ error: 'Missing message' }, 400);
      const { injuries, stats, pitches } = await loadWorkspaceData(db, workspaceId);
      const analysis = computeAnalysis(injuries, stats, pitches);
      const summary = analysis.fatigue.map((f) => buildPitcherContext(f)).join('\n\n---\n\n') || 'No pitch data loaded yet.';
      const chat = new LlmChat(
        process.env.EMERGENT_LLM_KEY,
        sessionId || `chat-${workspaceId}`,
        `You are a helpful MLB pitcher fatigue & injury analyst assistant. Answer questions using ONLY the dataset context below. If asked about something not in the data, say so.\n\nDATASET CONTEXT:\n${summary}`,
      ).withModel('anthropic', 'claude-opus-4-8');
      const reply = await chat.sendMessage(new UserMessage({ text: message }));
      return json({ reply, sessionId: sessionId || `chat-${workspaceId}` });
    }

    return json({ error: 'Not found' }, 404);
  } catch (e) {
    console.error('POST error', route, e);
    return json({ error: e.message || 'Server error' }, 500);
  }
}

export async function DELETE(request, { params }) {
  const { path: p = [] } = await params;
  const route = (p || []).join('/');
  try {
    const db = await getDb();
    const workspaceId = ws(request);
    if (route === 'clear') {
      await Promise.all([
        db.collection('injuries').deleteMany({ workspaceId }),
        db.collection('stats').deleteMany({ workspaceId }),
        db.collection('pitches').deleteMany({ workspaceId }),
        db.collection('uploads').deleteMany({ workspaceId }),
      ]);
      return json({ cleared: true });
    }
    return json({ error: 'Not found' }, 404);
  } catch (e) {
    return json({ error: e.message || 'Server error' }, 500);
  }
}

const numOrNull = (v) => {
  if (v === '' || v === null || v === undefined) return null;
  const n = Number(v);
  return Number.isFinite(n) ? n : null;
};
const num = (v) => {
  const n = Number(v);
  return Number.isFinite(n) ? n : 0;
};
const str = (v) => (v === null || v === undefined ? '' : String(v).trim());

function normalizeRecord(type, r = {}) {
  if (type === 'injuries') {
    return {
      pitcher_id: str(r.pitcher_id), pitcher_name: str(r.pitcher_name), injury_type: str(r.injury_type),
      injury_date: str(r.injury_date), age_at_injury: num(r.age_at_injury), games_missed: num(r.games_missed),
      severity: str(r.severity) || 'Unknown', position: str(r.position) || 'P', team: str(r.team),
    };
  }
  if (type === 'stats') {
    return {
      pitcher_id: str(r.pitcher_id), pitcher_name: str(r.pitcher_name), year: num(r.year), age: num(r.age),
      games: num(r.games), innings_pitched: num(r.innings_pitched), era: num(r.era), whip: num(r.whip),
      strikeouts: num(r.strikeouts), walks: num(r.walks), hits_allowed: num(r.hits_allowed), home_runs: num(r.home_runs),
      pitch_count_avg: num(r.pitch_count_avg), velocity_avg: num(r.velocity_avg), spin_rate_avg: num(r.spin_rate_avg),
    };
  }
  return {
    pitcher_id: str(r.pitcher_id), pitcher_name: str(r.pitcher_name), game_date: str(r.game_date),
    game_type: r.game_type ? str(r.game_type) : null, pitch_type: str(r.pitch_type) || null,
    velocity: numOrNull(r.velocity), spin_rate: numOrNull(r.spin_rate), release_pos_x: numOrNull(r.release_pos_x),
    release_pos_z: numOrNull(r.release_pos_z), extension: numOrNull(r.extension), pitch_no: num(r.pitch_no) || 1,
  };
}

function buildPitcherContext(f) {  const lines = [];
  lines.push(`Pitcher: ${f.pitcher} (MLBID ${f.pitcher_id})`);
  lines.push(`Games analyzed: ${f.games}, total pitches: ${f.pitches}`);
  lines.push(`Latest game ${f.latest_game}: score ${f.latest_score} (${f.latest_category}); season peak game score ${f.season_peak}.`);
  lines.push('Biomechanical drivers (flags): ' + f.drivers.map((d) => `${d.label} ${d.flags} (${d.share}%)`).join('; '));
  lines.push('Fatigue by pitch type: ' + f.pitch_types.map((p) => `${p.pitch_name} ${p.flagged}/${p.total} (${p.flag_rate}%)`).join('; '));
  lines.push('First-signal sequence: ' + f.first_signals.map((s) => `${s.pitch_name}: ${s.sequence.map((q) => `${q.label} ${q.first_date}`).join(' -> ')}`).join(' | '));
  lines.push('Game timeline: ' + f.timeline.map((g) => `${g.game_date}(${g.days_rest ?? '-'}d rest, ${g.total_pitches}p, score ${g.score} ${g.category})`).join(', '));
  if (f.lead_up) {
    lines.push(`Injury: ${f.lead_up.injury_type} on ${f.lead_up.injury_date}. ${f.lead_up.high_count} of last ${f.lead_up.total} appearances at HIGH or above.`);
    if (f.lead_up.alerts.length) lines.push('Cadence alerts: ' + f.lead_up.alerts.map((a) => `${a.date}: ${a.alert}`).join('; '));
  }
  return lines.join('\n');
}
