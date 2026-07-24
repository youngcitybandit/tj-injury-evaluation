'use client';

import { useState, useEffect, useRef, useMemo } from 'react';
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Badge } from '@/components/ui/badge';
import { Checkbox } from '@/components/ui/checkbox';
import { Textarea } from '@/components/ui/textarea';
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui/tabs';
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from '@/components/ui/dialog';
import {
  Activity, AlertTriangle, TrendingDown, Upload, Users, Stethoscope, Database,
  ExternalLink, Sparkles, Send, Loader2, FileSpreadsheet, Trash2, RefreshCw, Bot,
  Pencil, Plus, X, Download, Clock,
} from 'lucide-react';
import {
  ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip as RTooltip, Cell,
  ReferenceLine, PieChart, Pie, Legend, LineChart, Line, CartesianGrid,
} from 'recharts';

const CAT_BG = {  EXTREME: 'bg-red-100 text-red-800', HIGH: 'bg-orange-100 text-orange-800',
  MODERATE: 'bg-yellow-100 text-yellow-800', LOW: 'bg-lime-100 text-lime-800',
  MINIMAL: 'bg-green-100 text-green-800', NONE: 'bg-gray-100 text-gray-800', 'NO DATA': 'bg-gray-100 text-gray-800',
};
const CAT_FILL = {
  EXTREME: '#ef4444', HIGH: '#f97316', MODERATE: '#eab308', LOW: '#84cc16',
  MINIMAL: '#22c55e', NONE: '#9ca3af', 'NO DATA': '#9ca3af',
};
const PIE_COLORS = ['#ef4444', '#f97316', '#eab308', '#3b82f6', '#8b5cf6', '#22c55e', '#06b6d4', '#ec4899'];

let _jspdfPromise = null;
function ensureJsPDF() {
  if (typeof window !== 'undefined' && window.jspdf?.jsPDF) return Promise.resolve(window.jspdf.jsPDF);
  if (_jspdfPromise) return _jspdfPromise;
  _jspdfPromise = new Promise((resolve, reject) => {
    const done = () => window.jspdf?.jsPDF ? resolve(window.jspdf.jsPDF) : reject(new Error('PDF library unavailable'));
    let s = document.getElementById('jspdf-umd');
    if (s) { s.addEventListener('load', done); s.addEventListener('error', () => reject(new Error('Failed to load PDF library'))); if (window.jspdf?.jsPDF) done(); return; }
    s = document.createElement('script');
    s.id = 'jspdf-umd';
    s.src = '/jspdf.umd.min.js';
    s.onload = done;
    s.onerror = () => reject(new Error('Failed to load PDF library'));
    document.body.appendChild(s);
  });
  return _jspdfPromise;
}

function getWorkspaceId() {  if (typeof window === 'undefined') return 'default';
  let id = localStorage.getItem('backstop_workspace');
  if (!id) { id = 'ws_' + Math.random().toString(36).slice(2) + Date.now().toString(36); localStorage.setItem('backstop_workspace', id); }
  return id;
}

