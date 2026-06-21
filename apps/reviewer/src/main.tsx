import React, { useEffect, useMemo, useState } from 'react';
import ReactDOM from 'react-dom/client';
import './styles.css';

const API_BASE = import.meta.env.VITE_API_BASE ?? `${window.location.protocol}//${window.location.hostname}:8000`;

type Clip = {
  id: number;
  clip_filename: string;
  source_filename: string;
  start_time: number;
  end_time: number;
  duration: number;
  source_type: string;
  review_id?: number | null;
  reviewer_name?: string | null;
  strain?: number | null;
  nasality?: number | null;
  pitch_instability?: number | null;
  breath_support?: number | null;
  projection?: number | null;
  vocal_focus?: number | null;
  separation_quality?: number | null;
  usable_for_training?: number | boolean | null;
  issue_flags?: string | null;
  expert_comments?: string | null;
  reviewed_at?: string | null;
};

type Review = {
  reviewer_name: string;
  strain: number | null;
  nasality: number | null;
  pitch_instability: number | null;
  breath_support: number | null;
  projection: number | null;
  vocal_focus: number | null;
  separation_quality: number | null;
  usable_for_training: boolean;
  issue_flags: string;
  expert_comments: string;
};

const emptyReview: Review = {
  reviewer_name: localStorage.getItem('reviewer_name') ?? 'expert_1',
  strain: null,
  nasality: null,
  pitch_instability: null,
  breath_support: null,
  projection: null,
  vocal_focus: null,
  separation_quality: null,
  usable_for_training: true,
  issue_flags: '',
  expert_comments: '',
};

function reviewFromClip(clip: Clip | null): Review {
  if (!clip || !clip.review_id) return { ...emptyReview };
  return {
    reviewer_name: clip.reviewer_name ?? emptyReview.reviewer_name,
    strain: clip.strain ?? null,
    nasality: clip.nasality ?? null,
    pitch_instability: clip.pitch_instability ?? null,
    breath_support: clip.breath_support ?? null,
    projection: clip.projection ?? null,
    vocal_focus: clip.vocal_focus ?? null,
    separation_quality: clip.separation_quality ?? null,
    usable_for_training: Boolean(clip.usable_for_training ?? true),
    issue_flags: clip.issue_flags ?? '',
    expert_comments: clip.expert_comments ?? '',
  };
}

function hasReview(clip: Clip): boolean {
  return Boolean(clip.review_id);
}

const scoreLabels = [0, 1, 2, 3, 4];

type ScoreRowProps = {
  label: string;
  description: string;
  lowLabel: string;
  highLabel: string;
  value: number | null;
  onChange: (value: number) => void;
};

