import React, { useEffect, useState } from "react";
import { Building2, CheckCircle2, Handshake } from "lucide-react";
import { useSelector } from "react-redux";
import axiosInstance from "../../../../config/axiosInstance";

export function GovernmentCollaborationBadges({ items = [] }) {
  if (!items.length) return null;
  return (
    <div className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-1 border-t border-border/70 pt-3" aria-label="Government collaboration">
      {items.map((item) => (
        <span key={item.id} title={item.description || item.title}
          className="inline-flex items-center gap-2 text-xs font-medium text-success">
          <span aria-hidden="true" className="h-1.5 w-1.5 shrink-0 rounded-full bg-success" />
          Government collaborated · {item.department_name}
        </span>
      ))}
    </div>
  );
}

export default function GovernmentCollaborateButton({ post, suggestion = null, onCompleted }) {
  const user = useSelector((state) => state.auth?.user);
  const isOfficialAccount = user?.profile?.role === "official";
  const [departments, setDepartments] = useState([]);
  const [taggedDepartments, setTaggedDepartments] = useState([]);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [open, setOpen] = useState(false);
  const [notice, setNotice] = useState("");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");

  useEffect(() => {
    if (!isOfficialAccount) return undefined;
    let active = true;
    setLoading(true);
    axiosInstance.get("/api/government/dashboard/")
      .then(({ data }) => {
        if (!active) return;
        const assigned = new Set((post?.government_departments || []).map((item) => String(item.id)));
        const already = new Set((suggestion?.government_collaborations || post?.government_collaborations || [])
          .map((item) => String(item.department_id)));
        const tagged = (data.departments || []).filter((item) => assigned.has(String(item.id)));
        setTaggedDepartments(tagged);
        setDepartments(tagged.filter((item) => !already.has(String(item.id))));
      })
      .catch(() => { if (active) { setDepartments([]); setTaggedDepartments([]); } })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [isOfficialAccount, post?.id, post?.government_departments, post?.government_collaborations, suggestion?.id, suggestion?.government_collaborations]);

  const [departmentId, setDepartmentId] = useState("");
  useEffect(() => {
    if (departments.length && !departments.some((item) => String(item.id) === departmentId)) {
      setDepartmentId(String(departments[0].id));
    }
  }, [departments, departmentId]);

  if (!isOfficialAccount || loading || taggedDepartments.length === 0) return null;

  const submit = async (event) => {
    event.preventDefault();
    if (!departmentId || !title.trim() || !description.trim()) return;
    setSaving(true); setNotice("");
    try {
      const response = await axiosInstance.post("/api/government/collaborations/", {
        department: Number(departmentId),
        post: post.id,
        ...(suggestion ? { suggestion: suggestion.id } : {}),
        title: title.trim(),
        description: description.trim(),
      });
      setNotice("Collaboration recorded. The government collaboration badge is now visible on this item.");
      setOpen(false);
      setDepartments((items) => items.filter((item) => String(item.id) !== departmentId));
      setTitle(""); setDescription("");
      onCompleted?.(response.data);
    } catch (error) {
      setNotice(error.response?.data?.detail || error.response?.data?.suggestion?.[0] || "Could not record collaboration. Please refresh and try again.");
    } finally { setSaving(false); }
  };

  return (
    <div className="mt-2 space-y-2">
      <div className="flex flex-wrap gap-2">
        {taggedDepartments.map((department) => <span key={department.id} className="rounded-full bg-secondary px-3 py-1 text-xs text-text-secondary">{department.name}{department.jurisdiction ? " · " + department.jurisdiction : ""}</span>)}
      </div>
      {departments.length > 0 && !open ? (
        <button type="button" onClick={() => setOpen(true)}
          className="inline-flex items-center gap-2 rounded-full border border-primary/30 px-3 py-2 text-xs font-semibold text-primary hover:bg-primary/5">
          <Handshake className="h-4 w-4" /> Collaborate
        </button>
      ) : departments.length > 0 ? (
        <form onSubmit={submit} className="space-y-3 rounded-xl border border-border bg-surface p-4">
          <div className="flex items-center gap-2 text-sm font-semibold text-text-primary"><Building2 className="h-4 w-4"/> Department collaboration</div>
          <label className="block text-xs font-medium text-text-secondary">Your assigned department
            <select value={departmentId} onChange={(e) => setDepartmentId(e.target.value)} className="mt-1 w-full rounded-lg border border-border bg-card px-3 py-2 text-sm">
              {departments.map((item) => <option key={item.id} value={item.id}>{item.name}{item.jurisdiction ? " · " + item.jurisdiction : ""}</option>)}
            </select>
          </label>
          <label className="block text-xs font-medium text-text-secondary">Collaboration title
            <input value={title} onChange={(e) => setTitle(e.target.value)} required maxLength={200} className="mt-1 w-full rounded-lg border border-border bg-card px-3 py-2 text-sm" placeholder="What will your department contribute?"/>
          </label>
          <label className="block text-xs font-medium text-text-secondary">Plan / commitment
            <textarea value={description} onChange={(e) => setDescription(e.target.value)} required maxLength={4000} rows={3} className="mt-1 w-full rounded-lg border border-border bg-card px-3 py-2 text-sm" placeholder="Describe the department's action, resources or next steps."/>
          </label>
          {notice && <p role="status" className="text-xs text-text-secondary">{notice}</p>}
          <div className="flex gap-2">
            <button disabled={saving} className="rounded-lg bg-primary px-4 py-2 text-xs font-semibold text-white disabled:opacity-50">{saving ? "Saving…" : "Confirm collaboration"}</button>
            <button type="button" onClick={() => setOpen(false)} className="rounded-lg border border-border px-4 py-2 text-xs text-text-secondary">Cancel</button>
          </div>
        </form>
      ) : null}
      {notice && !open && <p role="status" className="mt-2 text-xs text-text-secondary"><CheckCircle2 className="mr-1 inline h-3.5 w-3.5"/>{notice}</p>}
    </div>
  );
}