export default function App() {
  const [wsId, setWsId] = useState('default');
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState(null);
  const [batchResults, setBatchResults] = useState(null);
  const [uploadLog, setUploadLog] = useState([]);
  const [dragging, setDragging] = useState(false);
  const batchRef = useRef(null);
  const [sheetUrl, setSheetUrl] = useState('');
  const [savedSheet, setSavedSheet] = useState('');
  const [lastSynced, setLastSynced] = useState(null);
  const injRef = useRef(null); const statRef = useRef(null); const pitchRef = useRef(null);

  const api = async (path, opts = {}) => {
    const res = await fetch(`/api/${path}`, {
      ...opts,
      headers: { 'Content-Type': 'application/json', 'x-workspace-id': wsId, ...(opts.headers || {}) },
    });
    return res.json();
  };

  const refresh = async (id = wsId) => {
    const res = await fetch('/api/analysis', { headers: { 'x-workspace-id': id } });
    const d = await res.json();
    setData(d);
    return d;
  };

  const loadSettings = async (id = wsId) => {
    try {
      const s = await (await fetch('/api/settings', { headers: { 'x-workspace-id': id } })).json();
      if (s.sheetUrl) { setSheetUrl(s.sheetUrl); setSavedSheet(s.sheetUrl); }
      setLastSynced(s.lastSynced || null);
    } catch (e) { /* ignore */ }
  };

  const fetchUploads = async (id = wsId) => {
    try {
      const r = await (await fetch('/api/uploads', { headers: { 'x-workspace-id': id } })).json();
      setUploadLog(r.uploads || []);
    } catch (e) { /* ignore */ }
  };

  const clearLog = async () => {
    await api('uploads/clear', { method: 'POST', body: '{}' });
    fetchUploads();
  };

  useEffect(() => {
    const id = getWorkspaceId();
    setWsId(id);
    Promise.all([refresh(id), loadSettings(id), fetchUploads(id)]).finally(() => setLoading(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const uploadFiles = async (fileList, forcedType = null) => {
    const files = Array.from(fileList || []);
    if (!files.length) return;
    setBusy(true); setStatus(null);
    if (!forcedType) setBatchResults([]);
    const all = [];
    const totals = { injuries: 0, stats: 0, pitches: 0 };
    const MAX_BYTES = 1500000;
    let done = 0;
    const sendGroup = async (payload) => {
      for (let attempt = 0; attempt < 3; attempt++) {
        try { return await api('upload/batch', { method: 'POST', body: JSON.stringify({ files: payload }) }); }
        catch (e) { if (attempt === 2) throw e; await new Promise((r) => setTimeout(r, 3000)); }
      }
    };
    try {
      let group = []; let bytes = 0;
      const flush = async () => {
        if (!group.length) return;
        const r = await sendGroup(group);
        if (r?.error) group.forEach((f) => all.push({ name: f.name, error: r.error }));
        else if (r) { all.push(...r.results); ['injuries', 'stats', 'pitches'].forEach((k) => { totals[k] += r.totals?.[k] || 0; }); }
        done += group.length;
        if (!forcedType) setBatchResults([...all]);
        setStatus({ type: 'ok', msg: `Uploading… ${done}/${files.length} files` });
        group = []; bytes = 0;
      };
      for (const f of files) {
        const csv = await f.text();
        if (bytes > 0 && bytes + csv.length > MAX_BYTES) await flush();
        group.push({ name: f.name, csv, ...(forcedType ? { type: forcedType } : {}) });
        bytes += csv.length;
        if (bytes > MAX_BYTES) await flush();
      }
      await flush();
      const parts = Object.entries(totals).filter(([, v]) => v > 0).map(([k, v]) => `${v} ${k}`).join(', ');
      const errs = all.filter((r) => r.error).length;
      setStatus({ type: errs && !parts ? 'error' : 'ok', msg: `Done. Imported ${parts || 'no records'} from ${files.length} file(s)${errs ? ` — ${errs} file(s) had issues (see list).` : '.'}` });
      await Promise.all([refresh(), fetchUploads()]);
    } catch (e) { setStatus({ type: 'error', msg: `Upload failed: ${e.message}. Try fewer files at a time.` }); }
    setBusy(false);
  };

  // Extract files from a drag-drop, including whole folders.
  const filesFromDrop = async (dt) => {
    const readEntry = (entry) => new Promise((resolve) => {
      if (!entry) return resolve([]);
      if (entry.isFile) return entry.file((f) => resolve([f]), () => resolve([]));
      if (entry.isDirectory) {
        const reader = entry.createReader();
        const acc = [];
        const readBatch = () => reader.readEntries(async (entries) => {
          if (!entries.length) { const nested = await Promise.all(acc.map(readEntry)); resolve(nested.flat()); }
          else { acc.push(...entries); readBatch(); }
        }, () => resolve([]));
        readBatch();
      } else resolve([]);
    });
    const items = dt.items ? Array.from(dt.items) : [];
    const entries = items.map((it) => (it.webkitGetAsEntry ? it.webkitGetAsEntry() : null)).filter(Boolean);
    let files = [];
    if (entries.length) { const nested = await Promise.all(entries.map(readEntry)); files = nested.flat(); }
    else files = Array.from(dt.files || []);
    return files.filter((f) => /\.csv$/i.test(f.name));
  };

  const onDrop = async (e) => {
    e.preventDefault(); setDragging(false);
    if (busy) return;
    const files = await filesFromDrop(e.dataTransfer);
    if (!files.length) { setStatus({ type: 'error', msg: 'No .csv files found in the dropped items.' }); return; }
    uploadFiles(files);
  };

  const handleBatch = (fileList) => uploadFiles(fileList);

  const loadPreset = async (route, label) => {
    setBusy(true); setStatus(null);
    const r = await api(route, { method: 'POST', body: JSON.stringify({}) });
    if (r.error) setStatus({ type: 'error', msg: r.error });
    else { setStatus({ type: 'ok', msg: r.message || `${label} loaded.` }); await refresh(); }
    setBusy(false);
  };

  const syncSheet = async () => {
    if (!sheetUrl.trim()) return;
    setBusy(true); setStatus(null);
    const r = await api('sheet/sync', { method: 'POST', body: JSON.stringify({ url: sheetUrl }) });
    if (r.error) setStatus({ type: 'error', msg: r.error });
    else {
      const parts = Object.entries(r.loaded || {}).map(([k, v]) => `${v} ${k}`).join(', ');
      setStatus({ type: 'ok', msg: `Synced from Google Sheet: ${parts}.${r.missing?.length ? ` (no tab for: ${r.missing.join(', ')})` : ''}` });
      setSavedSheet(sheetUrl);
      await Promise.all([refresh(), loadSettings()]);
    }
    setBusy(false);
  };

  const clearData = async () => {    setBusy(true);
    await api('clear', { method: 'DELETE' });
    setStatus({ type: 'ok', msg: 'Saved data cleared.' });
    await refresh();
    setBusy(false);
  };

  const ov = data?.overview;
  const loaded = { injuries: (data?.counts?.injuries || 0) > 0, stats: (data?.counts?.stats || 0) > 0, pitches: (data?.counts?.pitches || 0) > 0 };

  return (
    <div className="min-h-screen bg-background">
      <div className="container mx-auto py-8 space-y-6 max-w-7xl">
        {/* Header */}
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <Activity className="h-7 w-7 text-primary" />
            <h1 className="text-3xl font-bold tracking-tight">MLB Pitcher Injury Analysis Dashboard</h1>
          </div>
          <p className="text-muted-foreground">Analyze injury patterns, identify risk factors, and evaluate preventive measures.</p>
        </div>

        {/* Data Upload */}
        <Card>
          <CardHeader>
            <div className="flex items-start justify-between gap-4">
              <div className="space-y-1.5">
                <CardTitle className="flex items-center gap-2"><Upload className="h-5 w-5" /> Data Upload</CardTitle>
                <CardDescription>Upload CSVs, or sync from a public Google Sheet. Data is saved to your workspace database and persists across sessions.</CardDescription>
              </div>
              <Button variant="ghost" className="text-muted-foreground shrink-0" disabled={busy} onClick={clearData}>
                <Trash2 className="h-4 w-4 mr-1" /> Clear Saved
              </Button>
            </div>
          </CardHeader>
          <CardContent className="space-y-6">
            <div
              onDragOver={(e) => { e.preventDefault(); if (!dragging) setDragging(true); }}
              onDragLeave={(e) => { e.preventDefault(); setDragging(false); }}
              onDrop={onDrop}
              className={`rounded-lg border-2 border-dashed p-4 space-y-3 transition-colors ${dragging ? 'border-primary bg-primary/10 ring-2 ring-primary/40' : 'border-primary/40 bg-primary/5'}`}
            >
              <div className="flex items-center gap-2 text-sm font-medium"><Upload className="h-4 w-4" /> Batch Upload — drag &amp; drop files or a folder here, or select many CSVs (type auto-detected)</div>
              <p className="text-xs text-muted-foreground">{dragging ? 'Release to import all CSV files…' : 'Drop a whole folder of CSVs, or click below to choose multiple files. Each file is auto-detected as injury, game/pitch, or season-stats data and imported with de-duplication.'}</p>
              <Input ref={batchRef} type="file" accept=".csv,text/csv" multiple disabled={busy} onChange={(e) => { const fl = e.target.files; if (fl && fl.length) uploadFiles(fl); e.target.value = ''; }} />
              {batchResults && batchResults.length > 0 && (
                <div className="max-h-48 overflow-y-auto rounded-md border bg-background divide-y">
                  {batchResults.map((r, i) => (
                    <div key={i} className="flex items-center justify-between px-3 py-1.5 text-xs">
                      <span className="truncate mr-2">{r.name}</span>
                      {r.error
                        ? <Badge variant="outline" className="text-red-600 border-red-200 shrink-0">{r.error}</Badge>
                        : <Badge className="bg-green-100 text-green-800 shrink-0">{r.type} · {r.count} rows</Badge>}
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="grid md:grid-cols-3 gap-6">
              <UploadBox label="Injury Data CSV" cols="mlbID, playerName, injuryType, injuryDate, ageAtInjury, gamesMissed, severity, team, position" loaded={loaded.injuries} inputRef={injRef} onPick={(fl) => uploadFiles(fl, 'injuries')} disabled={busy} />
              <UploadBox label="Statistics CSV (Savant)" cols="player_id, first_name, last_name, year, player_age, p_game, p_formatted_ip, p_era, strikeout, walk, fastball_avg_speed, fastball_avg_spin" loaded={loaded.stats} inputRef={statRef} onPick={(fl) => uploadFiles(fl, 'stats')} disabled={busy} />
              <UploadBox label="Pitch History CSV (Statcast)" cols="pitcher, player_name, game_date, pitch_type, release_speed, release_spin_rate, release_pos_x, release_pos_z, release_extension" loaded={loaded.pitches} inputRef={pitchRef} onPick={(fl) => uploadFiles(fl, 'pitches')} disabled={busy} />
            </div>

            <div className="rounded-lg border p-4 bg-muted/30 space-y-3">
              <div className="flex items-center gap-2 text-sm font-medium"><FileSpreadsheet className="h-4 w-4" /> Sync from Google Sheets (free — no API key)</div>
              <p className="text-xs text-muted-foreground">Share your sheet as &quot;Anyone with the link&quot; and add tabs named <code>injuries</code>, <code>stats</code>, <code>pitches</code>. Paste the sheet URL below.</p>
              <div className="flex gap-2">
                <Input placeholder="https://docs.google.com/spreadsheets/d/..." value={sheetUrl} onChange={(e) => setSheetUrl(e.target.value)} />
                <Button onClick={syncSheet} disabled={busy || !sheetUrl.trim()}><RefreshCw className="h-4 w-4 mr-1" /> Sync</Button>
              </div>
              {savedSheet && (
                <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border bg-background px-3 py-2">
                  <div className="text-xs text-muted-foreground">
                    <span className="font-medium text-foreground">Saved sheet remembered.</span>{lastSynced ? ` Last synced ${new Date(lastSynced).toLocaleString()}.` : ''}
                  </div>
                  <Button size="sm" variant="outline" disabled={busy} onClick={() => { setSheetUrl(savedSheet); syncSheet(); }}>
                    <RefreshCw className={`h-4 w-4 mr-1 ${busy ? 'animate-spin' : ''}`} /> Re-sync saved sheet
                  </Button>
                </div>
              )}
            </div>

            <div className="flex flex-wrap gap-2 items-center min-h-[8px]">
              {busy && <span className="inline-flex items-center text-sm text-muted-foreground"><Loader2 className="h-4 w-4 mr-1 animate-spin" /> Working…</span>}
            </div>

            {status && (
              <div className={`text-sm rounded-md p-3 ${status.type === 'error' ? 'bg-red-50 text-red-700 border border-red-200' : 'bg-green-50 text-green-700 border border-green-200'}`}>{status.msg}</div>
            )}
          </CardContent>
        </Card>

        {uploadLog.length > 0 && (
          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0">
              <div>
                <CardTitle className="flex items-center gap-2"><Clock className="h-5 w-5" /> Upload History</CardTitle>
                <CardDescription>Log of every file imported into this workspace ({uploadLog.length})</CardDescription>
              </div>
              <Button variant="ghost" size="sm" className="text-muted-foreground" disabled={busy} onClick={clearLog}><Trash2 className="h-4 w-4 mr-1" /> Clear log</Button>
            </CardHeader>
            <CardContent>
              <div className="rounded-md border overflow-x-auto max-h-72 overflow-y-auto">
                <Table>
                  <TableHeader><TableRow><TableHead>File</TableHead><TableHead>Type</TableHead><TableHead className="text-center">Rows</TableHead><TableHead>Status</TableHead><TableHead>When</TableHead></TableRow></TableHeader>
                  <TableBody>
                    {uploadLog.map((u, i) => (
                      <TableRow key={u.id || i}>
                        <TableCell className="font-medium">{u.name}</TableCell>
                        <TableCell>{u.type ? <Badge variant="secondary">{u.type}</Badge> : <span className="text-muted-foreground">—</span>}</TableCell>
                        <TableCell className="text-center">{u.count}</TableCell>
                        <TableCell>{u.error ? <Badge variant="outline" className="text-red-600 border-red-200">{u.error}</Badge> : <Badge className="bg-green-100 text-green-800">imported</Badge>}</TableCell>
                        <TableCell className="text-sm text-muted-foreground whitespace-nowrap">{new Date(u.ts).toLocaleString()}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>
            </CardContent>
          </Card>
        )}

        {loading ? (
          <div className="flex items-center justify-center py-20 text-muted-foreground"><Loader2 className="h-6 w-6 animate-spin mr-2" /> Loading…</div>
        ) : (
          <>
            {/* Overview cards */}
            <div className="grid gap-4 md:grid-cols-4">
              <StatCard title="Total Injuries" value={ov?.totalInjuries ?? 0} sub="Across all pitchers" icon={<Stethoscope className="h-4 w-4 text-muted-foreground" />} />
              <StatCard title="Affected Pitchers" value={ov?.affectedPitchers ?? 0} sub="Unique pitcher IDs" icon={<Users className="h-4 w-4 text-muted-foreground" />} />
              <StatCard title="Avg Games Missed" value={(ov?.avgGamesMissed ?? 0).toFixed(1)} sub="Per injury incident" icon={<TrendingDown className="h-4 w-4 text-muted-foreground" />} />
              <StatCard title="Most Common Injury" value={ov?.mostCommon?.count ?? 0} sub={ov?.mostCommon?.type || '-'} icon={<AlertTriangle className="h-4 w-4 text-muted-foreground" />} />
            </div>

            <TopInjuries data={data} />

            <Tabs defaultValue="fatigue-scoring" className="space-y-4">
              <TabsList className="flex flex-wrap h-auto">
                <TabsTrigger value="pitcher-profiles">Pitcher Profiles</TabsTrigger>
                <TabsTrigger value="fatigue-scoring">Fatigue Scoring</TabsTrigger>
                <TabsTrigger value="injury-analysis">Injury Analysis</TabsTrigger>
                <TabsTrigger value="statistical-analysis">Statistical Analysis</TabsTrigger>
                <TabsTrigger value="prediction-model">Prediction Model</TabsTrigger>
                <TabsTrigger value="risk-flags">Risk Flags</TabsTrigger>
                <TabsTrigger value="data-tables">Data Tables</TabsTrigger>
                <TabsTrigger value="data-mapping">Data Mapping</TabsTrigger>
              </TabsList>

              <TabsContent value="pitcher-profiles"><PitcherProfiles data={data} /></TabsContent>
              <TabsContent value="fatigue-scoring"><FatigueScoring data={data} wsId={wsId} /></TabsContent>
              <TabsContent value="injury-analysis"><InjuryAnalysis data={data} /></TabsContent>
              <TabsContent value="statistical-analysis"><StatisticalAnalysis data={data} /></TabsContent>
              <TabsContent value="prediction-model"><PredictionModel /></TabsContent>
              <TabsContent value="risk-flags"><RiskFlags data={data} /></TabsContent>
              <TabsContent value="data-tables"><DataTables data={data} wsId={wsId} onChanged={() => refresh()} /></TabsContent>
              <TabsContent value="data-mapping"><DataMapping data={data} /></TabsContent>
            </Tabs>

            <AIAnalyst data={data} wsId={wsId} />
          </>
        )}
        <p className="text-center text-xs text-muted-foreground pt-4">Backstop · Fatigue engine ported from the original app · AI analysis by Claude (claude-opus-4-8)</p>
      </div>
    </div>
  );
}

/* ---------------- small components ---------------- */
function UploadBox({ label, cols, loaded, inputRef, onPick, disabled }) {
  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between">
        <Label className="text-sm font-medium">{label}</Label>
        {loaded && <Badge className="bg-green-100 text-green-800">Loaded</Badge>}
      </div>
      <div className="text-xs text-muted-foreground">Expected: {cols}</div>
      <Input ref={inputRef} type="file" accept=".csv,text/csv" multiple disabled={disabled}
        onChange={(e) => { const fl = e.target.files; if (fl && fl.length) onPick(fl); e.target.value = ''; }} />
      <p className="text-[11px] text-muted-foreground">Tip: select multiple files (Shift/⌘-click) to upload many at once.</p>
    </div>
  );
}

function StatCard({ title, value, sub, icon }) {
  return (
    <Card>
      <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
        <CardTitle className="text-sm font-medium">{title}</CardTitle>{icon}
      </CardHeader>
      <CardContent>
        <div className="text-2xl font-bold">{value}</div>
        <p className="text-xs text-muted-foreground">{sub}</p>
      </CardContent>
    </Card>
  );
}

function CatBadge({ category }) {
  return <Badge className={CAT_BG[category] || CAT_BG.NONE}>{category}</Badge>;
}

/* ---------------- Top Injuries ---------------- */
function TopInjuries({ data }) {
  const [sel, setSel] = useState(null);
  const top = data?.topInjuries?.top || [];
  const years = data?.topInjuries?.years || [];
  if (top.length === 0) return null;
  const selected = top.find((t) => t.injury_type === sel);
  return (
    <Card>
      <CardHeader>
        <CardTitle>Top 5 Injuries by Year</CardTitle>
        <CardDescription>Most common injury types and their frequency over time (click a card for details)</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          {top.map((t, i) => (
            <button key={t.injury_type} onClick={() => setSel(sel === t.injury_type ? null : t.injury_type)}
              className={`text-left rounded-lg border p-3 transition hover:border-primary ${sel === t.injury_type ? 'border-primary ring-1 ring-primary bg-primary/5' : ''}`}>
              <div className="text-xs text-muted-foreground">#{i + 1}</div>
              <div className="font-semibold leading-tight">{t.injury_type}</div>
              <div className="text-2xl font-bold">{t.total}</div>
              <div className="text-xs text-muted-foreground">Total cases</div>
            </button>
          ))}
        </div>

        <div className="rounded-md border overflow-x-auto">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Year</TableHead>
                {top.map((t) => <TableHead key={t.injury_type} className="text-center">{t.injury_type}</TableHead>)}
                <TableHead className="text-center">Total</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {years.map((y) => {
                const rowTotal = top.reduce((a, t) => a + (t.years[y] || 0), 0);
                return (
                  <TableRow key={y}>
                    <TableCell className="font-medium">{y}</TableCell>
                    {top.map((t) => <TableCell key={t.injury_type} className="text-center">{t.years[y] || 0}</TableCell>)}
                    <TableCell className="text-center font-semibold">{rowTotal}</TableCell>
                  </TableRow>
                );
              })}
            </TableBody>
          </Table>
        </div>

        {selected && (
          <div className="rounded-lg border p-4 bg-muted/30 space-y-2">
            <div className="font-semibold">{selected.injury_type} — detail</div>
            <div className="text-sm text-muted-foreground">Total cases: {selected.total}</div>
            <div className="grid gap-1 sm:grid-cols-3">
              {Object.entries(selected.years).sort().map(([y, c]) => (
                <div key={y} className="flex justify-between rounded border px-3 py-1 text-sm"><span>{y}</span><span className="font-medium">{c}</span></div>
              ))}
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

/* ---------------- Fatigue Scoring ---------------- */
function FatigueScoring({ data, wsId }) {
  const list = data?.fatigue || [];
  const [selId, setSelId] = useState(null);
  const [report, setReport] = useState('');
  const [reportLoading, setReportLoading] = useState(false);
  const [bulkBusy, setBulkBusy] = useState(false);
  const selected = list.find((f) => f.pitcher_id === selId);
  const flagged = list.filter((f) => ['EXTREME', 'HIGH'].includes(f.latest_category) || f.season_peak >= 60);

  const genReport = async () => {
    if (!selected) return;
    setReportLoading(true); setReport('');
    const res = await fetch('/api/ai/report', { method: 'POST', headers: { 'Content-Type': 'application/json', 'x-workspace-id': wsId }, body: JSON.stringify({ pitcher_id: selected.pitcher_id }) });
    const d = await res.json();
    setReport(d.report || d.error || 'No response');
    setReportLoading(false);
  };

  const CAT_FILL_PDF = { EXTREME: [239, 68, 68], HIGH: [249, 115, 22], MODERATE: [234, 179, 8], LOW: [132, 204, 22], MINIMAL: [34, 197, 94], NONE: [156, 163, 175], 'NO DATA': [156, 163, 175] };

  const drawChart = (doc, timeline, x, y, w, h) => {
    doc.setDrawColor(203, 213, 225); doc.setLineWidth(0.5);
    doc.line(x, y, x, y + h); doc.line(x, y + h, x + w, y + h);
    const yFor = (s) => y + h - (s / 100) * h;
    doc.setLineDashPattern([2, 2], 0);
    doc.setDrawColor(239, 68, 68); doc.line(x, yFor(80), x + w, yFor(80));
    doc.setDrawColor(249, 115, 22); doc.line(x, yFor(60), x + w, yFor(60));
    doc.setLineDashPattern([], 0);
    doc.setFontSize(7); doc.setTextColor(120);
    doc.text('80', x - 14, yFor(80) + 3); doc.text('60', x - 14, yFor(60) + 3); doc.text('0', x - 12, y + h + 3);
    const n = timeline.length || 1; const gp = 3; const bw = Math.max(2, (w - gp * (n + 1)) / n);
    timeline.forEach((g, i) => {
      const bx = x + gp + i * (bw + gp);
      const bh = (g.score / 100) * h;
      const c = CAT_FILL_PDF[g.category] || CAT_FILL_PDF.NONE;
      doc.setFillColor(c[0], c[1], c[2]);
      doc.rect(bx, y + h - bh, bw, Math.max(0.6, bh), 'F');
      if (n <= 16) { doc.setTextColor(120); doc.setFontSize(6); doc.text(String(g.game_date).slice(5), bx, y + h + 10); }
    });
  };

  const writePitcher = (doc, sel, rep) => {
    const M = 40; const W = doc.internal.pageSize.getWidth(); const PH = doc.internal.pageSize.getHeight();
    let y = 84;
    const line = (text, size = 10, style = 'normal', gap = 13) => {
      doc.setFont('helvetica', style); doc.setFontSize(size); doc.setTextColor(20);
      doc.splitTextToSize(String(text), W - M * 2).forEach((t) => { if (y > PH - M) { doc.addPage(); y = M; } doc.text(t, M, y); y += gap; });
    };
    const gap = () => { y += 6; };
    doc.setFillColor(15, 23, 42); doc.rect(0, 0, W, 60, 'F');
    doc.setTextColor(255); doc.setFont('helvetica', 'bold'); doc.setFontSize(16);
    doc.text('Backstop — Pitcher Fatigue & Injury Report', M, 38);
    line(`${sel.pitcher}  (MLBID ${sel.pitcher_id})`, 14, 'bold', 18);
    line(`Generated ${new Date().toLocaleString()}`, 9, 'normal', 14);
    line(`Games ${sel.games} · Pitches ${sel.pitches} · Latest ${sel.latest_game} score ${sel.latest_score} (${sel.latest_category}) · Season peak ${sel.season_peak}`, 10, 'normal', 16);
    gap(); line('Game Fatigue Score Timeline', 12, 'bold', 16);
    const ch = 130;
    if (y + ch > PH - M) { doc.addPage(); y = M; }
    drawChart(doc, sel.timeline, M + 18, y, W - M * 2 - 18, ch);
    y += ch + 22;
    line('Biomechanical Breakdown', 12, 'bold', 16);
    sel.drivers.forEach((d, i) => line(`${i + 1}. ${d.label} — ${d.flags} flags (${d.share}%), ${d.games_present} games`, 10));
    gap(); line('Fatigue by Pitch Type', 12, 'bold', 16);
    sel.pitch_types.forEach((p) => line(`${p.pitch_name} (${p.pitch_type}) — ${p.flagged}/${p.total} flagged (${p.flag_rate}%)`, 10));
    gap(); line('First Biomechanical Signal by Pitch Type', 12, 'bold', 16);
    sel.first_signals.forEach((s) => line(`${s.pitch_name}: ${s.sequence.map((q) => `${q.label} ${q.first_date}`).join(' -> ')}`, 10));
    gap(); line('Game-by-Game Detail', 12, 'bold', 16);
    sel.timeline.forEach((g) => line(`${g.game_date}  |  ${g.days_rest === null ? '-' : g.days_rest + 'd'} rest  |  ${g.total_pitches}p  |  score ${g.score} (${g.category})  |  ${g.drivers}`, 9, 'normal', 12));
    if (sel.lead_up) {
      gap(); line(`Lead-Up to Injury: ${sel.lead_up.injury_type} (${sel.lead_up.injury_date})`, 12, 'bold', 16);
      line(`${sel.lead_up.high_count} of last ${sel.lead_up.total} appearances at HIGH or above.`, 10, 'normal', 14);
      sel.lead_up.alerts.forEach((a) => line(`- ${a.date}: ${a.alert}`, 9, 'normal', 12));
    }
    if (rep) { gap(); line('AI Injury-Risk Report (Claude)', 12, 'bold', 16); line(rep.replace(/\*\*/g, '').replace(/^#+\s*/gm, ''), 10, 'normal', 13); }
  };

  const exportPdf = async () => {
    if (!selected) return;
    const jsPDF = await ensureJsPDF();
    const doc = new jsPDF({ unit: 'pt', format: 'a4' });
    writePitcher(doc, selected, report);
    doc.save(`${selected.pitcher.replace(/[^a-z0-9]/gi, '_')}_fatigue_report.pdf`);
  };

  const exportAllFlagged = async () => {
    if (!flagged.length) return;
    setBulkBusy(true);
    try {
      const jsPDF = await ensureJsPDF();
      const doc = new jsPDF({ unit: 'pt', format: 'a4' });
      flagged.forEach((f, idx) => { if (idx > 0) doc.addPage(); writePitcher(doc, f, ''); });
      doc.save(`flagged_pitchers_fatigue_reports_${flagged.length}.pdf`);
    } finally { setBulkBusy(false); }
  };

  if (list.length === 0) return <EmptyState msg="Upload pitch-history data (or load the Angel Zerpa preset) to see fatigue scoring." />;

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <div className="flex items-start justify-between gap-4 flex-wrap">
            <div>
              <CardTitle>Fatigue Scoring by Pitcher</CardTitle>
              <CardDescription>Per-pitch fatigue vs pitch-type-specific rolling 3-game baselines. Weights: velocity 25%, spin 25%, release drift 25%, extension 15%, breaking-ball mix decline 10%. Click a pitcher for their timeline.</CardDescription>
            </div>
            <Button variant="outline" className="shrink-0" disabled={bulkBusy || flagged.length === 0} onClick={exportAllFlagged}>
              {bulkBusy ? <Loader2 className="h-4 w-4 mr-1 animate-spin" /> : <Download className="h-4 w-4 mr-1" />} Export All Flagged ({flagged.length})
            </Button>
          </div>
        </CardHeader>
        <CardContent>
          <div className="rounded-md border overflow-x-auto">
            <Table>
              <TableHeader><TableRow>
                <TableHead>Pitcher</TableHead><TableHead className="text-center">Games</TableHead><TableHead className="text-center">Pitches</TableHead>
                <TableHead>Latest Game</TableHead><TableHead className="text-center">Latest Score</TableHead><TableHead>Category</TableHead><TableHead className="text-center">Season Peak</TableHead>
              </TableRow></TableHeader>
              <TableBody>
                {list.map((f) => (
                  <TableRow key={f.pitcher_id || f.pitcher} className={`cursor-pointer ${selId === f.pitcher_id ? 'bg-muted/50' : ''}`} onClick={() => { setSelId(f.pitcher_id); setReport(''); }}>
                    <TableCell className="font-medium">{f.pitcher}</TableCell>
                    <TableCell className="text-center">{f.games}</TableCell>
                    <TableCell className="text-center">{f.pitches}</TableCell>
                    <TableCell>{f.latest_game}</TableCell>
                    <TableCell className="text-center font-semibold">{f.latest_score}</TableCell>
                    <TableCell><CatBadge category={f.latest_category} /></TableCell>
                    <TableCell className="text-center">{f.season_peak}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
        </CardContent>
      </Card>

      {selected && (
        <>
          <Card>
            <CardHeader>
              <div className="flex items-start justify-between gap-4 flex-wrap">
                <div>
                  <CardTitle>{selected.pitcher} — Game Fatigue Score Timeline</CardTitle>
                  <CardDescription>Game score = % of pitches violating any threshold vs the rolling 3-game baseline + severity bonus for level-5 pitches. Asterisked baselines used fewer than 3 prior games.</CardDescription>
                </div>
                <div className="flex gap-2 shrink-0">
                  <Button variant="outline" onClick={exportPdf}><Download className="h-4 w-4 mr-1" /> Export PDF</Button>
                  <Button onClick={genReport} disabled={reportLoading}>
                    {reportLoading ? <Loader2 className="h-4 w-4 mr-1 animate-spin" /> : <Sparkles className="h-4 w-4 mr-1" />} Generate AI Report
                  </Button>
                </div>
              </div>
            </CardHeader>
            <CardContent>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={selected.timeline.map((g) => ({ date: g.game_date.slice(5), score: g.score, category: g.category }))}>
                    <XAxis dataKey="date" fontSize={12} /><YAxis domain={[0, 100]} fontSize={12} />
                    <RTooltip formatter={(v, n, p) => [`${v} (${p.payload.category})`, 'Fatigue Score']} />
                    <ReferenceLine y={80} stroke="#ef4444" strokeDasharray="4 4" />
                    <ReferenceLine y={60} stroke="#f97316" strokeDasharray="4 4" />
                    <Bar dataKey="score" radius={[4, 4, 0, 0]}>
                      {selected.timeline.map((g, i) => <Cell key={i} fill={CAT_FILL[g.category] || '#9ca3af'} />)}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
              {report && (
                <div className="mt-4 rounded-lg border bg-muted/30 p-4">
                  <div className="flex items-center gap-2 text-sm font-semibold mb-2"><Bot className="h-4 w-4 text-primary" /> AI Injury-Risk Report (Claude)</div>
                  <div className="text-sm whitespace-pre-wrap leading-relaxed">{report}</div>
                </div>
              )}
            </CardContent>
          </Card>

          {selected.lead_up && (
            <Card>
              <CardHeader>
                <CardTitle>Lead-Up to Injury ({selected.lead_up.injury_type}, {selected.lead_up.injury_date})</CardTitle>
                <CardDescription>{selected.lead_up.high_count} of the last {selected.lead_up.total} appearances at HIGH or above</CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
                  {selected.lead_up.games.map((g) => (
                    <div key={g.date} className="rounded-lg border p-3">
                      <div className="flex items-center justify-between">
                        <div className="text-sm font-medium">{g.date} · {g.days_rest ?? '-'}d rest</div>
                        <span className="text-lg font-bold" style={{ color: CAT_FILL[g.category] }}>{g.score}</span>
                      </div>
                      <div className="text-xs text-muted-foreground">{g.drivers}</div>
                    </div>
                  ))}
                </div>
                {selected.lead_up.alerts.length > 0 && (
                  <div className="space-y-1">
                    {selected.lead_up.alerts.map((a, i) => (
                      <div key={i} className="text-sm flex items-start gap-2"><AlertTriangle className="h-4 w-4 text-orange-500 mt-0.5 shrink-0" /><span><b>{a.date}:</b> {a.alert}</span></div>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>
          )}

          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader><CardTitle>Biomechanical Breakdown</CardTitle><CardDescription>What drove the fatigue flags across the season</CardDescription></CardHeader>
              <CardContent className="space-y-2">
                {selected.drivers.map((d, i) => (
                  <div key={d.key} className="flex items-center justify-between rounded border p-2">
                    <span className="text-sm">{i + 1}. {d.label}</span>
                    <span className="text-sm text-muted-foreground"><b className="text-foreground">{d.flags}</b> flags ({d.share}%) · {d.games_present} games</span>
                  </div>
                ))}
              </CardContent>
            </Card>
            <Card>
              <CardHeader><CardTitle>Fatigue by Pitch Type</CardTitle><CardDescription>Flag rate per pitch type</CardDescription></CardHeader>
              <CardContent className="space-y-2">
                {selected.pitch_types.map((p) => (
                  <div key={p.pitch_type} className="flex items-center justify-between rounded border p-2">
                    <span className="text-sm">{p.pitch_name} ({p.pitch_type})</span>
                    <span className="text-sm text-muted-foreground">{p.flagged}/{p.total} flagged ({p.flag_rate}%)</span>
                  </div>
                ))}
              </CardContent>
            </Card>
          </div>

          <Card>
            <CardHeader><CardTitle>First Biomechanical Signal by Pitch Type</CardTitle><CardDescription>The order each signal first appeared per pitch — the breakdown/compensation sequence.</CardDescription></CardHeader>
            <CardContent className="space-y-3">
              {selected.first_signals.map((s) => (
                <div key={s.pitch_type} className="rounded border p-3">
                  <div className="font-medium mb-1">{s.pitch_name} ({s.pitch_type})</div>
                  <div className="flex flex-wrap items-center gap-2 text-sm">
                    {s.sequence.map((q, i) => (
                      <span key={q.metric} className="flex items-center gap-2">
                        <span className={`rounded px-2 py-0.5 ${i === 0 ? 'bg-primary text-primary-foreground' : 'bg-muted'}`}>{q.label} · {q.first_date.slice(5)} ({q.total_flags})</span>
                        {i < s.sequence.length - 1 && <span className="text-muted-foreground">→</span>}
                      </span>
                    ))}
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Game-by-Game Detail</CardTitle>
              <CardDescription>* = 2-game baseline, ** = 1-game baseline, *** = intra-game baseline (first appearance)</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="rounded-md border overflow-x-auto">
                <Table>
                  <TableHeader><TableRow>
                    <TableHead>Date</TableHead><TableHead>Rest</TableHead><TableHead className="text-center">Pitches</TableHead>
                    <TableHead className="text-center">Score</TableHead><TableHead>Category</TableHead><TableHead>Flagged</TableHead><TableHead>Drivers</TableHead><TableHead className="text-center">BB Mix Δ</TableHead>
                  </TableRow></TableHeader>
                  <TableBody>
                    {selected.timeline.map((g) => (
                      <TableRow key={g.game_date}>
                        <TableCell className="font-medium">{g.game_date}{'*'.repeat(g.asterisk_count)}</TableCell>
                        <TableCell>{g.days_rest === null ? '-' : `${g.days_rest}d`}</TableCell>
                        <TableCell className="text-center">{g.total_pitches}</TableCell>
                        <TableCell className="text-center font-semibold">{g.score}</TableCell>
                        <TableCell><CatBadge category={g.category} /></TableCell>
                        <TableCell>{g.high_fatigue_count}/{g.total_pitches}</TableCell>
                        <TableCell className="text-sm">{g.drivers}</TableCell>
                        <TableCell className="text-center text-sm">{g.bb_mix_delta > 0 ? '+' : ''}{g.bb_mix_delta}%</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>
            </CardContent>
          </Card>

          {selected.latest_flagged.length > 0 && (
            <Card>
              <CardHeader><CardTitle>Flagged Pitches — {selected.latest_game} ({selected.latest_score}/100 {selected.latest_category})</CardTitle>
                <CardDescription>Pitches exceeding thresholds in the most recent appearance, scored against the rolling 3-game baseline</CardDescription></CardHeader>
              <CardContent>
                <div className="rounded-md border overflow-x-auto">
                  <Table>
                    <TableHeader><TableRow>
                      <TableHead>Pitch #</TableHead><TableHead>Type</TableHead><TableHead className="text-center">Velocity</TableHead><TableHead className="text-center">Spin</TableHead>
                      <TableHead className="text-center">Release Drift</TableHead><TableHead className="text-center">Extension</TableHead><TableHead className="text-center">Pitch Score</TableHead><TableHead>Category</TableHead>
                    </TableRow></TableHeader>
                    <TableBody>
                      {selected.latest_flagged.map((p, i) => (
                        <TableRow key={i}>
                          <TableCell>{p.pitch_no}</TableCell><TableCell>{p.pitch_type}</TableCell>
                          <TableCell className="text-center">{p.velocity_score || '-'}</TableCell>
                          <TableCell className="text-center">{p.spin_score || '-'}</TableCell>
                          <TableCell className="text-center">{p.release_score || '-'}</TableCell>
                          <TableCell className="text-center">{p.extension_score || '-'}</TableCell>
                          <TableCell className="text-center font-semibold">{p.fatigue_score_100}</TableCell>
                          <TableCell><CatBadge category={p.fatigue_category} /></TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </div>
              </CardContent>
            </Card>
          )}
        </>
      )}
    </div>
  );
}

/* ---------------- Pitcher Profiles ---------------- */
function PitcherProfiles({ data }) {
  const injuries = data?.injuries || []; const stats = data?.stats || []; const fatigue = data?.fatigue || [];
  const pitchers = useMemo(() => {
    const map = {};
    injuries.forEach((i) => { const k = i.pitcher_id || i.pitcher_name; map[k] = map[k] || { id: i.pitcher_id, name: i.pitcher_name }; });
    stats.forEach((s) => { const k = s.pitcher_id || s.pitcher_name; map[k] = map[k] || { id: s.pitcher_id, name: s.pitcher_name }; if (!map[k].name) map[k].name = s.pitcher_name; });
    fatigue.forEach((f) => { const k = f.pitcher_id || f.pitcher; map[k] = map[k] || { id: f.pitcher_id, name: f.pitcher }; });
    return Object.values(map);
  }, [injuries, stats, fatigue]);
  const [sel, setSel] = useState(null);
  useEffect(() => { if (!sel && pitchers.length) setSel(pitchers[0].id); }, [pitchers, sel]);
  if (pitchers.length === 0) return <EmptyState msg="Upload injury or statistics data to see pitcher profiles." />;
  const p = pitchers.find((x) => x.id === sel) || pitchers[0];
  const pStats = stats.filter((s) => s.pitcher_id === p.id).sort((a, b) => a.year - b.year);
  const pInj = injuries.filter((i) => i.pitcher_id === p.id);
  const pFat = fatigue.find((f) => f.pitcher_id === p.id);

  return (
    <div className="grid gap-6 lg:grid-cols-4">
      <Card className="lg:col-span-1">
        <CardHeader><CardTitle>Pitchers</CardTitle></CardHeader>
        <CardContent className="space-y-1 max-h-[520px] overflow-y-auto">
          {pitchers.map((x) => (
            <button key={x.id || x.name} onClick={() => setSel(x.id)} className={`w-full text-left rounded px-3 py-2 text-sm ${sel === x.id ? 'bg-primary text-primary-foreground' : 'hover:bg-muted'}`}>{x.name || x.id}</button>
          ))}
        </CardContent>
      </Card>
      <Card className="lg:col-span-3">
        <CardHeader>
          <CardTitle className="flex items-center gap-2"><Users className="h-5 w-5" /> {p.name || p.id}</CardTitle>
          <CardDescription className="flex items-center gap-2">
            <span>Detailed injury history and performance analysis</span>
            {p.id && <a className="inline-flex items-center gap-1 text-blue-600 hover:text-blue-800 text-xs" target="_blank" rel="noopener noreferrer" href={`https://baseballsavant.mlb.com/savant-player/${p.id}?stats=career-r-pitching-mlb`}><ExternalLink className="h-3 w-3" /> View on Baseball Savant</a>}
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {pFat && (
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              <MiniStat label="Games" value={pFat.games} />
              <MiniStat label="Pitches" value={pFat.pitches} />
              <MiniStat label="Latest Score" value={`${pFat.latest_score} (${pFat.latest_category})`} />
              <MiniStat label="Season Peak" value={pFat.season_peak} />
            </div>
          )}
          <div>
            <div className="font-semibold mb-2">Season Stats</div>
            {pStats.length ? (
              <div className="rounded-md border overflow-x-auto"><Table>
                <TableHeader><TableRow><TableHead>Year</TableHead><TableHead>Age</TableHead><TableHead>G</TableHead><TableHead>IP</TableHead><TableHead>ERA</TableHead><TableHead>K</TableHead><TableHead>BB</TableHead><TableHead>Velo</TableHead><TableHead>Spin</TableHead></TableRow></TableHeader>
                <TableBody>{pStats.map((s, i) => <TableRow key={i}><TableCell>{s.year}</TableCell><TableCell>{s.age}</TableCell><TableCell>{s.games}</TableCell><TableCell>{s.innings_pitched}</TableCell><TableCell>{s.era}</TableCell><TableCell>{s.strikeouts}</TableCell><TableCell>{s.walks}</TableCell><TableCell>{s.velocity_avg}</TableCell><TableCell>{s.spin_rate_avg}</TableCell></TableRow>)}</TableBody>
              </Table></div>
            ) : <p className="text-sm text-muted-foreground">No season stats.</p>}
          </div>
          <div>
            <div className="font-semibold mb-2">Injury History</div>
            {pInj.length ? (
              <div className="space-y-2">{pInj.map((i, idx) => (
                <div key={idx} className="rounded border p-3 text-sm flex items-center justify-between">
                  <div><b>{i.injury_type}</b> · {i.injury_date}</div>
                  <div className="text-muted-foreground">{i.severity} · {i.games_missed} games missed</div>
                </div>
              ))}</div>
            ) : <p className="text-sm text-muted-foreground">No injuries on record.</p>}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
function MiniStat({ label, value }) {
  return <div className="rounded-lg border p-3 text-center"><div className="text-lg font-bold">{value}</div><div className="text-xs text-muted-foreground">{label}</div></div>;
}

/* ---------------- Injury Analysis ---------------- */
function InjuryAnalysis({ data }) {
  const injuries = data?.injuries || [];
  if (injuries.length === 0) return <EmptyState msg="Upload injury data to see injury analysis." />;
  const bySeverity = groupCount(injuries, (i) => i.severity || 'Unknown');
  const byPosition = groupCount(injuries, (i) => i.position || 'P');
  const byType = groupCount(injuries, (i) => i.injury_type || 'Unknown');
  const byTeam = groupCount(injuries, (i) => i.team || 'Unknown');
  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <ChartCard title="Injuries by Type"><BarChartH data={byType} /></ChartCard>
      <ChartCard title="Injuries by Severity"><PieChartC data={bySeverity} /></ChartCard>
      <ChartCard title="Injuries by Position"><BarChartH data={byPosition} /></ChartCard>
      <ChartCard title="Injuries by Team"><BarChartH data={byTeam} /></ChartCard>
    </div>
  );
}

/* ---------------- Statistical Analysis ---------------- */
function StatisticalAnalysis({ data }) {
  const injuries = data?.injuries || []; const stats = data?.stats || [];
  if (injuries.length === 0 && stats.length === 0) return <EmptyState msg="Upload data to see statistical analysis." />;
  const avgMissedByType = useMemo(() => {
    const m = {};
    injuries.forEach((i) => { const t = i.injury_type || 'Unknown'; (m[t] = m[t] || []).push(Number(i.games_missed) || 0); });
    return Object.entries(m).map(([name, arr]) => ({ name, value: Math.round((arr.reduce((a, b) => a + b, 0) / arr.length) * 10) / 10 })).sort((a, b) => b.value - a.value);
  }, [injuries]);
  const eraDist = stats.map((s) => ({ name: `${s.pitcher_name?.split(' ')[0] || ''} ${s.year}`, value: Number(s.era) || 0 })).filter((x) => x.value > 0);
  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <ChartCard title="Avg Games Missed by Injury Type"><BarChartH data={avgMissedByType} /></ChartCard>
      <ChartCard title="ERA by Season Line"><BarChartH data={eraDist} /></ChartCard>
      <Card className="lg:col-span-2">
        <CardHeader><CardTitle>Season Statistics</CardTitle><CardDescription>All uploaded Baseball Savant season stat lines</CardDescription></CardHeader>
        <CardContent>
          <div className="rounded-md border overflow-x-auto"><Table>
            <TableHeader><TableRow><TableHead>Pitcher</TableHead><TableHead>Year</TableHead><TableHead>IP</TableHead><TableHead>ERA</TableHead><TableHead>K/9</TableHead><TableHead>BB/9</TableHead><TableHead>Velo</TableHead><TableHead>Spin</TableHead></TableRow></TableHeader>
            <TableBody>{stats.map((s, i) => {
              const ip = Number(s.innings_pitched) || 0;
              return <TableRow key={i}><TableCell>{s.pitcher_name}</TableCell><TableCell>{s.year}</TableCell><TableCell>{s.innings_pitched}</TableCell><TableCell>{s.era}</TableCell><TableCell>{ip ? (9 * s.strikeouts / ip).toFixed(1) : '-'}</TableCell><TableCell>{ip ? (9 * s.walks / ip).toFixed(1) : '-'}</TableCell><TableCell>{s.velocity_avg}</TableCell><TableCell>{s.spin_rate_avg}</TableCell></TableRow>;
            })}</TableBody>
          </Table></div>
        </CardContent>
      </Card>
    </div>
  );
}

/* ---------------- Prediction Model ---------------- */
function PredictionModel() {
  const [f, setF] = useState({ veloDrop: 0, spinDrop: 0, bb9: 3, k9: 8, era: 3.5, age: 27, pitchCount: 90 });
  const set = (k, v) => setF((p) => ({ ...p, [k]: Number(v) }));
  const flags = [];
  if (f.veloDrop > 1.5) flags.push('Fastball velocity drop');
  if (f.spinDrop > 150) flags.push('Spin rate drop');
  if (f.bb9 > 4.5) flags.push('High walk rate (BB/9)');
  if (f.era > 4.5) flags.push('High ERA');
  if (f.age > 30) flags.push('Age-related risk');
  if (f.pitchCount > 100) flags.push('High pitch count');
  if (f.k9 < 7) flags.push('Low strikeout rate (K/9)');
  const score = flags.length;
  const level = score >= 4 ? { t: 'HIGH', c: 'EXTREME' } : score >= 2 ? { t: 'ELEVATED', c: 'HIGH' } : score >= 1 ? { t: 'MODERATE', c: 'MODERATE' } : { t: 'LOW', c: 'MINIMAL' };
  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <Card>
        <CardHeader><CardTitle>Injury Risk Calculator</CardTitle><CardDescription>Enter a pitcher&apos;s indicators to estimate composite injury risk using the same thresholds as the Risk Flags engine.</CardDescription></CardHeader>
        <CardContent className="space-y-3">
          {[['veloDrop', 'Velocity drop vs prior season (mph)'], ['spinDrop', 'Spin drop vs prior season (rpm)'], ['bb9', 'Walk rate BB/9'], ['k9', 'Strikeout rate K/9'], ['era', 'ERA'], ['age', 'Age'], ['pitchCount', 'Avg pitch count']].map(([k, lbl]) => (
            <div key={k} className="flex items-center justify-between gap-4">
              <Label className="text-sm">{lbl}</Label>
              <Input type="number" step="0.1" value={f[k]} onChange={(e) => set(k, e.target.value)} className="w-28" />
            </div>
          ))}
        </CardContent>
      </Card>
      <Card>
        <CardHeader><CardTitle>Risk Assessment</CardTitle><CardDescription>Composite of triggered risk flags</CardDescription></CardHeader>
        <CardContent className="space-y-4">
          <div className="text-center py-4">
            <div className="text-5xl font-bold" style={{ color: CAT_FILL[level.c] }}>{score}</div>
            <div className="text-sm text-muted-foreground">flags triggered</div>
            <div className="mt-2"><CatBadge category={level.c} /> <span className="ml-2 font-semibold">{level.t} RISK</span></div>
          </div>
          {flags.length ? (
            <ul className="space-y-1 text-sm">{flags.map((x) => <li key={x} className="flex items-center gap-2"><AlertTriangle className="h-4 w-4 text-orange-500" /> {x}</li>)}</ul>
          ) : <p className="text-sm text-muted-foreground text-center">No risk flags triggered at these values.</p>}
          <p className="text-xs text-muted-foreground">Methodology: each indicator that crosses its clinical threshold (velocity &gt;1.5mph drop, spin &gt;150rpm drop, BB/9 &gt;4.5, ERA &gt;4.5, age &gt;30, pitch count &gt;100, K/9 &lt;7) contributes one flag. More flags = higher accumulated injury risk.</p>
        </CardContent>
      </Card>
    </div>
  );
}

/* ---------------- Risk Flags ---------------- */
function RiskFlags({ data }) {
  const rf = data?.riskFlags;
  if (!rf) return <EmptyState msg="Upload injury and statistics data to run risk-flag analysis." />;
  return (
    <div className="space-y-6">
      <Card>
        <CardHeader><CardTitle>Risk Flag Configuration</CardTitle><CardDescription>Flags whose source columns are absent from the uploaded data are grayed out and excluded from analysis.</CardDescription></CardHeader>
        <CardContent className="grid gap-3">
          {rf.flags.map((f) => (
            <div key={f.name} className={`flex items-center gap-4 p-3 border rounded-lg ${f.available ? '' : 'opacity-60'}`}>
              <Checkbox checked={f.available} disabled />
              <div className="flex-1">
                <div className="font-medium flex items-center gap-2">{f.name}{!f.available && <Badge variant="outline" className="text-xs font-normal">No data in uploaded CSV</Badge>}</div>
                <div className="text-sm text-muted-foreground">{f.description}</div>
              </div>
              <div className="text-sm text-muted-foreground">Threshold: <b className="text-foreground">{f.threshold}</b></div>
            </div>
          ))}
        </CardContent>
      </Card>

      <div className="grid md:grid-cols-3 gap-4">
        <StatCard title="Total Analyzed" value={rf.summary.total} sub="Injury cases with pre-injury data" icon={<Stethoscope className="h-4 w-4 text-muted-foreground" />} />
        <StatCard title="Potentially Preventable" value={rf.summary.preventable} sub={`${rf.summary.preventablePct}% of analyzed cases`} icon={<Activity className="h-4 w-4 text-green-600" />} />
        <StatCard title="Average Risk Score" value={rf.summary.avgRisk} sub="Flags per injury case" icon={<AlertTriangle className="h-4 w-4 text-orange-600" />} />
      </div>

      <Card>
        <CardHeader><CardTitle>Risk Flag Effectiveness</CardTitle><CardDescription>How often each flag would have identified at-risk pitchers</CardDescription></CardHeader>
        <CardContent className="space-y-2">
          {rf.flags.map((f) => (
            <div key={f.name} className={`flex items-center justify-between p-3 border rounded-lg ${f.available ? '' : 'opacity-60'}`}>
              <div className="flex items-center gap-3">
                <div className="font-medium">{f.name}</div>
                {f.available ? <Badge variant={f.effectiveness > 50 ? 'default' : 'secondary'}>{f.effectiveness}% effective</Badge> : <Badge variant="outline">No data in uploaded CSV</Badge>}
              </div>
              <div className="text-sm text-muted-foreground">{f.available ? `${f.triggered} / ${rf.summary.total} cases` : 'excluded from analysis'}</div>
            </div>
          ))}
        </CardContent>
      </Card>

      <Card>
        <CardHeader><CardTitle>Detailed Analysis Results</CardTitle><CardDescription>Individual injury cases and their risk flags</CardDescription></CardHeader>
        <CardContent>
          {rf.analysis.length ? (
            <div className="rounded-md border overflow-x-auto"><Table>
              <TableHeader><TableRow><TableHead>Pitcher</TableHead><TableHead>Injury</TableHead><TableHead>Date</TableHead><TableHead className="text-center">Risk Score</TableHead><TableHead>Flags Triggered</TableHead></TableRow></TableHeader>
              <TableBody>{rf.analysis.map((a, i) => (
                <TableRow key={i}><TableCell className="font-medium">{a.pitcher_name}</TableCell><TableCell>{a.injury_type}</TableCell><TableCell>{a.injury_date}</TableCell><TableCell className="text-center font-semibold">{a.riskScore}</TableCell><TableCell className="text-sm">{a.flagsTriggered.join(', ') || '-'}</TableCell></TableRow>
              ))}</TableBody>
            </Table></div>
          ) : <p className="text-sm text-muted-foreground">No injury cases with pre-injury season data (need the season prior to injury). Upload multi-season stats to enable this analysis.</p>}
        </CardContent>
      </Card>
    </div>
  );
}

/* ---------------- Data Tables (with CRUD) ---------------- */
const SCHEMAS = {
  injuries: {
    title: 'Injuries',
    fields: [
      { k: 'pitcher_name', l: 'Pitcher', t: 'text' }, { k: 'pitcher_id', l: 'MLBID', t: 'text' },
      { k: 'injury_type', l: 'Injury Type', t: 'text' }, { k: 'injury_date', l: 'Injury Date', t: 'date' },
      { k: 'severity', l: 'Severity', t: 'text' }, { k: 'games_missed', l: 'Games Missed', t: 'number' },
      { k: 'age_at_injury', l: 'Age At Injury', t: 'number' }, { k: 'team', l: 'Team', t: 'text' }, { k: 'position', l: 'Position', t: 'text' },
    ],
    cols: [['pitcher_name', 'Pitcher'], ['pitcher_id', 'MLBID'], ['injury_type', 'Injury'], ['injury_date', 'Date'], ['severity', 'Severity'], ['games_missed', 'Missed'], ['team', 'Team']],
  },
  stats: {
    title: 'Season Stats',
    fields: [
      { k: 'pitcher_name', l: 'Pitcher', t: 'text' }, { k: 'pitcher_id', l: 'Player ID', t: 'text' }, { k: 'year', l: 'Year', t: 'number' },
      { k: 'age', l: 'Age', t: 'number' }, { k: 'games', l: 'Games', t: 'number' }, { k: 'innings_pitched', l: 'Innings Pitched', t: 'number' },
      { k: 'era', l: 'ERA', t: 'number' }, { k: 'whip', l: 'WHIP', t: 'number' }, { k: 'strikeouts', l: 'Strikeouts', t: 'number' },
      { k: 'walks', l: 'Walks', t: 'number' }, { k: 'hits_allowed', l: 'Hits Allowed', t: 'number' }, { k: 'home_runs', l: 'Home Runs', t: 'number' },
      { k: 'pitch_count_avg', l: 'Avg Pitch Count', t: 'number' }, { k: 'velocity_avg', l: 'Fastball Velo', t: 'number' }, { k: 'spin_rate_avg', l: 'Fastball Spin', t: 'number' },
    ],
    cols: [['pitcher_name', 'Pitcher'], ['year', 'Year'], ['games', 'G'], ['innings_pitched', 'IP'], ['era', 'ERA'], ['strikeouts', 'K'], ['walks', 'BB'], ['velocity_avg', 'Velo'], ['spin_rate_avg', 'Spin']],
  },
  pitches: {
    title: 'Pitch History',
    fields: [
      { k: 'pitcher_name', l: 'Pitcher', t: 'text' }, { k: 'pitcher_id', l: 'Pitcher ID', t: 'text' }, { k: 'game_date', l: 'Game Date', t: 'date' },
      { k: 'pitch_no', l: 'Pitch #', t: 'number' }, { k: 'pitch_type', l: 'Pitch Type', t: 'text' }, { k: 'velocity', l: 'Release Speed', t: 'number' },
      { k: 'spin_rate', l: 'Spin Rate', t: 'number' }, { k: 'release_pos_x', l: 'Release Pos X', t: 'number' }, { k: 'release_pos_z', l: 'Release Pos Z', t: 'number' }, { k: 'extension', l: 'Extension', t: 'number' },
    ],
    cols: [['pitcher_name', 'Pitcher'], ['game_date', 'Date'], ['pitch_no', 'Pitch #'], ['pitch_type', 'Type'], ['velocity', 'Velo'], ['spin_rate', 'Spin'], ['release_pos_x', 'Rel X'], ['release_pos_z', 'Rel Z'], ['extension', 'Ext']],
  },
};

function DataTables({ data, wsId, onChanged }) {
  const injuries = data?.injuries || []; const stats = data?.stats || []; const pitches = data?.pitches || [];
  return (
    <div className="space-y-6">
      <Card className="border-primary/20 bg-primary/5">
        <CardContent className="py-3 text-sm text-muted-foreground flex items-center gap-2">
          <Database className="h-4 w-4" /> All records are saved to your workspace database and persist across sessions. Use <b className="text-foreground">Add</b>, <Pencil className="h-3 w-3 inline" /> edit, or <Trash2 className="h-3 w-3 inline" /> delete to manage them.
        </CardContent>
      </Card>
      <RecordManager type="injuries" schema={SCHEMAS.injuries} rows={injuries} wsId={wsId} onChanged={onChanged} />
      <RecordManager type="stats" schema={SCHEMAS.stats} rows={stats} wsId={wsId} onChanged={onChanged} />
      <RecordManager type="pitches" schema={SCHEMAS.pitches} rows={pitches} wsId={wsId} onChanged={onChanged} limit={150} />
    </div>
  );
}

function RecordManager({ type, schema, rows, wsId, onChanged, limit }) {
  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState({});
  const [saving, setSaving] = useState(false);
  const shown = limit ? rows.slice(0, limit) : rows;

  const post = (route, body) => fetch(`/api/${route}`, { method: 'POST', headers: { 'Content-Type': 'application/json', 'x-workspace-id': wsId }, body: JSON.stringify(body) });

  const openNew = () => { setEditing(null); setForm(Object.fromEntries(schema.fields.map((f) => [f.k, f.t === 'number' ? 0 : '']))); setOpen(true); };
  const openEdit = (r) => { setEditing(r); setForm({ ...r }); setOpen(true); };
  const save = async () => {
    setSaving(true);
    await post(editing ? 'record/update' : 'record/create', editing ? { type, id: editing.id, record: form } : { type, record: form });
    setSaving(false); setOpen(false); onChanged();
  };
  const del = async (r) => { await post('record/delete', { type, id: r.id }); onChanged(); };

  return (
    <Card>
      <CardHeader className="flex flex-row items-center justify-between space-y-0">
        <div>
          <CardTitle>{schema.title}</CardTitle>
          <CardDescription>{rows.length} record{rows.length === 1 ? '' : 's'}{limit && rows.length > limit ? ` (showing first ${limit})` : ''}</CardDescription>
        </div>
        <Button size="sm" onClick={openNew}><Plus className="h-4 w-4 mr-1" /> Add</Button>
      </CardHeader>
      <CardContent>
        {shown.length ? (
          <div className="rounded-md border overflow-x-auto max-h-[440px] overflow-y-auto"><Table>
            <TableHeader><TableRow>{schema.cols.map(([k, l]) => <TableHead key={k}>{l}</TableHead>)}<TableHead className="text-right">Actions</TableHead></TableRow></TableHeader>
            <TableBody>{shown.map((r, i) => (
              <TableRow key={r.id || i}>
                {schema.cols.map(([k]) => <TableCell key={k}>{r[k] === null || r[k] === undefined || r[k] === '' ? '-' : String(r[k])}</TableCell>)}
                <TableCell className="text-right whitespace-nowrap">
                  <Button variant="ghost" size="icon" className="h-8 w-8" onClick={() => openEdit(r)}><Pencil className="h-4 w-4" /></Button>
                  <Button variant="ghost" size="icon" className="h-8 w-8 text-red-600 hover:text-red-700" onClick={() => del(r)}><Trash2 className="h-4 w-4" /></Button>
                </TableCell>
              </TableRow>
            ))}</TableBody>
          </Table></div>
        ) : <p className="text-sm text-muted-foreground">No records yet. Click <b>Add</b> to create one.</p>}
      </CardContent>

      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-h-[85vh] overflow-y-auto sm:max-w-lg">
          <DialogHeader><DialogTitle>{editing ? 'Edit' : 'Add'} {schema.title} record</DialogTitle></DialogHeader>
          <div className="grid gap-3 sm:grid-cols-2">
            {schema.fields.map((f) => (
              <div key={f.k} className="space-y-1">
                <Label className="text-xs">{f.l}</Label>
                <Input type={f.t === 'number' ? 'number' : (f.t === 'date' ? 'date' : 'text')} step="any" value={form[f.k] ?? ''} onChange={(e) => setForm((p) => ({ ...p, [f.k]: e.target.value }))} />
              </div>
            ))}
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setOpen(false)}>Cancel</Button>
            <Button onClick={save} disabled={saving}>{saving ? <Loader2 className="h-4 w-4 animate-spin" /> : (editing ? 'Save changes' : 'Add record')}</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </Card>
  );
}

/* ---------------- Data Mapping ---------------- */
function DataMapping({ data }) {
  const m = data?.mapping;
  if (!m) return <EmptyState msg="Upload data to see column mapping." />;
  const block = (title, fields) => (
    <Card>
      <CardHeader><CardTitle>{title}</CardTitle><CardDescription>Detected vs expected columns</CardDescription></CardHeader>
      <CardContent className="space-y-2">
        {fields.map((f) => (
          <div key={f.field} className="flex items-center justify-between rounded border p-2 text-sm">
            <span className={f.present ? '' : 'text-muted-foreground'}>{f.field}</span>
            {f.present ? <Badge className="bg-green-100 text-green-800">mapped</Badge> : <Badge variant="outline" className="text-muted-foreground">missing</Badge>}
          </div>
        ))}
      </CardContent>
    </Card>
  );
  return <div className="grid gap-6 lg:grid-cols-3">{block('Injury CSV', m.injuries)}{block('Statistics CSV', m.stats)}{block('Pitch History CSV', m.pitches)}</div>;
}

/* ---------------- AI Analyst ---------------- */
function AIAnalyst({ data, wsId }) {
  const [messages, setMessages] = useState([{ role: 'assistant', content: 'Ask me anything about your uploaded pitcher data — fatigue trends, injury risk, workload, pitch-type breakdowns.' }]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const sessionRef = useRef('chat_' + Math.random().toString(36).slice(2));
  const endRef = useRef(null);
  const hasData = (data?.counts?.pitches || 0) > 0 || (data?.counts?.injuries || 0) > 0;

  const send = async () => {
    if (!input.trim() || loading) return;
    const q = input.trim();
    setMessages((m) => [...m, { role: 'user', content: q }]); setInput(''); setLoading(true);
    try {
      const res = await fetch('/api/ai/chat', { method: 'POST', headers: { 'Content-Type': 'application/json', 'x-workspace-id': wsId }, body: JSON.stringify({ sessionId: sessionRef.current, message: q }) });
      const d = await res.json();
      setMessages((m) => [...m, { role: 'assistant', content: d.reply || d.error || 'No response' }]);
    } catch (e) { setMessages((m) => [...m, { role: 'assistant', content: 'Error: ' + e.message }]); }
    setLoading(false);
    setTimeout(() => endRef.current?.scrollIntoView({ behavior: 'smooth' }), 50);
  };

  return (
    <Card className="border-primary/30">
      <CardHeader>
        <CardTitle className="flex items-center gap-2"><Bot className="h-5 w-5 text-primary" /> AI Analyst <Badge variant="secondary" className="ml-1">Claude</Badge></CardTitle>
        <CardDescription>Chat with an AI analyst grounded in your dataset (powered by Anthropic claude-opus-4-8).{!hasData && ' Load data first for grounded answers.'}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        <div className="max-h-80 overflow-y-auto space-y-3 rounded-lg border p-3 bg-muted/20">
          {messages.map((m, i) => (
            <div key={i} className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
              <div className={`max-w-[85%] rounded-lg px-3 py-2 text-sm whitespace-pre-wrap ${m.role === 'user' ? 'bg-primary text-primary-foreground' : 'bg-background border'}`}>{m.content}</div>
            </div>
          ))}
          {loading && <div className="flex justify-start"><div className="rounded-lg border bg-background px-3 py-2 text-sm"><Loader2 className="h-4 w-4 animate-spin" /></div></div>}
          <div ref={endRef} />
        </div>
        <div className="flex gap-2">
          <Textarea rows={1} value={input} onChange={(e) => setInput(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send(); } }} placeholder="e.g. Which pitch type is breaking down first and why?" className="resize-none" />
          <Button onClick={send} disabled={loading || !input.trim()}><Send className="h-4 w-4" /></Button>
        </div>
      </CardContent>
    </Card>
  );
}

/* ---------------- shared chart helpers ---------------- */
function EmptyState({ msg }) {
  return <Card><CardContent className="py-16 text-center text-muted-foreground flex flex-col items-center gap-2"><Database className="h-8 w-8 opacity-40" />{msg}</CardContent></Card>;
}
function ChartCard({ title, children }) {
  return <Card><CardHeader><CardTitle>{title}</CardTitle></CardHeader><CardContent><div className="h-64">{children}</div></CardContent></Card>;
}
function groupCount(arr, fn) {
  const m = {}; arr.forEach((x) => { const k = fn(x); m[k] = (m[k] || 0) + 1; });
  return Object.entries(m).map(([name, value]) => ({ name, value })).sort((a, b) => b.value - a.value);
}
function BarChartH({ data }) {
  return (
    <ResponsiveContainer width="100%" height="100%">
      <BarChart data={data} layout="vertical" margin={{ left: 10, right: 20 }}>
        <CartesianGrid strokeDasharray="3 3" horizontal={false} />
        <XAxis type="number" fontSize={11} /><YAxis type="category" dataKey="name" width={130} fontSize={11} />
        <RTooltip /><Bar dataKey="value" radius={[0, 4, 4, 0]}>{data.map((d, i) => <Cell key={i} fill={PIE_COLORS[i % PIE_COLORS.length]} />)}</Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}
function PieChartC({ data }) {
  return (
    <ResponsiveContainer width="100%" height="100%">
      <PieChart>
        <Pie data={data} dataKey="value" nameKey="name" cx="50%" cy="50%" outerRadius={80} label>
          {data.map((d, i) => <Cell key={i} fill={PIE_COLORS[i % PIE_COLORS.length]} />)}
        </Pie>
        <Legend /><RTooltip />
      </PieChart>
    </ResponsiveContainer>
  );
}
