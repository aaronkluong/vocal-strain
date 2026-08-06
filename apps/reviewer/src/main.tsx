import React, { useEffect, useMemo, useRef, useState } from 'react';
import ReactDOM from 'react-dom/client';
import './styles.css';

const API_BASE = import.meta.env.VITE_API_BASE ?? `${window.location.protocol}//${window.location.hostname}:8000`;
const ratings = ['strain', 'nasality', 'breath_support', 'projection', 'vocal_focus'] as const;
type Rating = typeof ratings[number];
const ratingCopy: Record<Rating, [string, string, string]> = {
  strain: ['Strain', 'Not strained', 'Highly strained'],
  nasality: ['Nasality', 'Not nasal', 'Highly nasal'],
  breath_support: ['Breath support', 'Very weak support', 'Very strong support'],
  projection: ['Perceived projection', 'Low perceived projection', 'High perceived projection'],
  vocal_focus: ['Vocal focus', 'Very diffuse', 'Very focused'],
};
const flagLabels = {
  lead_vocal_clear: 'Lead vocal clear', multiple_singers: 'Multiple singers',
  instrumental_bleed: 'Instrumental bleed', separation_artifact: 'Separation artifact',
  heavy_reverb: 'Heavy reverb', heavy_compression: 'Heavy compression',
  autotune_or_pitch_correction: 'Autotune or pitch correction',
  clipping_or_distortion: 'Clipping or distortion', background_noise: 'Background noise',
  insufficient_vocal_content: 'Insufficient vocal content', abrupt_phrase_boundary: 'Abrupt phrase boundary',
  uncertain_technique: 'Uncertain technique', duplicate_or_near_duplicate: 'Duplicate or near-duplicate',
  wrong_file: 'Wrong file', other_quality_issue: 'Other quality issue',
} as const;
type QualityFlag = keyof typeof flagLabels;
type Reviewer = { reviewer_id: number; display_name: string; experience_level?: string };
type Clip = {
  clip_id: string; original_filename: string; processed_filename?: string; duration_sec?: number;
  source_type?: string; review_id?: number | null; skipped_at?: string | null;
  reviewer_confidence?: 'low' | 'medium' | 'high'; usable_for_training?: number;
  notes?: string; [key: string]: unknown;
};
type Review = Record<Rating, number | null> & Record<QualityFlag, boolean> & {
  reviewer_confidence: 'low' | 'medium' | 'high'; usable_for_training: boolean; notes: string;
};

function blankReview(): Review {
  return {
    strain: null, nasality: null, breath_support: null, projection: null, vocal_focus: null,
    reviewer_confidence: 'medium', usable_for_training: true, notes: '',
    ...Object.fromEntries(Object.keys(flagLabels).map((key) => [key, false])) as Record<QualityFlag, boolean>,
  };
}

function reviewFromClip(clip: Clip): Review {
  if (!clip.review_id) return blankReview();
  const result = blankReview();
  ratings.forEach((key) => { result[key] = typeof clip[key] === 'number' ? clip[key] as number : null; });
  Object.keys(flagLabels).forEach((key) => { result[key as QualityFlag] = Boolean(clip[key]); });
  result.reviewer_confidence = clip.reviewer_confidence ?? 'medium';
  result.usable_for_training = Boolean(clip.usable_for_training);
  result.notes = typeof clip.notes === 'string' ? clip.notes : '';
  return result;
}

function Score({ dimension, value, onChange }: { dimension: Rating; value: number | null; onChange: (value: number) => void }) {
  const [label, low, high] = ratingCopy[dimension];
  return <div className="score-row"><div className="score-copy"><strong>{label}</strong><span>Perceived quality in this recording; not a medical assessment.</span></div>
    <div className="scale-wrap"><div className="scale-anchors"><span>{low}</span><span>{high}</span></div>
      <div className="score-buttons">{[0, 1, 2, 3, 4].map((score) => <button type="button" key={score} className={value === score ? 'selected' : ''} onClick={() => onChange(score)}>{score}</button>)}</div>
    </div></div>;
}

