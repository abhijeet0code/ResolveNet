import React, { useCallback, useEffect, useMemo, useState } from "react";
import { BarChart3, ChevronUp, Copy, Eye, FileText, LockKeyhole, Pencil, Plus, RefreshCw, Send, Trash2 } from "lucide-react";
import axiosInstance from "../../../config/axiosInstance";
import OrganizationAnalyticsChart from "./OrganizationAnalyticsChart";

const questionTypes = [
  ["short_text", "Short answer"], ["name", "Name"], ["long_text", "Paragraph"], ["single_choice", "Multiple choice"],
  ["multiple_choice", "Checkboxes"], ["dropdown", "Dropdown"], ["email", "Email address"],
  ["number", "Number"], ["rating", "Rating"], ["date", "Date"],
  ["description", "Section / description"], ["bullet_list", "Bullet list"],
];
const choiceTypes = ["single_choice", "multiple_choice", "dropdown"];
const inputClass = "w-full rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-text-primary outline-none focus:border-accent";
const initialQuestion = () => ({
  prompt: "", help_text: "", question_type: "short_text", options_text: "",
  is_required: false, rating_min: 1, rating_max: 5, show_if: {},
  validation: { min_length: "", max_length: "", min_value: "", max_value: "" },
});
const initialSettings = () => ({
  title: "", description: "", department_label: "", visibility: "private", max_responses: "",
  closes_at: "", confirmation_message: "Thank you. Your response has been submitted.",
  response_retention_days: 365,
});

function getError(error) {
  const data = error.response?.data;
  if (data?.detail) return data.detail;
  const value = data && Object.values(data)[0];
  return Array.isArray(value) ? value[0] : value || "Something went wrong. Please try again.";
}

function toQuestionPayload(question) {
  const { options_text, validation, ...rest } = question;
  const rules = Object.fromEntries(Object.entries(validation || {})
    .filter(([, value]) => value !== "" && value !== null)
    .map(([key, value]) => [key, key.endsWith("_length") ? Number.parseInt(value, 10) : String(value)]));
  return {
    ...rest,
    is_required: question.question_type === "email" ? false : rest.is_required,
    options: choiceTypes.includes(question.question_type) || question.question_type === "bullet_list"
      ? options_text.split("\n").map((value) => value.trim()).filter(Boolean)
      : [],
    validation: rules,
    show_if: question.show_if || {},
  };
}

function isQuestionVisible(question, questions, answers) {
  const condition = question.show_if || {};
  if (!Object.keys(condition).length) return true;
  const parent = questions[condition.question_position];
  if (!parent) return false;
  const value = answers[parent.id];
  if (condition.operator === "not_empty") return value !== undefined && value !== "" && (!Array.isArray(value) || value.length > 0);
  if (condition.operator === "equals") return value === condition.value;
  if (condition.operator === "not_equals") return value !== condition.value;
  if (condition.operator === "contains") return Array.isArray(value) ? value.includes(condition.value) : String(value || "").includes(condition.value);
  return false;
}

