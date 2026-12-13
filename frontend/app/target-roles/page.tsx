'use client';

import { useEffect, useState } from "react";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

type TargetRole = { id: string; title: string; seniority?: string | null; location?: string | null; work_mode?: string | null };
type Requirement = { text: string; skill: string | null; importance: string };
type Match = { requirement: string; skill: string | null; importance: string; classification: string; score: number; rationale: string };
type Assessment = { id: string; overall_score: number | null; known_requirement_count: number; unknown_requirement_count: number; scoring_version: string; matches: Match[] };

async function apiJson(path: string, init?: RequestInit) {
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, { ...init, credentials: "include" });
  } catch {
    throw new Error("Cannot reach the FuturePath API. Check that Docker Compose is running.");
  }
  const data = await response.json().catch(() => null);
  if (!response.ok) throw new Error(typeof data?.detail === "string" ? data.detail : `Request failed (${response.status})`);
  return data;
}

export default function TargetRolesPage() {
  const [roles, setRoles] = useState<TargetRole[]>([]);
  const [roleId, setRoleId] = useState("");
  const [title, setTitle] = useState("");
  const [seniority, setSeniority] = useState("Mid-level");
  const [sourceText, setSourceText] = useState("");
  const [sourceLabel, setSourceLabel] = useState("");
  const [requirements, setRequirements] = useState<Requirement[]>([]);
  const [assessment, setAssessment] = useState<Assessment | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  async function loadRoles() {
    await apiJson("/auth/me");
    const data = await apiJson("/r2/target-roles");
    setRoles(data);
    if (!roleId && data.length) setRoleId(data[0].id);
  }

  useEffect(() => {
    loadRoles().catch(e => setError(e instanceof Error ? e.message : "Unable to load target roles."))
      .finally(() => setLoading(false));
  }, []);

  async function createRole(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError(""); setNotice("");
    try {
      const role = await apiJson("/r2/target-roles", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title, seniority }),
      });
      await loadRoles();
      setRoleId(role.id);
      setTitle("");
      setNotice("Target role created. Add a job description to continue.");
    } catch (e) { setError(e instanceof Error ? e.message : "Unable to create target role."); }
    finally { setBusy(false); }
  }

  async function addSource(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!roleId) { setError("Create or select a target role first."); return; }
    setBusy(true); setError(""); setNotice(""); setAssessment(null);
    try {
      const result = await apiJson(`/r2/target-roles/${roleId}/sources`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ source_text: sourceText, source_label: sourceLabel || "Pasted job description" }),
      });
      setRequirements(result.requirements ?? []);
      setNotice(`Saved job description and extracted ${result.requirement_count} requirement records. Unknown requirements remain flagged for review.`);
    } catch (e) { setError(e instanceof Error ? e.message : "Unable to process job description."); }
    finally { setBusy(false); }
  }

  async function runAssessment() {
    if (!roleId) return;
    setBusy(true); setError(""); setNotice("");
    try {
      const result = await apiJson(`/r2/target-roles/${roleId}/assessments`, { method: "POST" });
      setAssessment(result);
      setNotice("Assessment saved. The score reflects known requirements only; unknown requirements are shown separately.");
    } catch (e) { setError(e instanceof Error ? e.message : "Unable to create assessment."); }
    finally { setBusy(false); }
  }

  if (loading) return <main className="workspace-shell"><div className="workspace-loading"><div className="loading-mark">✦</div><h1>Loading target roles</h1></div></main>;

  return <main className="workspace-shell">
    <div className="workspace-container">
      <header className="workspace-nav">
        <a className="workspace-brand" href="/welcome"><span className="brand-mark"><span /></span><span>futurepath<span className="brand-ai">.ai</span></span></a>
        <div className="nav-actions"><a className="ghost-button" href="/welcome">Career workspace</a></div>
      </header>
      <section className="workspace-hero">
        <div><p className="workspace-kicker">R2 · TARGET ROLE INTELLIGENCE</p><h1>Understand your role gap.</h1><p>Compare a job description with skills you have explicitly confirmed in your career profile. Every match includes its reasoning.</p></div>
        <div className="hero-status"><span className="status-dot" /> EVIDENCE-BASED MATCHING</div>
      </section>

      {error && <section className="workspace-alert" role="alert"><strong>Could not complete this step.</strong><span>{error}</span><button onClick={() => setError("")}>Dismiss</button></section>}
      {notice && <p className="r2-notice" role="status">{notice}</p>}

      <div className="r2-layout">
        <section className="workspace-card">
          <p className="card-kicker">01 · TARGET ROLE</p>
          <h2 className="r2-card-title">Choose your direction</h2>
          {roles.length > 0 && <label className="r2-field">Existing target role
            <select value={roleId} onChange={e => { setRoleId(e.target.value); setAssessment(null); setRequirements([]); }} className="r2-control">
              {roles.map(role => <option key={role.id} value={role.id}>{role.title}</option>)}
            </select>
          </label>}
          <form onSubmit={createRole} className="r2-form">
            <label className="r2-field">New target role title
              <input className="r2-control" value={title} onChange={e => setTitle(e.target.value)} placeholder="e.g. Senior QA Automation Engineer" maxLength={200} required />
            </label>
            <label className="r2-field">Seniority
              <select className="r2-control" value={seniority} onChange={e => setSeniority(e.target.value)}>
                <option>Entry-level</option><option>Mid-level</option><option>Senior</option><option>Lead</option><option>Principal</option>
              </select>
            </label>
            <button className="save-button" type="submit" disabled={busy}>{busy ? "Working…" : "Create target role"} <span>→</span></button>
          </form>
        </section>

        <section className="workspace-card">
          <p className="card-kicker">02 · JOB DESCRIPTION</p>
          <h2 className="r2-card-title">Add the role requirements</h2>
          <form onSubmit={addSource} className="r2-form">
            <label className="r2-field">Source label (optional)
              <input className="r2-control" value={sourceLabel} onChange={e => setSourceLabel(e.target.value)} placeholder="Company / role / posting" maxLength={200} />
            </label>
            <label className="r2-field">Paste job description
              <textarea className="r2-control r2-textarea" value={sourceText} onChange={e => setSourceText(e.target.value)} placeholder={"Paste the job description here. Bullet points work best.\n\nExample:\n- Python and SQL experience required\n- AWS preferred"} maxLength={20000} required />
              <small>{sourceText.length.toLocaleString()} / 20,000 characters. Remote URLs are not fetched in this MVP.</small>
            </label>
            <button className="save-button" type="submit" disabled={busy || !roleId}>{busy ? "Extracting…" : "Extract requirements"} <span>→</span></button>
          </form>
        </section>
      </div>

      {requirements.length > 0 && <section className="workspace-card r2-results">
        <div className="card-top"><div><p className="card-kicker">03 · EXTRACTED REQUIREMENTS</p><h2 className="r2-card-title">Review what the role asks for</h2></div><span className="card-count">{requirements.length}</span></div>
        <div className="r2-requirements">{requirements.map((item, index) => <div className="r2-requirement" key={index}><div><strong>{item.skill ?? "Unmapped requirement"}</strong><p>{item.text}</p></div><span className={item.skill ? "r2-tag" : "r2-tag unknown"}>{item.importance} · {item.skill ? "mapped" : "review"}</span></div>)}</div>
        <button className="save-button" type="button" onClick={runAssessment} disabled={busy}>{busy ? "Assessing…" : "Compare with my confirmed profile"} <span>→</span></button>
        <p className="r2-footnote">Assessment requires a confirmed R1 profile. Unmapped requirements are not silently scored as missing.</p>
      </section>}

      {assessment && <section className="workspace-card r2-results">
        <div className="card-top"><div><p className="card-kicker">04 · GAP ASSESSMENT</p><h2 className="r2-card-title">Your evidence-backed match</h2></div><span className="card-count">{assessment.overall_score === null ? "—" : `${assessment.overall_score}%`}</span></div>
        <div className="r2-summary">
          <div><strong>{assessment.known_requirement_count}</strong><span>Mapped requirements</span></div>
          <div><strong>{assessment.unknown_requirement_count}</strong><span>Needs review</span></div>
          <div><strong>{assessment.scoring_version}</strong><span>Scoring rule</span></div>
        </div>
        <div className="r2-requirements">{assessment.matches.map((match, index) => <div className="r2-requirement" key={index}><div><strong>{match.skill ?? "Unmapped requirement"}</strong><p>{match.requirement}</p><small>{match.rationale}</small></div><span className={`r2-tag ${match.classification}`}>{match.classification}</span></div>)}</div>
        <p className="r2-footnote">This is a transparent comparison of confirmed profile evidence, not a hiring probability. The score excludes unknown requirements and uses the versioned rule shown above.</p>
      </section>}
    </div>
  </main>;
}
