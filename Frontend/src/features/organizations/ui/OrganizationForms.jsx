import React, { useCallback, useEffect, useMemo, useState } from "react";
import { BarChart3, FilePlus2, FileText, LockKeyhole, RefreshCw, Send } from "lucide-react";
import axiosInstance from "../../../config/axiosInstance";

const questionTypes = [
  ["short_text", "Short answer"], ["long_text", "Paragraph"], ["single_choice", "Multiple choice"],
  ["multiple_choice", "Checkboxes"], ["dropdown", "Dropdown"], ["email", "Email address"],
  ["number", "Number"], ["rating", "Rating"], ["date", "Date"], ["description", "Section / description"],
];
const inputClass = "w-full rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-text-primary outline-none focus:border-accent";
const initialQuestion = () => ({ prompt: "", help_text: "", question_type: "short_text", options_text: "", is_required: false, rating_min: 1, rating_max: 5 });

function getError(error) {
  const data = error.response?.data;
  if (data?.detail) return data.detail;
  const value = data && Object.values(data)[0];
  return Array.isArray(value) ? value[0] : value || "Something went wrong. Please try again.";
}

export default function OrganizationForms() {
  const [organization, setOrganization] = useState(null);
  const [organizations, setOrganizations] = useState([]);
  const [forms, setForms] = useState([]);
  const [availableForms, setAvailableForms] = useState([]);
  const [activeForm, setActiveForm] = useState(null);
  const [analytics, setAnalytics] = useState(null);
  const [responses, setResponses] = useState([]);
  const [answers, setAnswers] = useState({});
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [visibility, setVisibility] = useState("private");
  const [questions, setQuestions] = useState([initialQuestion()]);
  const [tab, setTab] = useState("available");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true); setError("");
    try {
      let org = null;
      try {
        const mine = await axiosInstance.get("/api/organizations/mine/");
        const memberships = mine.data.organizations || (mine.data.organization ? [mine.data.organization] : []);
        setOrganizations(memberships);
        org = memberships[0] || null;
      } catch {
        // Public visitors can browse and submit forms without an account.
      }
      setOrganization(org);
      const available = await axiosInstance.get("/api/organizations/forms/");
      setAvailableForms(available.data);
      if (org) {
        const list = await axiosInstance.get("/api/organizations/forms/", { params: { organization_id: org.id } });
        setForms(list.data);
      } else {
        setForms(available.data);
      }
    } catch (requestError) { setError(getError(requestError)); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => { load(); }, [load]);

  const switchOrganization = async (organizationId) => {
    const selected = organizations.find((item) => item.id === organizationId);
    if (!selected) return;
    setOrganization(selected);
    setError("");
    try {
      const list = await axiosInstance.get("/api/organizations/forms/", { params: { organization_id: selected.id } });
      setForms(list.data);
    } catch (requestError) { setError(getError(requestError)); }
  };

  const addQuestion = () => {
    if (questions.length >= 50) return;
    setQuestions((items) => [...items, initialQuestion()]);
  };
  const updateQuestion = (index, key, value) => setQuestions((items) => items.map((item, i) => i === index ? { ...item, [key]: value } : item));
  const removeQuestion = (index) => setQuestions((items) => items.filter((_, i) => i !== index));

  const createForm = async (event) => {
    event.preventDefault();
    const prepared = questions.map((question) => {
      const { options_text, ...rest } = question;
      return { ...rest, options: ["single_choice", "multiple_choice", "dropdown"].includes(question.question_type) ? options_text.split("\n").map((v) => v.trim()).filter(Boolean) : [] };
    });
    if (prepared.some((item) => !item.prompt.trim())) { setError("Every question and section needs a title or prompt."); return; }
    if (prepared.some((item) => ["single_choice", "multiple_choice", "dropdown"].includes(item.question_type) && item.options.length < 2)) { setError("Each choice question needs at least two options, one per line."); return; }
    setSaving(true); setError(""); setNotice("");
    try {
      const created = await axiosInstance.post("/api/organizations/forms/", {
        organization_id: organization.id, title, description, visibility, questions: prepared,
      });
      await axiosInstance.patch(`/api/organizations/forms/${created.data.id}/`, { status: "published" });
      setNotice("Form created and published.");
      setTitle(""); setDescription(""); setVisibility("private"); setQuestions([initialQuestion()]);
      setTab("manage"); await load();
    } catch (requestError) { setError(getError(requestError)); }
    finally { setSaving(false); }
  };

  const openForm = async (form) => {
    setError(""); setNotice(""); setAnalytics(null); setResponses([]); setAnswers({});
    try {
      const result = await axiosInstance.get(`/api/organizations/forms/${form.id}/`);
      setActiveForm(result.data); setTab("fill");
    } catch (requestError) { setError(getError(requestError)); }
  };

  const submitAnswers = async (event) => {
    event.preventDefault();
    if (!activeForm) return;
    setSaving(true); setError(""); setNotice("");
    try {
      await axiosInstance.post(`/api/organizations/forms/${activeForm.id}/submit/`, { answers });
      setNotice("Your response has been submitted anonymously.");
      setAnswers({});
    } catch (requestError) { setError(getError(requestError)); }
    finally { setSaving(false); }
  };

  const showAnalytics = async (form) => {
    setError(""); setActiveForm(form);
    try {
      const [summary, raw] = await Promise.all([
        axiosInstance.get(`/api/organizations/forms/${form.id}/analytics/`),
        organizations.some((item) => item.id === form.organization_id)
          ? axiosInstance.get(`/api/organizations/forms/${form.id}/responses/`)
          : Promise.resolve({ data: [] }),
      ]);
      setAnalytics(summary.data); setResponses(raw.data); setTab("analytics");
    } catch (requestError) { setError(getError(requestError)); }
  };

  const updateStatus = async (form, status) => {
    setSaving(true); setError("");
    try {
      await axiosInstance.patch(`/api/organizations/forms/${form.id}/`, { status });
      setNotice(`Form ${status}.`); await load();
    } catch (requestError) { setError(getError(requestError)); }
    finally { setSaving(false); }
  };

  const questionById = useMemo(() => new Map((activeForm?.questions || []).map((question) => [question.id, question])), [activeForm]);

  const tabs = organization
    ? [["available", "Available forms"], ["manage", "Manage forms"], ["create", "Create form"]]
    : [["available", "Available forms"]];

  return (
    <main className="min-h-full bg-background px-4 py-6 sm:px-6 lg:px-8">
      <div className="mx-auto max-w-5xl space-y-6">
        <header className="flex flex-wrap items-center justify-between gap-3">
          <div><div className="flex items-center gap-2 text-text-primary"><FileText size={22}/><h1 className="text-xl font-semibold">Organization forms</h1></div><p className="mt-1 text-sm text-text-secondary">{organization ? `${organization.display_name} · ${organization.designation}` : "Published feedback and complaint forms from verified organizations"}</p></div>
          <button type="button" onClick={load} className="inline-flex items-center gap-2 rounded-lg border border-border px-3 py-2 text-sm text-text-secondary"><RefreshCw size={14}/> Refresh</button>
        </header>
        {notice && <div role="status" className="rounded-lg border border-border bg-surface px-4 py-3 text-sm text-text-secondary">{notice}</div>}
        {error && <div role="alert" className="rounded-lg border border-error/30 bg-surface px-4 py-3 text-sm text-error">{error}</div>}
        {loading ? <p className="text-sm text-text-secondary">Loading forms…</p> : <>
          {organizations.length > 1 && <label className="block max-w-md"><span className="mb-1 block text-xs font-medium text-text-muted">Organization workspace</span><select value={organization?.id || ""} onChange={(event) => switchOrganization(event.target.value)} className={inputClass}>{organizations.map((item) => <option key={item.id} value={item.id}>{item.display_name} · {item.organization_type}</option>)}</select></label>}
        <nav className="flex flex-wrap gap-2 border-b border-border pb-3">{tabs.map(([key, label]) => <button key={key} type="button" onClick={() => { setTab(key); setError(""); setNotice(""); }} className={`rounded-lg px-3 py-2 text-sm ${tab === key ? "bg-primary text-white" : "border border-border text-text-secondary hover:bg-secondary"}`}>{label}</button>)}</nav>

          {tab === "available" && (
            <section className="space-y-3">
              {availableForms.length === 0 ? <div className="rounded-xl border border-border bg-surface p-6 text-sm text-text-secondary">No published forms are available at the moment.</div> : availableForms.map((form) => <article key={form.id} className="flex flex-col gap-3 rounded-xl border border-border bg-surface p-5 sm:flex-row sm:items-center sm:justify-between"><div><p className="text-xs text-text-muted">{form.organization_name} · {form.organization_type}</p><h2 className="mt-1 font-semibold text-text-primary">{form.title}</h2><p className="mt-1 text-sm text-text-secondary">{form.description}</p><p className="mt-2 text-xs text-text-muted">{form.questions.length} items · Anonymous submission</p></div><div className="flex shrink-0 flex-wrap gap-2"><button type="button" onClick={() => openForm(form)} className="rounded-lg bg-primary px-4 py-2 text-sm font-medium text-white">Open form</button>{form.visibility === "public" && <button type="button" onClick={() => showAnalytics(form)} className="inline-flex items-center gap-1.5 rounded-lg border border-border px-3 py-2 text-sm text-text-secondary"><BarChart3 size={14}/> Analytics</button>}</div></article>)}
            </section>
          )}

          {tab === "manage" && organization && (
            <section className="space-y-3">
              {forms.length === 0 ? <div className="rounded-xl border border-border bg-surface p-6 text-sm text-text-secondary">You have not created any forms yet.</div> : forms.map((form) => <article key={form.id} className="rounded-xl border border-border bg-surface p-5"><div className="flex flex-wrap items-start justify-between gap-3"><div><h2 className="font-semibold text-text-primary">{form.title}</h2><p className="mt-1 text-xs text-text-muted">{form.status} · {form.visibility} analytics · {form.questions.length} questions</p></div><div className="flex flex-wrap gap-2"><button type="button" onClick={() => showAnalytics(form)} className="inline-flex items-center gap-1.5 rounded-lg border border-border px-3 py-2 text-xs text-text-secondary"><BarChart3 size={14}/> Analytics</button>{form.status === "draft" && <button type="button" disabled={saving} onClick={() => updateStatus(form, "published")} className="rounded-lg bg-primary px-3 py-2 text-xs text-white">Publish</button>}{form.status === "published" && <button type="button" disabled={saving} onClick={() => updateStatus(form, "closed")} className="rounded-lg border border-border px-3 py-2 text-xs text-text-secondary">Close</button>}</div></div><p className="mt-2 text-sm text-text-secondary">{form.description}</p></article>)}
            </section>
          )}

          {tab === "create" && organization && (
            <form onSubmit={createForm} className="space-y-5 rounded-xl border border-border bg-surface p-5">
              <div><h2 className="font-semibold text-text-primary">Create a feedback form</h2><p className="mt-1 text-xs text-text-muted">Build your own questions. Respondents' ResolveNet identity and account ID are not stored with submissions.</p></div>
              <label className="block"><span className="mb-1 block text-sm font-medium text-text-secondary">Form title</span><input required maxLength={180} value={title} onChange={(event) => setTitle(event.target.value)} className={inputClass}/></label>
              <label className="block"><span className="mb-1 block text-sm font-medium text-text-secondary">Description / instructions</span><textarea maxLength={2000} rows={3} value={description} onChange={(event) => setDescription(event.target.value)} className={inputClass}/></label>
              <label className="block"><span className="mb-1 block text-sm font-medium text-text-secondary">Analytics visibility</span><select value={visibility} onChange={(event) => setVisibility(event.target.value)} className={inputClass}><option value="private">Private — only our organization can view analytics and responses</option><option value="public">Public — aggregated analytics may be visible after privacy thresholds</option></select></label>
              <div className="space-y-4"><div className="flex items-center justify-between"><h3 className="font-medium text-text-primary">Questions and sections</h3><span className="text-xs text-text-muted">{questions.length}/50</span></div>
                {questions.map((question, index) => <section key={index} className="space-y-3 rounded-lg border border-border p-4">
                  <div className="flex items-center justify-between"><p className="text-xs font-medium text-text-muted">Item {index + 1}</p><button type="button" disabled={questions.length === 1} onClick={() => removeQuestion(index)} className="text-xs text-error disabled:opacity-40">Remove</button></div>
                  <input required maxLength={300} placeholder="Question or section heading" value={question.prompt} onChange={(event) => updateQuestion(index, "prompt", event.target.value)} className={inputClass}/>
                  <textarea rows={2} maxLength={500} placeholder="Description or helper text (optional)" value={question.help_text} onChange={(event) => updateQuestion(index, "help_text", event.target.value)} className={inputClass}/>
                  <div className="grid gap-3 sm:grid-cols-2"><select value={question.question_type} onChange={(event) => updateQuestion(index, "question_type", event.target.value)} className={inputClass}>{questionTypes.map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select><label className="flex items-center gap-2 text-sm text-text-secondary"><input type="checkbox" checked={question.is_required} disabled={question.question_type === "description"} onChange={(event) => updateQuestion(index, "is_required", event.target.checked)}/> Required question</label></div>
                  {["single_choice", "multiple_choice", "dropdown"].includes(question.question_type) && <textarea required rows={3} placeholder={"One option per line\nOption 2"} value={question.options_text} onChange={(event) => updateQuestion(index, "options_text", event.target.value)} className={inputClass}/>}
                  {question.question_type === "rating" && <div className="grid grid-cols-2 gap-3"><label className="text-xs text-text-secondary">Minimum<input type="number" min="1" max="9" value={question.rating_min} onChange={(event) => updateQuestion(index, "rating_min", Number(event.target.value))} className={inputClass}/></label><label className="text-xs text-text-secondary">Maximum<input type="number" min="2" max="10" value={question.rating_max} onChange={(event) => updateQuestion(index, "rating_max", Number(event.target.value))} className={inputClass}/></label></div>}
                  {question.question_type === "email" && <p className="text-xs text-warning">Email answers can identify a respondent. Tell respondents why it is requested and keep it optional if anonymity is important.</p>}
                </section>)}
                <button type="button" disabled={questions.length >= 50} onClick={addQuestion} className="rounded-lg border border-border px-4 py-2 text-sm text-text-secondary disabled:opacity-40"><FilePlus2 size={14} className="mr-1 inline"/> Add question</button>
              </div>
              <div className="flex justify-end"><button type="submit" disabled={saving} className="rounded-lg bg-primary px-5 py-2.5 text-sm font-medium text-white disabled:opacity-50">{saving ? "Publishing…" : "Create and publish form"}</button></div>
            </form>
          )}

          {tab === "fill" && activeForm && (
            <form onSubmit={submitAnswers} className="space-y-5 rounded-xl border border-border bg-surface p-5">
              <div><p className="text-xs text-text-muted">{activeForm.organization_name}</p><h2 className="mt-1 text-lg font-semibold text-text-primary">{activeForm.title}</h2><p className="mt-2 text-sm text-text-secondary">{activeForm.description}</p><p className="mt-3 text-xs text-success">Anonymous response · Your account identity is not attached to your answers.</p></div>
              {activeForm.questions.map((question) => <section key={question.id} className="space-y-2 border-t border-border pt-4"><label className="block text-sm font-medium text-text-primary">{question.prompt}{question.is_required && <span className="text-error"> *</span>}</label>{question.help_text && <p className="text-xs text-text-muted">{question.help_text}</p>}
                {question.question_type === "description" ? null :
                ["short_text", "email", "number", "date"].includes(question.question_type) ? <input required={question.is_required} type={question.question_type === "short_text" ? "text" : question.question_type} maxLength={question.question_type === "short_text" ? 1000 : undefined} value={answers[question.id] || ""} onChange={(event) => setAnswers((current) => ({ ...current, [question.id]: event.target.value }))} className={inputClass}/> :
                question.question_type === "long_text" ? <textarea required={question.is_required} maxLength={5000} rows={4} value={answers[question.id] || ""} onChange={(event) => setAnswers((current) => ({ ...current, [question.id]: event.target.value }))} className={inputClass}/> :
                question.question_type === "dropdown" ? <select required={question.is_required} value={answers[question.id] || ""} onChange={(event) => setAnswers((current) => ({ ...current, [question.id]: event.target.value }))} className={inputClass}><option value="">Select an option</option>{question.options.map((option) => <option key={option} value={option}>{option}</option>)}</select> :
                question.question_type === "rating" ? <div className="flex flex-wrap gap-2">{Array.from({ length: question.rating_max - question.rating_min + 1 }, (_, i) => question.rating_min + i).map((value) => <button key={value} type="button" onClick={() => setAnswers((current) => ({ ...current, [question.id]: value }))} className={`h-9 w-9 rounded-md border text-sm ${answers[question.id] === value ? "border-primary bg-primary text-white" : "border-border text-text-secondary"}`}>{value}</button>)}</div> :
                <div className="space-y-2">{question.options.map((option) => <label key={option} className="flex items-center gap-2 text-sm text-text-secondary"><input required={question.is_required && question.question_type !== "multiple_choice" && !answers[question.id]} type={question.question_type === "multiple_choice" ? "checkbox" : "radio"} name={question.id} checked={question.question_type === "multiple_choice" ? (answers[question.id] || []).includes(option) : answers[question.id] === option} onChange={(event) => setAnswers((current) => ({ ...current, [question.id]: question.question_type === "multiple_choice" ? event.target.checked ? [...(current[question.id] || []), option] : (current[question.id] || []).filter((item) => item !== option) : option }))}/>{option}</label>)}</div>}
              </section>)}
              <div className="rounded-lg border border-border bg-background p-3 text-xs text-text-secondary"><LockKeyhole size={14} className="mr-1 inline"/> Do not enter your name, ID or contact details unless the organization explicitly requests them and you consent to identifying yourself.</div>
              <div className="flex justify-end gap-2"><button type="button" onClick={() => setTab("available")} className="rounded-lg border border-border px-4 py-2 text-sm text-text-secondary">Back</button><button type="submit" disabled={saving} className="rounded-lg bg-primary px-5 py-2 text-sm font-medium text-white disabled:opacity-50"><Send size={14} className="mr-1 inline"/> {saving ? "Submitting…" : "Submit anonymously"}</button></div>
            </form>
          )}

          {tab === "analytics" && activeForm && analytics && (
            <section className="space-y-4 rounded-xl border border-border bg-surface p-5">
              <div><h2 className="font-semibold text-text-primary">{activeForm.title} · Analytics</h2><p className="mt-1 text-sm text-text-secondary">{analytics.response_count} responses · {analytics.visibility || activeForm.visibility} analytics</p></div>
              {analytics.suppressed ? <p className="rounded-lg border border-border p-4 text-sm text-text-secondary">Public results are hidden until at least {analytics.minimum_responses} responses are received. Small answer groups are also suppressed to protect respondent privacy.</p> : analytics.questions.map((item) => <article key={item.question_id} className="space-y-2 border-t border-border pt-4"><h3 className="text-sm font-medium text-text-primary">{item.prompt}</h3>{item.suppressed ? <p className="text-xs text-text-muted">This distribution is hidden to protect small respondent groups.</p> : item.counts ? <div className="space-y-3">{Object.entries(item.counts).map(([label, count]) => { const maximum = Math.max(1, ...Object.values(item.counts).map(Number)); const width = Math.round((Number(count) / maximum) * 100); return <div key={label} className="space-y-1"><div className="flex items-center justify-between gap-3 text-sm"><span className="text-text-secondary">{label}</span><span className="font-medium tabular-nums text-text-primary">{count}</span></div><div className="h-2 overflow-hidden rounded-full bg-secondary"><div className="h-full rounded-full bg-primary" style={{ width: `${width}%` }}/></div></div>; })}</div> : <p className="text-sm text-text-secondary">{item.answered_count ?? 0} responses recorded. Free-text answers are not shown in public analytics.</p>}{item.average !== undefined && <p className="text-sm text-text-secondary">Average rating: {item.average ?? "No ratings"}</p>}</article>)}
              {organization && <div className="border-t border-border pt-4"><h3 className="font-medium text-text-primary">Anonymous response details</h3><p className="mt-1 text-xs text-text-muted">Visible only to verified representatives of this organization. Respondent identities are not stored.</p>{responses.length === 0 ? <p className="mt-3 text-sm text-text-secondary">No responses yet.</p> : responses.map((response, index) => <article key={index} className="mt-3 rounded-lg border border-border p-3"><p className="text-xs text-text-muted">Anonymous submission</p>{Object.entries(response.answers).map(([id, answer]) => <div key={id} className="mt-2 text-sm"><p className="text-xs text-text-muted">{questionById.get(id)?.prompt || "Answer"}</p><p className="whitespace-pre-wrap text-text-primary">{Array.isArray(answer) ? answer.join(", ") : String(answer)}</p></div>)}</article>)}</div>}
            </section>
          )}
        </>}
      </div>
    </main>
  );
}
