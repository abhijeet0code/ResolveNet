import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useSelector } from "react-redux";
import { Building2, CheckCircle2, Clock3, ExternalLink, FileText, RefreshCw, ShieldCheck, XCircle } from "lucide-react";
import axiosInstance from "../../../config/axiosInstance";

const types = [
  { value: "college", label: "College" },
  { value: "university", label: "University" },
  { value: "industry", label: "Industry" },
];

const evidenceFields = {
  college: [
    { key: "affiliating_university", label: "Affiliating university", placeholder: "Name of affiliating university" },
    { key: "affiliation_number", label: "Affiliation number", placeholder: "Current affiliation reference" },
  ],
  university: [
    { key: "recognition_authority", label: "Recognition authority", placeholder: "UGC / State Act / other statutory authority" },
    { key: "recognition_reference", label: "Recognition / establishment reference", placeholder: "Recognition order or Act reference" },
  ],
  industry: [
    { key: "business_identifier_type", label: "Business registration identifier type", select: ["CIN", "LLPIN", "GSTIN", "OTHER_REGISTERED_ID"] },
    { key: "business_identifier", label: "Registration identifier", placeholder: "Enter the exact registered identifier" },
  ],
};

const initialForm = {
  organization_type: "college",
  legal_name: "",
  display_name: "",
  registration_number: "",
  official_website: "",
  official_email: "",
  contact_phone: "",
  representative_name: "",
  representative_designation: "",
  address: "",
  city: "",
  state: "",
  country: "India",
};

const inputClass = "w-full rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-text-primary outline-none focus:border-accent";
const labelClass = "mb-1.5 block text-sm font-medium text-text-secondary";

function messageFrom(error) {
  const data = error.response?.data;
  if (data?.detail) return data.detail;
  if (data && typeof data === "object") {
    const first = Object.values(data)[0];
    if (Array.isArray(first)) return first[0];
    if (typeof first === "string") return first;
  }
  return "The request could not be completed. Please try again.";
}

function Field({ label, children }) {
  return <label className="block"><span className={labelClass}>{label}</span>{children}</label>;
}

const registryLinks = {
  college: [
    ["UGC college directory", "https://www.ugc.gov.in/universitydetails/"],
    ["AICTE official portal", "https://www.aicte-india.org/"],
  ],
  university: [
    ["UGC university directory", "https://www.ugc.gov.in/universitydetails/"],
    ["UGC fake / non-compliant HEI list", "https://www.ugc.gov.in/universitydetails/HEIs_Violating_Regulations?tab=fakeuni"],
  ],
  industry: [
    ["MCA company and LLP master data", "https://www.mcacdm.nic.in/company-master-details.php"],
    ["GST taxpayer search", "https://services.gst.gov.in/services/quicklinks/searchtxp"],
  ],
};