function App() {
  const audioRef = useRef<HTMLAudioElement>(null);
  const [reviewers, setReviewers] = useState<Reviewer[]>([]);
  const [reviewerId, setReviewerId] = useState<number | null>(null);
  const [newReviewer, setNewReviewer] = useState('');
  const [clips, setClips] = useState<Clip[]>([]);
  const [index, setIndex] = useState(0);
  const [review, setReview] = useState<Review>(blankReview());
  const [filter, setFilter] = useState('all');
  const [dirty, setDirty] = useState(false);
  const [message, setMessage] = useState('Choose or create a reviewer.');
  const [busy, setBusy] = useState(false);
  const clip = clips[index] ?? null;
  const audioUrl = useMemo(() => clip ? `${API_BASE}/clips/${clip.clip_id}/audio` : '', [clip]);
  const reviewedCount = clips.filter((item) => item.review_id).length;

  async function loadReviewers() {
    const response = await fetch(`${API_BASE}/reviewers`);
    if (!response.ok) throw new Error(await response.text());
    const data: Reviewer[] = await response.json();
    setReviewers(data);
    const saved = Number(localStorage.getItem('reviewer_id'));
    setReviewerId(data.find((item) => item.reviewer_id === saved)?.reviewer_id ?? data[0]?.reviewer_id ?? null);
  }

  async function loadClips(activeReviewer: number, preferredId?: string) {
    setBusy(true);
    try {
      const response = await fetch(`${API_BASE}/clips?reviewer_id=${activeReviewer}&status=${filter}&limit=5000`);
      if (!response.ok) throw new Error(await response.text());
      const data: Clip[] = await response.json();
      setClips(data);
      const preferred = preferredId ? data.findIndex((item) => item.clip_id === preferredId) : -1;
      const firstUnreviewed = data.findIndex((item) => !item.review_id && !item.skipped_at);
      const next = preferred >= 0 ? preferred : firstUnreviewed >= 0 ? firstUnreviewed : 0;
      setIndex(next);
      setReview(data[next] ? reviewFromClip(data[next]) : blankReview());
      setDirty(false);
      setMessage(data.length ? '' : 'No clips match this filter.');
    } catch (error) { setMessage(`Could not load clips: ${String(error)}`); }
    finally { setBusy(false); }
  }

  useEffect(() => { void loadReviewers().catch((error) => setMessage(String(error))); }, []);
  useEffect(() => {
    if (reviewerId) { localStorage.setItem('reviewer_id', String(reviewerId)); void loadClips(reviewerId); }
  }, [reviewerId, filter]);
  useEffect(() => {
    const beforeUnload = (event: BeforeUnloadEvent) => { if (dirty) event.preventDefault(); };
    window.addEventListener('beforeunload', beforeUnload);
    return () => window.removeEventListener('beforeunload', beforeUnload);
  }, [dirty]);

  function update<K extends keyof Review>(key: K, value: Review[K]) { setReview((current) => ({ ...current, [key]: value })); setDirty(true); }
  function navigate(next: number) {
    if (next < 0 || next >= clips.length) return;
    if (dirty && !window.confirm('Discard unsaved ratings for this clip?')) return;
    setIndex(next); setReview(reviewFromClip(clips[next])); setDirty(false); setMessage('');
  }
  function playPause() { const audio = audioRef.current; if (audio) void (audio.paused ? audio.play() : audio.pause()); }
  function seek(seconds: number) { if (audioRef.current) audioRef.current.currentTime = Math.max(0, audioRef.current.currentTime + seconds); }
  function replay() { if (audioRef.current) { audioRef.current.currentTime = 0; void audioRef.current.play(); } }

  async function save(continueAfter: boolean) {
    if (!clip || !reviewerId) return;
    if (ratings.some((key) => review[key] === null)) { setMessage('Complete all five ratings before saving.'); return; }
    setBusy(true);
    try {
      const response = await fetch(`${API_BASE}/clips/${clip.clip_id}/review`, { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({ reviewer_id: reviewerId, ...review }) });
      if (!response.ok) throw new Error(await response.text());
      setDirty(false);
      if (continueAfter) {
        const next = clips.find((item, itemIndex) => itemIndex > index && !item.review_id && !item.skipped_at);
        await loadClips(reviewerId, next?.clip_id);
      } else await loadClips(reviewerId, clip.clip_id);
      setMessage(continueAfter ? 'Saved. Continued to the next unreviewed clip.' : 'Review saved.');
    } catch (error) { setMessage(`Save failed: ${String(error)}`); }
    finally { setBusy(false); }
  }

  async function skip() {
    if (!clip || !reviewerId) return;
    if (dirty && !window.confirm('Discard unsaved ratings and skip this clip?')) return;
    const response = await fetch(`${API_BASE}/clips/${clip.clip_id}/skip?reviewer_id=${reviewerId}`, { method: 'POST' });
    if (!response.ok) { setMessage(`Skip failed: ${await response.text()}`); return; }
    const next = clips.find((_, itemIndex) => itemIndex > index);
    await loadClips(reviewerId, next?.clip_id); setMessage('Clip skipped.');
  }

  async function addReviewer() {
    const response = await fetch(`${API_BASE}/reviewers`, { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({ display_name: newReviewer }) });
    if (!response.ok) { setMessage(`Could not create reviewer: ${await response.text()}`); return; }
    const created: Reviewer = await response.json(); setReviewers((items) => [...items, created]); setNewReviewer(''); setReviewerId(created.reviewer_id);
  }

  useEffect(() => {
    const keys = (event: KeyboardEvent) => {
      if ((event.target as HTMLElement).matches('input, textarea, select')) return;
      if (event.key === ' ') { event.preventDefault(); playPause(); }
      else if (event.key === 'r') replay(); else if (event.key === 'j') seek(-5); else if (event.key === 'l') seek(5);
      else if (event.key === 'p') navigate(index - 1); else if (event.key === 'n') navigate(index + 1);
      else if (event.key === 's') { event.preventDefault(); void save(false); }
    };
    window.addEventListener('keydown', keys); return () => window.removeEventListener('keydown', keys);
  });

  return <main><header><div><p className="eyebrow">Dataset v2</p><h1>Expert Clip Reviewer</h1></div></header>
    <section className="reviewer-card"><label>Current reviewer<select value={reviewerId ?? ''} onChange={(event) => setReviewerId(Number(event.target.value) || null)}><option value="">Select</option>{reviewers.map((item) => <option key={item.reviewer_id} value={item.reviewer_id}>{item.display_name}</option>)}</select></label>
      <div className="add-reviewer"><label>New reviewer<input value={newReviewer} onChange={(event) => setNewReviewer(event.target.value)} /></label><button type="button" onClick={addReviewer} disabled={!newReviewer.trim()}>Create reviewer</button></div>
      <label>Filter<select value={filter} onChange={(event) => setFilter(event.target.value)}>{['all','reviewed','unreviewed','skipped','rejected','usable'].map((value) => <option key={value}>{value}</option>)}</select></label></section>
    {reviewerId && <section className="progress-card"><span><strong>{reviewedCount}</strong> reviewed in view · <strong>{clips.length}</strong> clips</span><button type="button" onClick={() => { setFilter('unreviewed'); }}>Resume next unreviewed</button></section>}
    {message && <div className="notice" role="status">{message}</div>}
    {clip && <section className="card"><div className="clip-meta"><div><p className="eyebrow">Clip {index + 1} of {clips.length}</p><h2>{clip.processed_filename || clip.original_filename}</h2><p>{clip.clip_id} · {Number(clip.duration_sec ?? 0).toFixed(1)}s</p></div><span className={clip.review_id ? 'status-pill done' : 'status-pill'}>{clip.review_id ? 'Reviewed' : clip.skipped_at ? 'Skipped' : 'Unreviewed'}</span></div>
      <audio ref={audioRef} controls src={audioUrl} className="audio" />
      <div className="playback-row"><button type="button" onClick={playPause}>Play / Pause <kbd>Space</kbd></button><button type="button" onClick={replay}>Replay <kbd>R</kbd></button><button type="button" onClick={() => seek(-5)}>−5s <kbd>J</kbd></button><button type="button" onClick={() => seek(5)}>+5s <kbd>L</kbd></button></div>
      <div className="nav-row"><button type="button" onClick={() => navigate(index - 1)} disabled={!index || busy}>← Previous <kbd>P</kbd></button><button type="button" onClick={() => navigate(index + 1)} disabled={index === clips.length - 1 || busy}>Next <kbd>N</kbd> →</button><button type="button" onClick={() => void skip()} disabled={busy}>Skip</button></div>
      {ratings.map((dimension) => <Score key={dimension} dimension={dimension} value={review[dimension]} onChange={(value) => update(dimension, value)} />)}
      <label>Reviewer confidence<select value={review.reviewer_confidence} onChange={(event) => update('reviewer_confidence', event.target.value as Review['reviewer_confidence'])}><option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option></select></label>
      <div className="flag-grid"><label className="check-row"><input type="checkbox" checked={review.usable_for_training} onChange={(event) => update('usable_for_training', event.target.checked)} />Usable for training</label>{Object.entries(flagLabels).map(([key, label]) => <label className="check-row" key={key}><input type="checkbox" checked={review[key as QualityFlag]} onChange={(event) => update(key as QualityFlag, event.target.checked)} />{label}</label>)}</div>
      <label>Optional notes<textarea value={review.notes} onChange={(event) => update('notes', event.target.value)} /></label>
      <p className="muted">Ratings describe perceived audio qualities and are not medical diagnoses. {dirty ? 'Unsaved changes.' : 'All changes saved.'}</p>
      <div className="actions"><button type="button" onClick={() => void save(false)} disabled={busy}>Save <kbd>S</kbd></button><button className="primary" type="button" onClick={() => void save(true)} disabled={busy}>Save and continue</button></div>
    </section>}
  </main>;
}

ReactDOM.createRoot(document.getElementById('root')!).render(<App />);