function QuestionField({ question, answer, onChange, preview = false }) {
  const set = (value) => onChange?.(question.id, value);
  if (question.question_type === "description") {
    return <div className="border-t border-border pt-4"><h3 className="font-semibold text-text-primary">{question.prompt}</h3>{question.help_text && <p className="mt-1 whitespace-pre-wrap text-sm text-text-secondary">{question.help_text}</p>}</div>;
  }
  if (question.question_type === "bullet_list") {
    return <div className="border-t border-border pt-4"><h3 className="font-medium text-text-primary">{question.prompt}</h3>{question.help_text && <p className="mt-1 text-sm text-text-secondary">{question.help_text}</p>}<ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-text-secondary">{(question.options || []).map((item) => <li key={item}>{item}</li>)}</ul></div>;
  }
  const options = question.options || [];
  return (
    <section className="space-y-2 border-t border-border pt-4">
      <label className="block text-sm font-medium text-text-primary">{question.prompt}{question.is_required && <span className="text-error"> *</span>}</label>
      {question.help_text && <p className="text-xs text-text-muted">{question.help_text}</p>}
      {question.question_type === "short_text" || question.question_type === "name" || question.question_type === "email" || question.question_type === "number" || question.question_type === "date"
        ? <input disabled={preview} required={question.is_required} type={["short_text", "name"].includes(question.question_type) ? "text" : question.question_type} min={question.validation?.min_value} max={question.validation?.max_value} minLength={question.validation?.min_length || undefined} maxLength={question.validation?.max_length || (question.question_type === "name" ? 200 : question.question_type === "short_text" ? 1000 : undefined)} value={answer ?? ""} onChange={(event) => set(event.target.value)} className={inputClass}/>
        : question.question_type === "long_text"
          ? <textarea disabled={preview} required={question.is_required} minLength={question.validation?.min_length || undefined} maxLength={question.validation?.max_length || 5000} rows={4} value={answer ?? ""} onChange={(event) => set(event.target.value)} className={inputClass}/>
          : question.question_type === "dropdown"
            ? <select disabled={preview} required={question.is_required} value={answer ?? ""} onChange={(event) => set(event.target.value)} className={inputClass}><option value="">Select an option</option>{options.map((option) => <option key={option} value={option}>{option}</option>)}</select>
            : question.question_type === "rating"
              ? <div className="flex flex-wrap gap-2">{Array.from({ length: question.rating_max - question.rating_min + 1 }, (_, i) => question.rating_min + i).map((value) => <button disabled={preview} key={value} type="button" onClick={() => set(value)} className={`h-9 w-9 rounded-md border text-sm ${answer === value ? "border-primary bg-primary text-white" : "border-border text-text-secondary"}`}>{value}</button>)}</div>
              : <div className="space-y-2">{options.map((option) => <label key={option} className="flex items-center gap-2 text-sm text-text-secondary"><input disabled={preview} required={question.is_required && question.question_type !== "multiple_choice" && !answer} type={question.question_type === "multiple_choice" ? "checkbox" : "radio"} name={question.id} checked={question.question_type === "multiple_choice" ? (answer || []).includes(option) : answer === option} onChange={(event) => set(question.question_type === "multiple_choice" ? event.target.checked ? [...(answer || []), option] : (answer || []).filter((item) => item !== option) : option)}/>{option}</label>)}</div>}
      {question.question_type === "email" && <p className="text-xs text-warning">Email is optional and can identify you. Submit it only if you want the organization to contact you.</p>}
    </section>
  );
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
  const [previewAnswers, setPreviewAnswers] = useState({});
  const [settings, setSettings] = useState(initialSettings);
  const [questions, setQuestions] = useState([initialQuestion()]);
  const [editingFormId, setEditingFormId] = useState(null);
  const [editingHasResponses, setEditingHasResponses] = useState(false);
  const [preview, setPreview] = useState(false);
  const [tab, setTab] = useState("available");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  const load = useCallback(async (selectedOrganizationId = null) => {
    setLoading(true);
    setError("");
    try {
      let memberships = [];
      try {
        const mine = await axiosInstance.get("/api/organizations/mine/");
        memberships = mine.data.organizations || (mine.data.organization ? [mine.data.organization] : []);
      } catch {
        // Public visitors can browse and submit forms without an account.
      }
      setOrganizations(memberships);
      const selected = memberships.find((item) => item.id === selectedOrganizationId) || memberships[0] || null;
      setOrganization(selected);
      const available = await axiosInstance.get("/api/organizations/forms/");
      setAvailableForms(available.data);
      if (selected) {
        const list = await axiosInstance.get("/api/organizations/forms/", { params: { organization_id: selected.id } });
        setForms(list.data);
      } else {
        setForms([]);
      }
    } catch (requestError) {
      setError(getError(requestError));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const updateSettings = (key, value) => setSettings((current) => ({ ...current, [key]: value }));
  const updateQuestion = (index, key, value) => setQuestions((items) => items.map((item, i) => i === index ? { ...item, [key]: value } : item));
  const addQuestion = (type = "short_text") => {
    if (questions.length >= 50) return;
    setQuestions((items) => [...items, { ...initialQuestion(), question_type: type }]);
  };
  const removeQuestion = (index) => setQuestions((items) => {
    const next = items.filter((_, i) => i !== index);
    return next.map((item, newIndex) => {
      const parent = item.show_if?.question_position;
      if (!Number.isInteger(parent)) return item;
      if (parent === index) return { ...item, show_if: {} };
      const mappedParent = parent > index ? parent - 1 : parent;
      if (mappedParent >= newIndex) return { ...item, show_if: {} };
      return { ...item, show_if: { ...item.show_if, question_position: mappedParent } };
    });
  });
  const duplicateQuestion = (index) => {
    if (questions.length >= 50) return;
    const copy = { ...questions[index], id: undefined, show_if: {}, validation: { ...questions[index].validation } };
    setQuestions((items) => [...items.slice(0, index + 1), copy, ...items.slice(index + 1)]);
  };
  const moveQuestion = (index, direction) => {
    const target = index + direction;
    if (target < 0 || target >= questions.length) return;
    setQuestions((items) => {
      const next = [...items];
      [next[index], next[target]] = [next[target], next[index]];
      const oldToNew = new Map(items.map((_, oldIndex) => [oldIndex, oldIndex === index ? target : oldIndex === target ? index : oldIndex]));
      return next.map((item, newIndex) => {
        const oldConditionPosition = item.show_if?.question_position;
        const mappedParent = Number.isInteger(oldConditionPosition) ? oldToNew.get(oldConditionPosition) : undefined;
        if (mappedParent === undefined || mappedParent >= newIndex) return { ...item, show_if: {} };
        return { ...item, show_if: item.show_if ? { ...item.show_if, question_position: mappedParent } : {} };
      });
    });
  };

  const switchOrganization = async (organizationId) => {
    const selected = organizations.find((item) => item.id === organizationId);
    if (!selected) return;
    setOrganization(selected);
    setError("");
    try {
      const list = await axiosInstance.get("/api/organizations/forms/", { params: { organization_id: selected.id } });
      setForms(list.data);
    } catch (requestError) {
      setError(getError(requestError));
    }
  };

  const resetEditor = () => {
    setSettings(initialSettings());
    setQuestions([initialQuestion()]);
    setEditingFormId(null);
    setEditingHasResponses(false);
    setPreview(false);
  };

  const saveForm = async (event) => {
    event.preventDefault();
    const prepared = questions.map(toQuestionPayload);
    if (prepared.some((item) => !item.prompt.trim())) {
      setError("Every question and content block needs a title or prompt.");
      return;
    }
    if (prepared.some((item) => choiceTypes.includes(item.question_type) && item.options.length < 2)) {
      setError("Each multiple-choice question needs at least two options.");
      return;
    }
    if (prepared.some((item) => item.question_type === "bullet_list" && item.options.length < 1)) {
      setError("Each bullet list needs at least one item.");
      return;
    }
    const payload = {
      ...settings,
      max_responses: settings.max_responses || null,
      closes_at: settings.closes_at ? new Date(settings.closes_at).toISOString() : null,
      response_retention_days: Number(settings.response_retention_days),
    };
    setSaving(true);
    setError("");
    setNotice("");
    try {
      if (editingFormId) {
        if (!editingHasResponses) payload.questions = prepared;
        await axiosInstance.patch(`/api/organizations/forms/${editingFormId}/`, payload);
        setNotice(editingHasResponses ? "Form settings updated. Question structure remains locked because responses already exist." : "Form updated.");
      } else {
        const created = await axiosInstance.post("/api/organizations/forms/", {
          organization_id: organization.id,
          ...payload,
          questions: prepared,
        });
        setNotice("Draft saved. Preview it and publish when ready.");
        setEditingFormId(created.data.id);
      }
      setPreview(false);
      setTab("manage");
      await load(organization.id);
    } catch (requestError) {
      setError(getError(requestError));
    } finally {
      setSaving(false);
    }
  };

  const editForm = async (form) => {
    setError("");
    setNotice("");
    setSaving(true);
    try {
      const response = await axiosInstance.get(`/api/organizations/forms/${form.id}/`);
      const data = response.data;
      setEditingFormId(data.id);
      setEditingHasResponses((form.response_count || 0) > 0);
      setSettings({
        title: data.title || "",
        description: data.description || "",
        department_label: data.department_label || "",
        visibility: data.visibility || "private",
        max_responses: data.max_responses ?? "",
        closes_at: data.closes_at ? new Date(data.closes_at).toISOString().slice(0, 16) : "",
        confirmation_message: data.confirmation_message || "Thank you. Your response has been submitted.",
        response_retention_days: data.response_retention_days || 365,
      });
      setQuestions(data.questions.map((question) => ({
        ...question,
        options_text: (question.options || []).join("\n"),
        validation: { min_length: "", max_length: "", min_value: "", max_value: "", ...(question.validation || {}) },
        show_if: question.show_if || {},
      })));
      setPreview(false);
      setTab("create");
    } catch (requestError) {
      setError(getError(requestError));
    } finally {
      setSaving(false);
    }
  };

  const publishForm = async (form) => {
    setSaving(true);
    setError("");
    try {
      await axiosInstance.patch(`/api/organizations/forms/${form.id}/`, { status: "published" });
      setNotice("Form published.");
      await load(organization.id);
    } catch (requestError) {
      setError(getError(requestError));
    } finally {
      setSaving(false);
    }
  };

  const updateStatus = async (form, status) => {
    setSaving(true);
    setError("");
    try {
      await axiosInstance.patch(`/api/organizations/forms/${form.id}/`, { status });
      setNotice(`Form ${status}.`);
      await load(organization.id);
    } catch (requestError) {
      setError(getError(requestError));
    } finally {
      setSaving(false);
    }
  };

  const openForm = async (form) => {
    setError("");
    setNotice("");
    setAnalytics(null);
    setResponses([]);
    setAnswers({});
    try {
      const result = await axiosInstance.get(`/api/organizations/forms/${form.id}/`);
      setActiveForm(result.data);
      setTab("fill");
    } catch (requestError) {
      setError(getError(requestError));
    }
  };

  const submitAnswers = async (event) => {
    event.preventDefault();
    if (!activeForm) return;
    setSaving(true);
    setError("");
    setNotice("");
    try {
      const result = await axiosInstance.post(`/api/organizations/forms/${activeForm.id}/submit/`, { answers });
      setNotice(result.data.confirmation_message || "Your response has been submitted anonymously.");
      setAnswers({});
    } catch (requestError) {
      setError(getError(requestError));
    } finally {
      setSaving(false);
    }
  };

  const showAnalytics = async (form) => {
    setError("");
    setActiveForm(form);
    setAnalytics(null);
    setResponses([]);
    try {
      const [summary, raw] = await Promise.all([
        axiosInstance.get(`/api/organizations/forms/${form.id}/analytics/`),
        organizations.some((item) => item.id === form.organization_id)
          ? axiosInstance.get(`/api/organizations/forms/${form.id}/responses/`)
          : Promise.resolve({ data: [] }),
      ]);
      setAnalytics(summary.data);
      setResponses(raw.data);
      setTab("analytics");
    } catch (requestError) {
      setError(getError(requestError));
    }
  };

  const questionById = useMemo(() => new Map((activeForm?.questions || []).map((question) => [question.id, question])), [activeForm]);
  const tabs = organization
    ? [["available", "Available forms"], ["manage", "Manage forms"], ["create", editingFormId ? "Edit form" : "Create form"]]
    : [["available", "Available forms"]];

  return (
    <main className="min-h-full bg-background px-4 py-6 sm:px-6 lg:px-8">
      <div className="mx-auto max-w-5xl space-y-6">
        <header className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="flex items-center gap-2 text-text-primary"><FileText size={22}/><h1 className="text-xl font-semibold">Organization forms</h1></div>
            <p className="mt-1 text-sm text-text-secondary">{organization ? `${organization.display_name} · ${organization.designation}` : "Published feedback and complaint forms from verified organizations"}</p>
          </div>
          <button type="button" onClick={() => load(organization?.id)} className="inline-flex items-center gap-2 rounded-lg border border-border px-3 py-2 text-sm text-text-secondary"><RefreshCw size={14}/> Refresh</button>
        </header>
        {notice && <div role="status" className="rounded-lg border border-border bg-surface px-4 py-3 text-sm text-text-secondary">{notice}</div>}
        {error && <div role="alert" className="rounded-lg border border-error/30 bg-surface px-4 py-3 text-sm text-error">{error}</div>}
        {loading ? <p className="text-sm text-text-secondary">Loading forms…</p> : <>
          {organizations.length > 1 && <label className="block max-w-md"><span className="mb-1 block text-xs font-medium text-text-muted">Organization workspace</span><select value={organization?.id || ""} onChange={(event) => switchOrganization(event.target.value)} className={inputClass}>{organizations.map((item) => <option key={item.id} value={item.id}>{item.display_name} · {item.organization_type}</option>)}</select></label>}
          <nav className="flex flex-wrap gap-2 border-b border-border pb-3">{tabs.map(([key, label]) => <button key={key} type="button" onClick={() => { setTab(key); setError(""); setNotice(""); }} className={`rounded-lg px-3 py-2 text-sm ${tab === key ? "bg-primary text-white" : "border border-border text-text-secondary hover:bg-secondary"}`}>{label}</button>)}</nav>

          {tab === "available" && (
            <section className="space-y-3">
              {availableForms.length === 0 ? <div className="rounded-xl border border-border bg-surface p-6 text-sm text-text-secondary">No published forms are available at the moment.</div> : availableForms.map((form) => <article key={form.id} className="flex flex-col gap-3 rounded-xl border border-border bg-surface p-5 sm:flex-row sm:items-center sm:justify-between"><div><p className="text-xs text-text-muted">{form.organization_name}{form.department_label ? " · " + form.department_label : ""} · {form.organization_type}</p><h2 className="mt-1 font-semibold text-text-primary">{form.title}</h2><p className="mt-1 text-sm text-text-secondary">{form.description}</p><p className="mt-2 text-xs text-text-muted">{form.questions.length} items · Anonymous submission{form.closes_at ? ` · Closes ${new Date(form.closes_at).toLocaleString()}` : ""}</p></div><div className="flex shrink-0 flex-wrap gap-2"><button type="button" onClick={() => openForm(form)} className="rounded-lg bg-primary px-4 py-2 text-sm font-medium text-white">Open form</button>{form.visibility === "public" && <button type="button" onClick={() => showAnalytics(form)} className="inline-flex items-center gap-1.5 rounded-lg border border-border px-3 py-2 text-sm text-text-secondary"><BarChart3 size={14}/> Analytics</button>}</div></article>)}
            </section>
          )}

          {tab === "manage" && organization && (
            <section className="space-y-3">
              {forms.length === 0 ? <div className="rounded-xl border border-border bg-surface p-6 text-sm text-text-secondary">You have not created any forms yet.</div> : forms.map((form) => <article key={form.id} className="rounded-xl border border-border bg-surface p-5"><div className="flex flex-wrap items-start justify-between gap-3"><div><h2 className="font-semibold text-text-primary">{form.title}</h2><p className="mt-1 text-xs text-text-muted">{form.department_label ? form.department_label + " · " : ""}{form.status} · {form.visibility} analytics · {form.questions.length} items · {form.response_count || 0} responses</p></div><div className="flex flex-wrap gap-2"><button type="button" onClick={() => showAnalytics(form)} className="inline-flex items-center gap-1.5 rounded-lg border border-border px-3 py-2 text-xs text-text-secondary"><BarChart3 size={14}/> Analytics</button>{form.status !== "closed" && form.status !== "archived" && <button type="button" onClick={() => editForm(form)} className="inline-flex items-center gap-1 rounded-lg border border-border px-3 py-2 text-xs text-text-secondary"><Pencil size={13}/> Edit</button>}{form.status === "draft" && <button type="button" disabled={saving} onClick={() => publishForm(form)} className="rounded-lg bg-primary px-3 py-2 text-xs text-white">Publish</button>}{form.status === "published" && <button type="button" disabled={saving} onClick={() => updateStatus(form, "closed")} className="rounded-lg border border-border px-3 py-2 text-xs text-text-secondary">Close</button>}</div></div><p className="mt-2 text-sm text-text-secondary">{form.description}</p></article>)}
            </section>
          )}

          {tab === "create" && organization && (
            <form onSubmit={saveForm} className="space-y-5 rounded-xl border border-border bg-surface p-5">
              <div className="flex flex-wrap items-center justify-between gap-3"><div><h2 className="font-semibold text-text-primary">{editingFormId ? "Edit feedback form" : "Create a feedback form"}</h2><p className="mt-1 text-xs text-text-muted">Create a draft, preview it, then publish when ready.</p></div><button type="button" onClick={() => { setPreviewAnswers({}); setPreview((value) => !value); }} className="inline-flex items-center gap-2 rounded-lg border border-border px-3 py-2 text-sm text-text-secondary"><Eye size={15}/>{preview ? "Back to editor" : "Preview form"}</button></div>
              <label className="block"><span className="mb-1 block text-sm font-medium text-text-secondary">Form title</span><input required maxLength={180} value={settings.title} onChange={(event) => updateSettings("title", event.target.value)} className={inputClass}/></label>
              <label className="block"><span className="mb-1 block text-sm font-medium text-text-secondary">Description / instructions</span><textarea maxLength={2000} rows={3} value={settings.description} onChange={(event) => updateSettings("description", event.target.value)} className={inputClass}/></label>
              <label className="block"><span className="mb-1 block text-sm font-medium text-text-secondary">Department / branch / unit (optional)</span><input maxLength={160} placeholder="e.g. Computer Science, HR, Municipal Engineering" value={settings.department_label} onChange={(event) => updateSettings("department_label", event.target.value)} className={inputClass}/></label>
              {!preview && <>
                <div className="grid gap-4 sm:grid-cols-2">
                  <label className="block"><span className="mb-1 block text-sm font-medium text-text-secondary">Analytics visibility</span><select value={settings.visibility} onChange={(event) => updateSettings("visibility", event.target.value)} className={inputClass}><option value="private">Private — organization only</option><option value="public">Public — privacy-protected aggregate results</option></select></label>
                  <label className="block"><span className="mb-1 block text-sm font-medium text-text-secondary">Maximum responses (optional)</span><input type="number" min="1" max="1000000" value={settings.max_responses} onChange={(event) => updateSettings("max_responses", event.target.value)} placeholder="No limit" className={inputClass}/></label>
                  <label className="block"><span className="mb-1 block text-sm font-medium text-text-secondary">Close form at (optional)</span><input type="datetime-local" value={settings.closes_at} onChange={(event) => updateSettings("closes_at", event.target.value)} className={inputClass}/></label>
                  <label className="block"><span className="mb-1 block text-sm font-medium text-text-secondary">Response retention</span><select value={settings.response_retention_days} onChange={(event) => updateSettings("response_retention_days", Number(event.target.value))} className={inputClass}><option value={30}>30 days</option><option value={90}>90 days</option><option value={180}>180 days</option><option value={365}>1 year</option><option value={730}>2 years</option><option value={1825}>5 years</option><option value={3650}>10 years</option></select></label>
                </div>
                <label className="block"><span className="mb-1 block text-sm font-medium text-text-secondary">Confirmation message</span><textarea maxLength={500} rows={2} value={settings.confirmation_message} onChange={(event) => updateSettings("confirmation_message", event.target.value)} className={inputClass}/></label>
              </>}
              {preview ? (
                <div className="space-y-4 rounded-lg border border-border bg-background p-5">
                  <div><h3 className="text-lg font-semibold text-text-primary">{settings.title || "Untitled form"}</h3><p className="mt-1 whitespace-pre-wrap text-sm text-text-secondary">{settings.description}</p><p className="mt-3 text-xs text-success">Interactive preview · No response will be stored.</p></div>
                  {questions.map((question, index) => isQuestionVisible(question, questions, previewAnswers) && <QuestionField key={index} question={{ ...toQuestionPayload(question), id: "preview-" + index }} answer={previewAnswers["preview-" + index]} onChange={(id, value) => setPreviewAnswers((current) => ({ ...current, [id]: value }))}/>)}
                </div>
              ) : (
                <div className="space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-2"><div><h3 className="font-medium text-text-primary">Questions and content</h3><p className="text-xs text-text-muted">{questions.length}/50 items · drag-free ordering controls</p></div></div>
                  {editingHasResponses && <p className="rounded-lg border border-border bg-background p-3 text-xs text-text-secondary">This form already has responses. You can edit its title, description, visibility and settings, but its question structure is locked to preserve existing answers.</p>}
                  {questions.map((question, index) => <section key={index} className="space-y-3 rounded-lg border border-border p-4">
                    <div className="flex flex-wrap items-center justify-between gap-2"><p className="text-xs font-medium text-text-muted">Item {index + 1}</p><div className="flex items-center gap-1"><button type="button" disabled={editingHasResponses || index === 0} onClick={() => moveQuestion(index, -1)} aria-label="Move item up" className="rounded border border-border p-1.5 text-text-secondary disabled:opacity-30"><ChevronUp size={14}/></button><button type="button" disabled={editingHasResponses || index === questions.length - 1} onClick={() => moveQuestion(index, 1)} aria-label="Move item down" className="rounded border border-border p-1.5 text-text-secondary disabled:opacity-30"><ChevronDown size={14}/></button><button type="button" disabled={editingHasResponses || questions.length >= 50} onClick={() => duplicateQuestion(index)} className="rounded border border-border p-1.5 text-text-secondary disabled:opacity-30" aria-label="Duplicate item"><Copy size={14}/></button><button type="button" disabled={editingHasResponses || questions.length === 1} onClick={() => removeQuestion(index)} className="rounded border border-border p-1.5 text-error disabled:opacity-30" aria-label="Remove item"><Trash2 size={14}/></button></div></div>
                    <input disabled={editingHasResponses} required maxLength={300} placeholder="Question or content heading" value={question.prompt} onChange={(event) => updateQuestion(index, "prompt", event.target.value)} className={inputClass}/>
                    <textarea disabled={editingHasResponses} rows={2} maxLength={500} placeholder="Description or helper text (optional)" value={question.help_text} onChange={(event) => updateQuestion(index, "help_text", event.target.value)} className={inputClass}/>
                    <div className="grid gap-3 sm:grid-cols-2"><select disabled={editingHasResponses} value={question.question_type} onChange={(event) => updateQuestion(index, "question_type", event.target.value)} className={inputClass}>{questionTypes.map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select><label className="flex items-center gap-2 text-sm text-text-secondary"><input type="checkbox" checked={question.is_required} disabled={editingHasResponses || question.question_type === "description" || question.question_type === "bullet_list" || question.question_type === "email" || question.question_type === "name"} onChange={(event) => updateQuestion(index, "is_required", event.target.checked)}/> Required question</label></div>
                    {(choiceTypes.includes(question.question_type) || question.question_type === "bullet_list") && <label className="block"><span className="mb-1 block text-xs text-text-muted">{question.question_type === "bullet_list" ? "Bullet items (one per line)" : "Options (one per line)"}</span><textarea disabled={editingHasResponses} required rows={3} placeholder={"Option or item 1\nOption or item 2"} value={question.options_text} onChange={(event) => updateQuestion(index, "options_text", event.target.value)} className={inputClass}/></label>}
                    {question.question_type === "rating" && <div className="grid grid-cols-2 gap-3"><label className="text-xs text-text-secondary">Minimum<input disabled={editingHasResponses} type="number" min="1" max="9" value={question.rating_min} onChange={(event) => updateQuestion(index, "rating_min", Number(event.target.value))} className={inputClass}/></label><label className="text-xs text-text-secondary">Maximum<input disabled={editingHasResponses} type="number" min="2" max="10" value={question.rating_max} onChange={(event) => updateQuestion(index, "rating_max", Number(event.target.value))} className={inputClass}/></label></div>}
                    {(question.question_type === "short_text" || question.question_type === "long_text" || question.question_type === "name") && <div className="grid grid-cols-2 gap-3"><label className="text-xs text-text-secondary">Minimum characters<input disabled={editingHasResponses} type="number" min="0" max="5000" value={question.validation.min_length} onChange={(event) => updateQuestion(index, "validation", { ...question.validation, min_length: event.target.value })} className={inputClass}/></label><label className="text-xs text-text-secondary">Maximum characters<input disabled={editingHasResponses} type="number" min="1" max={question.question_type === "short_text" ? 1000 : 5000} value={question.validation.max_length} onChange={(event) => updateQuestion(index, "validation", { ...question.validation, max_length: event.target.value })} className={inputClass}/></label></div>}
                    {question.question_type === "number" && <div className="grid grid-cols-2 gap-3"><label className="text-xs text-text-secondary">Minimum value<input disabled={editingHasResponses} type="number" value={question.validation.min_value} onChange={(event) => updateQuestion(index, "validation", { ...question.validation, min_value: event.target.value })} className={inputClass}/></label><label className="text-xs text-text-secondary">Maximum value<input disabled={editingHasResponses} type="number" value={question.validation.max_value} onChange={(event) => updateQuestion(index, "validation", { ...question.validation, max_value: event.target.value })} className={inputClass}/></label></div>}
                    {index > 0 && !["description", "bullet_list"].includes(question.question_type) && <div className="grid gap-2 sm:grid-cols-3"><label className="text-xs text-text-secondary sm:col-span-1">Show when earlier answer<select disabled={editingHasResponses} value={question.show_if?.question_position ?? ""} onChange={(event) => { const position = event.target.value; updateQuestion(index, "show_if", position === "" ? {} : { question_position: Number(position), operator: "equals", value: "" }); }} className={inputClass}><option value="">Always show</option>{questions.slice(0, index).map((parent, parentIndex) => !["description", "bullet_list"].includes(parent.question_type) && <option key={parentIndex} value={parentIndex}>{parentIndex + 1}. {parent.prompt || "Untitled question"}</option>)}</select></label>{question.show_if && Object.keys(question.show_if).length > 0 && <><label className="text-xs text-text-secondary">Condition<select disabled={editingHasResponses} value={question.show_if.operator} onChange={(event) => updateQuestion(index, "show_if", { ...question.show_if, operator: event.target.value })} className={inputClass}><option value="equals">Equals</option><option value="not_equals">Does not equal</option><option value="contains">Contains</option><option value="not_empty">Has an answer</option></select></label>{question.show_if.operator !== "not_empty" && <label className="text-xs text-text-secondary">Matching value<input disabled={editingHasResponses} maxLength={160} value={question.show_if.value || ""} onChange={(event) => updateQuestion(index, "show_if", { ...question.show_if, value: event.target.value })} className={inputClass}/></label>}</>}</div>}
                    {question.question_type === "email" && <p className="text-xs text-warning">Email questions are always optional. An email address identifies the respondent, so disclose why it is requested.</p>}{question.question_type === "name" && <p className="text-xs text-warning">Name questions are always optional because a name identifies the respondent.</p>}
                  </section>)}
                  <div className="flex flex-wrap gap-2"><button type="button" disabled={editingHasResponses || questions.length >= 50} onClick={() => addQuestion()} className="rounded-lg border border-border px-3 py-2 text-sm text-text-secondary disabled:opacity-40"><Plus size={14} className="mr-1 inline"/> Add question</button><button type="button" disabled={editingHasResponses || questions.length >= 50} onClick={() => addQuestion("description")} className="rounded-lg border border-border px-3 py-2 text-sm text-text-secondary disabled:opacity-40">Add section</button><button type="button" disabled={editingHasResponses || questions.length >= 50} onClick={() => addQuestion("bullet_list")} className="rounded-lg border border-border px-3 py-2 text-sm text-text-secondary disabled:opacity-40">Add bullet list</button></div>
                </div>
              )}
              <div className="flex flex-wrap justify-end gap-2"><button type="button" onClick={() => { resetEditor(); setTab("manage"); }} className="rounded-lg border border-border px-4 py-2 text-sm text-text-secondary">Cancel</button>{!preview && <button type="submit" disabled={saving} className="rounded-lg bg-primary px-5 py-2.5 text-sm font-medium text-white disabled:opacity-50">{saving ? "Saving…" : editingFormId ? "Save changes" : "Save draft"}</button>}</div>
            </form>
          )}

          {tab === "fill" && activeForm && (
            <form onSubmit={submitAnswers} className="space-y-5 rounded-xl border border-border bg-surface p-5">
              <div><p className="text-xs text-text-muted">{activeForm.organization_name}</p><h2 className="mt-1 text-lg font-semibold text-text-primary">{activeForm.title}</h2><p className="mt-2 text-sm text-text-secondary">{activeForm.description}</p><p className="mt-3 text-xs text-success">Anonymous response · Your ResolveNet account identity is not attached to your answers.</p></div>
              {activeForm.questions.map((question) => isQuestionVisible(question, activeForm.questions, answers) && <QuestionField key={question.id} question={question} answer={answers[question.id]} onChange={(id, value) => setAnswers((current) => ({ ...current, [id]: value }))}/>)}
              <div className="rounded-lg border border-border bg-background p-3 text-xs text-text-secondary"><LockKeyhole size={14} className="mr-1 inline"/> Do not enter your name, ID or contact details unless the organization explicitly requests them and you consent to identifying yourself. Email questions are optional and identifying.</div>
              <div className="flex justify-end gap-2"><button type="button" onClick={() => setTab("available")} className="rounded-lg border border-border px-4 py-2 text-sm text-text-secondary">Back</button><button type="submit" disabled={saving} className="rounded-lg bg-primary px-5 py-2 text-sm font-medium text-white disabled:opacity-50"><Send size={14} className="mr-1 inline"/> {saving ? "Submitting…" : "Submit anonymously"}</button></div>
            </form>
          )}

          {tab === "analytics" && activeForm && analytics && (
            <section className="space-y-4 rounded-xl border border-border bg-surface p-5">
              <div><h2 className="font-semibold text-text-primary">{activeForm.title} · Analytics</h2><p className="mt-1 text-sm text-text-secondary">{analytics.response_count} responses · {analytics.visibility || activeForm.visibility} analytics</p></div>
              {analytics.suppressed ? <p className="rounded-lg border border-border p-4 text-sm text-text-secondary">Public results are hidden until at least {analytics.minimum_responses} responses are received. Small answer groups are also suppressed to protect respondent privacy.</p> : analytics.questions.map((item) => <article key={item.question_id} className="space-y-2 border-t border-border pt-4"><h3 className="text-sm font-medium text-text-primary">{item.prompt}</h3>{item.suppressed ? <p className="text-xs text-text-muted">This distribution is hidden to protect small respondent groups.</p> : item.counts ? <OrganizationAnalyticsChart item={item}/> : <p className="text-sm text-text-secondary">{item.answered_count ?? 0} responses recorded. Free-text answers are not shown in public analytics.</p>}{item.average !== undefined && <p className="text-sm text-text-secondary">Average rating: {item.average ?? "No ratings"}</p>}</article>)}
              {organizations.some((item) => item.id === activeForm.organization_id) && <div className="border-t border-border pt-4"><h3 className="font-medium text-text-primary">Anonymous response details</h3><p className="mt-1 text-xs text-text-muted">Raw answers are visible only to verified representatives of this organization. No respondent account identity or submission timestamp is exposed.</p>{responses.length === 0 ? <p className="mt-3 text-sm text-text-secondary">No responses yet.</p> : responses.map((response, index) => <article key={index} className="mt-3 rounded-lg border border-border p-3"><p className="text-xs text-text-muted">Anonymous submission</p>{Object.entries(response.answers).map(([id, answer]) => <div key={id} className="mt-2 text-sm"><p className="text-xs text-text-muted">{questionById.get(id)?.prompt || "Answer"}</p><p className="whitespace-pre-wrap text-text-primary">{Array.isArray(answer) ? answer.join(", ") : String(answer)}</p></div>)}</article>)}</div>}
            </section>
          )}
        </>}
      </div>
    </main>
  );
}