export default function OrganizationVerification() {
  const user = useSelector((state) => state.auth.user);
  const [sessionUser, setSessionUser] = useState(null);
  const [authResolved, setAuthResolved] = useState(false);
  const effectiveUser = sessionUser || user;
  const isAdmin = Boolean(effectiveUser?.can_review_government_requests);
  const canApply = ["citizen", "government_official", "working_professional", "private_sector"].includes(effectiveUser?.profile?.occupation);
  const hasAccess = isAdmin || canApply;
  const formRef = useRef(null);
  const [form, setForm] = useState(initialForm);
  const [evidence, setEvidence] = useState({});
  const [registrationDocument, setRegistrationDocument] = useState(null);
  const [authorityDocument, setAuthorityDocument] = useState(null);
  const [application, setApplication] = useState(null);
  const [requests, setRequests] = useState([]);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [busyId, setBusyId] = useState("");
  const [reviewNotes, setReviewNotes] = useState({});

  // Resolve reviewer permissions from the authenticated API immediately. Redux can
  // hydrate after this screen mounts; relying on its first render hid the admin queue.
  useEffect(() => {
    let active = true;
    if (typeof user?.can_review_government_requests === "boolean") {
      setSessionUser(user);
      setAuthResolved(true);
      return () => { active = false; };
    }
    axiosInstance.get("/api/auth/me/")
      .then(({ data }) => { if (active) setSessionUser(data); })
      .catch(() => { if (active) setSessionUser(user || null); })
      .finally(() => { if (active) setAuthResolved(true); });
    return () => { active = false; };
  }, [user?.id, user?.can_review_government_requests]);

  const load = useCallback(async (silent = false) => {
    if (!authResolved) return;
    if (!silent) setLoading(true);
    setError("");
    if (authResolved && !hasAccess) {
      setLoading(false);
      return;
    }
    try {
      if (isAdmin) {
        // Review only pending applications on entry. Loading every historical
        // request also generated two remote signed URLs per row and delayed the UI.
        const response = await axiosInstance.get("/api/organizations/admin/verification-requests/?status=pending");
        setRequests(Array.isArray(response.data) ? response.data : []);
      } else {
        const response = await axiosInstance.get("/api/organizations/my-application/");
        setApplication(response.data);
        if (response.data.latest_application) {
          setForm((current) => ({ ...current, ...response.data.latest_application }));
          setEvidence(response.data.latest_application.verification_data || {});
        }
      }
    } catch (requestError) {
      setError(messageFrom(requestError));
    } finally {
      setLoading(false);
    }
  }, [authResolved, hasAccess, isAdmin]);

  useEffect(() => {
    if (!authResolved) return undefined;
    load();
    if (!isAdmin) return undefined;
    const timer = window.setInterval(() => {
      if (document.visibilityState === "visible") load(true);
    }, 10000);
    const onFocus = () => load(true);
    window.addEventListener("focus", onFocus);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener("focus", onFocus);
    };
  }, [load, authResolved, isAdmin]);

  const requiredEvidence = useMemo(() => evidenceFields[form.organization_type] || [], [form.organization_type]);

  const updateField = (event) => setForm((current) => ({ ...current, [event.target.name]: event.target.value }));

  const submit = async (event) => {
    event.preventDefault();
    if (!registrationDocument || !authorityDocument) {
      setError("Upload both the organization registration/recognition document and proof that you are authorized to represent it.");
      return;
    }
    const data = new FormData();
    Object.entries(form).forEach(([key, value]) => data.append(key, value));
    data.append("verification_data", JSON.stringify(evidence));
    data.append("registration_document", registrationDocument);
    data.append("authority_document", authorityDocument);
    setSubmitting(true);
    setError("");
    setNotice("");
    try {
      const submitted = await axiosInstance.post("/api/organizations/apply/", data);
      setNotice(`Application attempt ${submitted.data.attempt_number}/5 submitted. You may submit a corrected application while attempts remain.`);

      // Reset immediately after the server confirms success. The saved
      // application remains in history even if the status refresh later fails.
      setForm(initialForm);
      setEvidence({});
      setRegistrationDocument(null);
      setAuthorityDocument(null);
      formRef.current?.reset();

      const latest = await axiosInstance.get("/api/organizations/my-application/");
      setApplication(latest.data);
    } catch (requestError) {
      setError(messageFrom(requestError));
    } finally {
      setSubmitting(false);
    }
  };

  const decide = async (id, decision) => {
    setBusyId(id);
    setError("");
    setNotice("");
    try {
      const { data } = await axiosInstance.post(`/api/organizations/admin/verification-requests/${id}/${decision}/`, {
        review_note: reviewNotes[id]?.trim() || (decision === "approve"
          ? "Identity, registration evidence and representative authority reviewed."
          : "The submitted organization identity or representative authority could not be verified."),
      });
      // Apply the server-confirmed status immediately. Do not wait for another
      // queue request (which may need remote document URL signing) to update the UI.
      setRequests((current) => current.filter((item) => item.id !== id));
      setReviewNotes((current) => {
        const next = { ...current };
        delete next[id];
        return next;
      });
      setNotice(`Application ${data.status === "approved" ? "approved" : "rejected"} successfully.`);
    } catch (requestError) {
      setError(messageFrom(requestError));
      // Reconcile after an error in case the server committed but the response was lost.
      load(true);
    } finally {
      setBusyId("");
    }
  };

  if (!hasAccess) {
    return (
      <main className="min-h-full bg-background px-4 py-6 sm:px-6 lg:px-8">
        <div className="mx-auto max-w-3xl rounded-xl border border-border bg-surface p-6">
          <h1 className="text-lg font-semibold text-text-primary">Organization verification unavailable</h1>
          <p className="mt-2 text-sm text-text-secondary">This feature is available to working professionals, government officials and private-sector employees. Your account type does not currently have access.</p>
        </div>
      </main>
    );
  }

  return (
    <main className="min-h-full bg-background px-4 py-6 sm:px-6 lg:px-8">
      <div className="mx-auto max-w-5xl space-y-6">
        <header>
          <div className="flex items-center gap-2 text-text-primary"><Building2 size={22}/><h1 className="text-xl font-semibold">{isAdmin ? "Organization verification review" : "Organization verification"}</h1></div>
          <p className="mt-1 text-sm text-text-secondary">{isAdmin ? "Review organization identity, official registration and representative authority before approval." : "Apply on behalf of a government department, college, university or industry. Submitting an application does not grant organization privileges."}</p>
        </header>

        {notice && <div role="status" className="rounded-lg border border-border bg-surface px-4 py-3 text-sm text-text-secondary">{notice}</div>}
        {error && <div role="alert" className="rounded-lg border border-error/30 bg-surface px-4 py-3 text-sm text-error">{error}</div>}

        {!authResolved || loading ? <p className="text-sm text-text-secondary">Loading verification information…</p> : isAdmin ? (
          <section className="space-y-4">
            <div className="flex items-center justify-between"><h2 className="font-semibold text-text-primary">Pending verification requests ({requests.length})</h2><button type="button" onClick={load} className="inline-flex items-center gap-2 rounded-lg border border-border px-3 py-2 text-sm text-text-secondary"><RefreshCw size={14}/> Refresh</button></div>
            {requests.length === 0 ? <div className="rounded-xl border border-border bg-surface p-6 text-sm text-text-secondary">There are no organization applications.</div> : requests.map((item) => (
              <article key={item.id} className="space-y-4 rounded-xl border border-border bg-surface p-5">
                <div className="flex flex-wrap items-start justify-between gap-3"><div><p className="text-xs uppercase tracking-wide text-text-muted">{item.organization_type}</p><h3 className="mt-1 text-base font-semibold text-text-primary">{item.display_name}</h3><p className="text-sm text-text-secondary">{item.legal_name}</p></div><span className="inline-flex items-center gap-1.5 rounded-full border border-border px-2.5 py-1 text-xs capitalize text-text-secondary"><Clock3 size={13}/> Attempt {item.attempt_number}/5 · {item.status}</span></div>
                {item.review_note && <p className="rounded-lg border border-border bg-background p-3 text-xs text-text-secondary">Reviewer note: {item.review_note}{item.reviewed_by ? ` · Reviewed by ${item.reviewed_by}` : ""}</p>}
                <dl className="grid gap-3 text-sm sm:grid-cols-2 lg:grid-cols-3">
                  {[
                    ["Applicant account", item.applicant_email], ["Representative", item.representative_name],
                    ["Designation", item.representative_designation], ["Official email", item.official_email],
                    ["Phone", item.contact_phone], ["Registration number", item.registration_number || "Not supplied"],
                    ["Website", item.official_website || "Not supplied"], ["Address", item.address],
                    ["City / State", `${item.city}, ${item.state}`], ["Country", item.country],
                  ].map(([label, value]) => <div key={label}><dt className="text-xs text-text-muted">{label}</dt><dd className="mt-0.5 break-words text-text-primary">{value}</dd></div>)}
                </dl>
                <div className="rounded-lg border border-border p-3"><h4 className="text-sm font-medium text-text-primary">Verification evidence</h4><pre className="mt-2 whitespace-pre-wrap break-words text-xs text-text-secondary">{JSON.stringify(item.verification_data, null, 2)}</pre></div>
                <div className="rounded-lg border border-border bg-background p-3">
                  <h4 className="text-sm font-medium text-text-primary">Official registry cross-checks</h4>
                  <p className="mt-1 text-xs leading-5 text-text-secondary">Open the relevant government registry and compare the exact registered name, identifier, status, address and authorization scope. These are manual reference links, not an automated verification result.</p>
                  <div className="mt-2 flex flex-wrap gap-x-4 gap-y-2 text-sm">
                    {(registryLinks[item.organization_type] || []).map(([label, url]) => <a key={url} href={url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-primary underline underline-offset-4">{label}<ExternalLink size={12}/></a>)}
                  </div>
                </div>
                <div className="flex flex-wrap gap-3 text-sm">
                  {item.documents?.registration_document && <a href={item.documents.registration_document} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1.5 text-primary underline underline-offset-4"><FileText size={14}/> Registration / recognition document <ExternalLink size={13}/></a>}
                  {item.documents?.authority_document && <a href={item.documents.authority_document} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1.5 text-primary underline underline-offset-4"><FileText size={14}/> Representative authority <ExternalLink size={13}/></a>}
                  {(!item.documents?.registration_document || !item.documents?.authority_document) && <span className="text-xs text-error">One or more private document links could not be generated. Do not approve until documents have been inspected.</span>}
                </div>
                {item.status === "pending" && <div className="space-y-2 border-t border-border pt-3">
                  <textarea rows={3} maxLength={500} value={reviewNotes[item.id] || ""} onChange={(event) => setReviewNotes((current) => ({ ...current, [item.id]: event.target.value }))} placeholder="Reviewer note or required corrections…" className={inputClass}/>
                  <div className="flex flex-wrap justify-end gap-2">
                  <button type="button" disabled={busyId === item.id} onClick={() => decide(item.id, "reject")} className="inline-flex items-center gap-1.5 rounded-lg border border-border px-4 py-2 text-sm text-text-secondary disabled:opacity-50"><XCircle size={15}/> Reject</button>
                  <button type="button" disabled={busyId === item.id || !item.documents?.registration_document || !item.documents?.authority_document} onClick={() => decide(item.id, "approve")} className="inline-flex items-center gap-1.5 rounded-lg bg-primary px-4 py-2 text-sm font-medium text-white disabled:opacity-50"><CheckCircle2 size={15}/> Approve organization</button>
                  </div>
                </div>}
              </article>
            ))}
          </section>
        ) : application?.verified || application?.attempts_remaining === 0 ? (
          <section className="rounded-xl border border-border bg-surface p-6">
            <div className="flex items-center gap-2 text-text-primary"><ShieldCheck size={18}/><h2 className="font-semibold">Organization verification approved</h2></div>
            <p className="mt-2 text-sm text-text-secondary">This account already represents a verified organization. New verification submissions are disabled.</p>
          </section>
        ) : (
          <>
          {application?.history?.length > 0 && <section className="rounded-xl border border-border bg-surface p-5 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2"><h2 className="font-semibold text-text-primary">Submission history</h2><span className="text-xs text-text-secondary">{application.attempt_count}/5 attempts used · {application.attempts_remaining} remaining</span></div>
            {application.history.map((item, index) => <div key={item.id} className="flex flex-wrap items-start justify-between gap-2 border-t border-border pt-3 text-sm"><div><p className="font-medium text-text-primary">Attempt {application.attempt_count - index}: {item.display_name || "Organization application"}</p><p className="text-xs text-text-muted">{new Date(item.created_at).toLocaleString()} · {item.status}</p>{item.review_note && <p className="mt-1 text-xs text-text-secondary">Reviewer note: {item.review_note}</p>}</div><span className="text-xs capitalize text-text-secondary">{item.status}</span></div>)}
            <p className="text-xs text-text-muted">You can submit a corrected application even if an earlier attempt is still awaiting review. Once verified, further submissions are disabled.</p>
          </section>}
          <form ref={formRef} onSubmit={submit} className="space-y-6 rounded-xl border border-border bg-surface p-5 sm:p-6">
            <section className="space-y-4">
              <h2 className="font-semibold text-text-primary">Organization details</h2>
              <Field label="Organization type"><select name="organization_type" value={form.organization_type} onChange={(event) => { updateField(event); setEvidence(event.target.value === "industry" ? { business_identifier_type: "CIN" } : {}); }} className={inputClass}>{types.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}</select></Field>
              <div className="grid gap-4 sm:grid-cols-2">
                <Field label="Registered legal name"><input required name="legal_name" maxLength={200} value={form.legal_name} onChange={updateField} className={inputClass}/></Field>
                <Field label="Public organization name"><input required name="display_name" maxLength={200} value={form.display_name} onChange={updateField} className={inputClass}/></Field>
                <Field label="Registration number (if applicable)"><input name="registration_number" maxLength={100} value={form.registration_number} onChange={updateField} className={inputClass}/></Field>
                <Field label="Official website (HTTPS)"><input type="url" name="official_website" value={form.official_website} onChange={updateField} placeholder="https://example.org" className={inputClass}/></Field>
                <Field label="Official organization email"><input required type="email" name="official_email" value={form.official_email} onChange={updateField} className={inputClass}/></Field>
                <Field label="Official contact phone"><input required type="tel" name="contact_phone" value={form.contact_phone} onChange={updateField} className={inputClass}/></Field>
                <Field label="Authorized representative name"><input required name="representative_name" value={form.representative_name} onChange={updateField} className={inputClass}/></Field>
                <Field label="Representative designation"><input required name="representative_designation" value={form.representative_designation} onChange={updateField} className={inputClass}/></Field>
                <Field label="Street / postal address"><input required name="address" value={form.address} onChange={updateField} className={inputClass}/></Field>
                <Field label="City / district"><input required name="city" value={form.city} onChange={updateField} className={inputClass}/></Field>
                <Field label="State / province"><input required name="state" value={form.state} onChange={updateField} className={inputClass}/></Field>
                <Field label="Country"><input required name="country" value={form.country} onChange={updateField} className={inputClass}/></Field>
              </div>
            </section>

            <section className="space-y-4 border-t border-border pt-5">
              <div><h2 className="font-semibold text-text-primary">Type-specific verification</h2><p className="mt-1 text-xs text-text-muted">Provide the identifiers that allow the review team to cross-check your organization with its registering or recognizing authority.</p></div>
              <div className="grid gap-4 sm:grid-cols-2">
                {requiredEvidence.map((item) => <Field key={item.key} label={item.label}>{item.select ? <select required value={evidence[item.key] || item.select[0]} onChange={(event) => setEvidence((current) => ({ ...current, [item.key]: event.target.value }))} className={inputClass}>{item.select.map((value) => <option key={value} value={value}>{value.replaceAll("_", " ")}</option>)}</select> : <input required maxLength={180} value={evidence[item.key] || ""} onChange={(event) => setEvidence((current) => ({ ...current, [item.key]: event.target.value }))} placeholder={item.placeholder} className={inputClass}/>}</Field>)}
              </div>
            </section>

            <section className="space-y-4 border-t border-border pt-5">
              <div><h2 className="font-semibold text-text-primary">Supporting documents</h2><p className="mt-1 text-xs text-text-muted">PDF, JPG or PNG only; maximum 5 MB per file. Documents are stored privately and exposed to designated reviewers through short-lived links.</p></div>
              <Field label="Registration / recognition / government authorization document"><input required type="file" accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png" onChange={(event) => setRegistrationDocument(event.target.files?.[0] || null)} className="w-full text-sm text-text-secondary file:mr-3 file:rounded-md file:border-0 file:bg-secondary file:px-3 file:py-2 file:text-sm file:text-text-primary"/></Field>
              <Field label="Proof that you are authorized to represent this organization"><input required type="file" accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png" onChange={(event) => setAuthorityDocument(event.target.files?.[0] || null)} className="w-full text-sm text-text-secondary file:mr-3 file:rounded-md file:border-0 file:bg-secondary file:px-3 file:py-2 file:text-sm file:text-text-primary"/></Field>
            </section>

            <div className="rounded-lg border border-border bg-background p-3 text-xs leading-5 text-text-secondary"><ShieldCheck size={15} className="mr-1 inline"/> Submitting this form does not verify the organization. ResolveNet will manually review the evidence. False claims or unauthorized representation can result in rejection and account restrictions.</div>
            <div className="flex justify-end"><button type="submit" disabled={submitting} className="rounded-lg bg-primary px-5 py-2.5 text-sm font-medium text-white disabled:opacity-50">{submitting ? "Submitting application…" : "Submit for verification"}</button></div>
          </form>
          </>
        )}
      </div>
    </main>
  );
}