function ScoreRow({ label, description, lowLabel, highLabel, value, onChange }: ScoreRowProps) {
  return (
    <div className="score-row">
      <div className="score-copy">
        <strong>{label}</strong>
        <span>{description}</span>
      </div>
      <div className="scale-wrap" aria-label={`${label} 0 to 4 rating`}>
        <div className="scale-anchors">
          <span>{lowLabel}</span>
          <span>{highLabel}</span>
        </div>
        <div className="score-buttons">
          {scoreLabels.map((score) => (
            <button
              key={score}
              className={value === score ? 'selected' : ''}
              type="button"
              onClick={() => onChange(score)}
            >
              {score}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}

function App() {
  const [clips, setClips] = useState<Clip[]>([]);
  const [currentIndex, setCurrentIndex] = useState(0);
  const [review, setReview] = useState<Review>(emptyReview);
  const [message, setMessage] = useState('Loading clips...');
  const [loading, setLoading] = useState(false);

  const clip = clips[currentIndex] ?? null;
  const reviewedCount = clips.filter(hasReview).length;
  const unreviewedCount = clips.length - reviewedCount;

  const audioUrl = useMemo(() => {
    if (!clip) return '';
    return `${API_BASE}/clips/${clip.id}/audio?cacheBust=${clip.reviewed_at ?? 'new'}`;
  }, [clip]);

  async function loadClips(preferredClipId?: number) {
    setLoading(true);
    try {
      const res = await fetch(`${API_BASE}/clips?limit=5000`);
      if (!res.ok) throw new Error(await res.text());
      const data: Clip[] = await res.json();
      setClips(data);

      if (data.length === 0) {
        setCurrentIndex(0);
        setReview({ ...emptyReview });
        setMessage('No clips found yet. Generate clips first, then refresh this page.');
        return;
      }

      const preferredIndex = preferredClipId ? data.findIndex((c) => c.id === preferredClipId) : -1;
      const firstUnreviewedIndex = data.findIndex((c) => !hasReview(c));
      const nextIndex = preferredIndex >= 0 ? preferredIndex : firstUnreviewedIndex >= 0 ? firstUnreviewedIndex : 0;

      setCurrentIndex(nextIndex);
      setReview(reviewFromClip(data[nextIndex]));
      setMessage(firstUnreviewedIndex >= 0 ? '' : 'All clips have reviews. You can still go back and edit any clip.');
    } catch (err) {
      setMessage(`Could not load clips. Is the backend running? ${String(err)}`);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadClips();
  }, []);

  function goToIndex(nextIndex: number) {
    if (nextIndex < 0 || nextIndex >= clips.length) return;
    setCurrentIndex(nextIndex);
    setReview(reviewFromClip(clips[nextIndex]));
    setMessage('');
  }

  function goToFirstUnreviewed() {
    const nextIndex = clips.findIndex((c) => !hasReview(c));
    if (nextIndex >= 0) goToIndex(nextIndex);
    else setMessage('No unreviewed clips left.');
  }

  function skipClip() {
    if (currentIndex < clips.length - 1) {
      goToIndex(currentIndex + 1);
      setMessage('Skipped without saving.');
    } else {
      setMessage('You are on the last clip. Use Back or Resume first unreviewed.');
    }
  }

  function update<K extends keyof Review>(key: K, value: Review[K]) {
    if (key === 'reviewer_name' && typeof value === 'string') {
      localStorage.setItem('reviewer_name', value);
    }
    setReview((prev) => ({ ...prev, [key]: value }));
  }

  async function saveReview() {
    if (!clip) return;
    setLoading(true);
    try {
      const res = await fetch(`${API_BASE}/clips/${clip.id}/review`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(review),
      });
      if (!res.ok) throw new Error(await res.text());

      const nextUnreviewedAfterCurrent = clips.find((c, idx) => idx > currentIndex && !hasReview(c));
      setMessage('Saved. Moving to the next unreviewed clip.');
      await loadClips(nextUnreviewedAfterCurrent?.id);
    } catch (err) {
      setMessage(`Could not save review: ${String(err)}`);
    } finally {
      setLoading(false);
    }
  }

  async function exportCsv() {
    try {
      const res = await fetch(`${API_BASE}/exports/csv`, { method: 'POST' });
      if (!res.ok) throw new Error(await res.text());
      const data = await res.json();
      setMessage(`Exported CSV to ${data.path}`);
    } catch (err) {
      setMessage(`Could not export CSV: ${String(err)}`);
    }
  }

  return (
    <main>
      <header>
        <div>
          <p className="eyebrow">Vocal Dataset Builder</p>
          <h1>Expert Clip Reviewer</h1>
        </div>
        <button type="button" onClick={exportCsv}>Export CSV</button>
      </header>

      <section className="progress-card">
        <div>
          <strong>{reviewedCount}</strong> reviewed / <strong>{clips.length}</strong> total
          <span className="muted"> · {unreviewedCount} remaining</span>
        </div>
        <button type="button" onClick={goToFirstUnreviewed} disabled={loading || clips.length === 0}>
          Resume first unreviewed
        </button>
      </section>

      {message && <div className="notice">{message}</div>}

      {clip && (
        <section className="card">
          <div className="clip-meta">
            <div>
              <p className="eyebrow">Clip {currentIndex + 1} of {clips.length} · ID #{clip.id}</p>
              <h2>{clip.clip_filename}</h2>
              <p>{clip.source_filename} · {clip.source_type} · {clip.duration.toFixed(1)}s</p>
              <p>{clip.start_time.toFixed(2)}s → {clip.end_time.toFixed(2)}s</p>
            </div>
            <div className={hasReview(clip) ? 'status-pill done' : 'status-pill'}>
              {hasReview(clip) ? 'Reviewed' : 'Unreviewed'}
            </div>
          </div>

          <audio controls src={audioUrl} className="audio" />

          <div className="nav-row">
            <button type="button" onClick={() => goToIndex(currentIndex - 1)} disabled={currentIndex === 0 || loading}>
              ← Back
            </button>
            <button type="button" onClick={skipClip} disabled={loading}>
              Skip / Next →
            </button>
          </div>

          <div className="reviewer-name">
            <label>
              Reviewer name
              <input
                value={review.reviewer_name}
                onChange={(e) => update('reviewer_name', e.target.value)}
              />
            </label>
          </div>

          <ScoreRow
            label="Strain"
            description="Vocal tension, pressed phonation, harshness, or visible effort."
            lowLabel="Not strained"
            highLabel="Very strained"
            value={review.strain}
            onChange={(v) => update('strain', v)}
          />
          <ScoreRow
            label="Nasality"
            description="How nasal or mask-focused the tone sounds."
            lowLabel="Not nasal"
            highLabel="Very nasal"
            value={review.nasality}
            onChange={(v) => update('nasality', v)}
          />
          <ScoreRow
            label="Pitch Instability"
            description="Wobble, cracking, pitch drift, or uncontrolled intonation."
            lowLabel="Stable pitch"
            highLabel="Very unstable"
            value={review.pitch_instability}
            onChange={(v) => update('pitch_instability', v)}
          />
          <ScoreRow
            label="Breath Support"
            description="Steadiness and support of airflow. Higher means better support."
            lowLabel="Weak support"
            highLabel="Strong support"
            value={review.breath_support}
            onChange={(v) => update('breath_support', v)}
          />
          <ScoreRow
            label="Projection"
            description="How strongly the voice carries or projects without sounding swallowed."
            lowLabel="Low projection"
            highLabel="Strong projection"
            value={review.projection}
            onChange={(v) => update('projection', v)}
          />
          <ScoreRow
            label="Vocal Focus"
            description="How centered, clear, and focused the tone sounds."
            lowLabel="Unfocused"
            highLabel="Very focused"
            value={review.vocal_focus}
            onChange={(v) => update('vocal_focus', v)}
          />
          <ScoreRow
            label="Separation Quality"
            description="Cleanliness of the vocal/audio clip. Higher means cleaner and easier to judge."
            lowLabel="Unusable"
            highLabel="Very clean"
            value={review.separation_quality}
            onChange={(v) => update('separation_quality', v)}
          />

          <label className="check-row">
            <input
              type="checkbox"
              checked={review.usable_for_training}
              onChange={(e) => update('usable_for_training', e.target.checked)}
            />
            Usable for training
          </label>

          <label>
            Issue flags
            <input
              placeholder="e.g. bleed, harmony, bad separation, noisy, too short"
              value={review.issue_flags}
              onChange={(e) => update('issue_flags', e.target.value)}
            />
          </label>

          <label>
            Expert comments
            <textarea
              placeholder="Small notes about the voice, clip, or label uncertainty..."
              value={review.expert_comments}
              onChange={(e) => update('expert_comments', e.target.value)}
            />
          </label>

          <div className="actions">
            <button type="button" onClick={() => goToIndex(currentIndex - 1)} disabled={currentIndex === 0 || loading}>
              ← Back
            </button>
            <button type="button" onClick={skipClip} disabled={loading}>Skip without saving</button>
            <button type="button" onClick={saveReview} disabled={loading} className="primary">
              Save & Next Unreviewed
            </button>
          </div>
        </section>
      )}
    </main>
  );
}

ReactDOM.createRoot(document.getElementById('root')!).render(<App />);
