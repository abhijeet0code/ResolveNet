import React, { useEffect, useMemo, useState } from "react";
import { useForm } from "react-hook-form";
import { useDispatch } from "react-redux";
import { useNavigate } from "react-router-dom";
import { ArrowLeft, ArrowRight, Camera, User, X } from "lucide-react";
import axiosInstance from "../../config/axiosInstance";
import { loggedUser } from "../../features/auth/state/authAction";

const inputClass =
  "w-full bg-card border border-border rounded-md px-3 py-2.5 text-sm text-text-primary placeholder:text-text-muted outline-none focus:border-accent";
const labelClass = "block text-sm text-text-secondary mb-1.5";

const occupationOptions = [
  { value: "citizen", label: "Citizen" },
  { value: "student", label: "Student" },
  { value: "government_official", label: "Government Official" },
  { value: "working_professional", label: "Working Professional" },
  { value: "private_sector", label: "Private Sector" },
  { value: "self_employed", label: "Self-employed" },
  { value: "other", label: "Other" },
];

const governmentFields = [
  {
    name: "applicant_name",
    label: "Full name as shown on your official authorisation",
    placeholder: "Enter your full legal name",
    rules: { required: "Enter the name shown on your authorisation.", maxLength: 120 },
  },
  {
    name: "department_name",
    label: "Department / Government organisation",
    placeholder: "Enter the full official department name",
    rules: { required: "Enter the department name.", maxLength: 180 },
  },
  {
    name: "designation",
    label: "Official designation",
    placeholder: "e.g. Municipal Engineer",
    rules: { required: "Enter your official designation.", maxLength: 150 },
  },
  {
    name: "official_email",
    label: "Official email address",
    placeholder: "name@department.gov.in",
    type: "email",
    rules: {
      required: "Enter your official email address.",
      maxLength: 254,
      pattern: { value: /^[^\s@]+@[^\s@]+\.[^\s@]+$/, message: "Enter a valid email address." },
    },
  },
  {
    name: "official_phone",
    apiName: "phone",
    label: "Official contact number",
    placeholder: "+91 98765 43210",
    rules: {
      required: "Enter your official contact number.",
      maxLength: 20,
      pattern: {
        value: /^\+?[0-9][0-9\s()-]{5,18}[0-9]$/,
        message: "Enter a valid contact number.",
      },
    },
  },
  {
    name: "office_address",
    label: "Official office address",
    placeholder: "Building, street, locality and office address",
    rules: {
      required: "Enter your complete office address.",
      minLength: { value: 10, message: "Enter at least 10 characters." },
      maxLength: 250,
    },
  },
  {
    name: "district",
    label: "District",
    placeholder: "Enter district",
    rules: { required: "Enter your district.", maxLength: 100 },
  },
  {
    name: "office_state",
    apiName: "state",
    label: "State",
    placeholder: "Enter state",
    rules: { required: "Enter your state.", maxLength: 100 },
  },
  {
    name: "jurisdiction",
    label: "Jurisdiction / area of responsibility",
    placeholder: "Ward, block, tehsil, district or region",
    rules: { maxLength: 180 },
  },
];

const governmentRequiredFields = [
  "applicant_name",
  "department_name",
  "designation",
  "official_email",
  "official_phone",
  "office_address",
  "district",
  "office_state",
  "reason",
  "supporting_document",
];

const ProfileSetupWizard = ({ isEdit = false }) => {
  const dispatch = useDispatch();
  const navigate = useNavigate();

  const [stepIndex, setStepIndex] = useState(0);
  const [avatarFile, setAvatarFile] = useState(null);
  const [avatarPreview, setAvatarPreview] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [serverError, setServerError] = useState("");
  const [loadingInitial, setLoadingInitial] = useState(isEdit);
  const [governmentApplicationStatus, setGovernmentApplicationStatus] = useState("not_submitted");

  const {
    register,
    watch,
    trigger,
    reset,
    handleSubmit,
    formState: { errors },
  } = useForm({
    defaultValues: {
      full_name: "",
      username: "",
      phone: "",
      city: "",
      state: "",
      occupation: "citizen",
      bio: "",
      applicant_name: "",
      department_name: "",
      designation: "",
      official_email: "",
      office_address: "",
      district: "",
      jurisdiction: "",
      reason: "",
    },
  });

  const occupation = watch("occupation");
  const isGovernmentApplicant = occupation === "government_official";

  const steps = useMemo(() => {
    const profileSteps = [
      {
        key: "full_name",
        kind: "field",
        field: "full_name",
        title: "What's Your Name?",
        subtitle: "Use the name you want displayed on your ResolveNet profile.",
        placeholder: "Enter your full name",
        required: true,
      },
      {
        key: "username",
        kind: "field",
        field: "username",
        title: "Create Your Username",
        subtitle: "This will be your identity on ResolveNet.",
        placeholder: "Enter username",
        required: true,
      },
      {
        key: "phone",
        kind: "field",
        field: "phone",
        title: "Enter Your Mobile Number",
        subtitle: "Your contact number for your ResolveNet profile.",
        placeholder: "Enter mobile number",
        required: true,
      },
      {
        key: "city",
        kind: "field",
        field: "city",
        title: "Which City Are You In?",
        subtitle: "Helps us show issues relevant to you.",
        placeholder: "Enter your city",
        required: true,
      },
      {
        key: "state",
        kind: "field",
        field: "state",
        title: "Which State?",
        subtitle: "Your current state.",
        placeholder: "Enter your state",
        required: true,
      },
      {
        key: "occupation",
        kind: "occupation",
        title: "What Is Your Occupation?",
        subtitle: "Choose the option that best describes your current occupation.",
      },
    ];

    const stepsList = [
      ...(!isEdit
        ? [{
            key: "welcome",
            kind: "intro",
            title: "Welcome to ResolveNet",
          }]
        : []),
      ...profileSteps,
      ...(isGovernmentApplicant
        ? [{ key: "government", kind: "government" }]
        : []),
      {
        key: "bio",
        kind: "textarea",
        field: "bio",
        title: "Tell Us About Yourself",
        subtitle: "Optional — you can skip this.",
        placeholder: "A short introduction about yourself",
      },
      {
        key: "avatar",
        kind: "avatar",
        title: "Add a Profile Photo",
        subtitle: "Optional — you can skip this.",
      },
    ];

    return stepsList;
  }, [isEdit, isGovernmentApplicant]);

  useEffect(() => {
    if (!isEdit) return;

    const loadProfile = async () => {
      try {
        const res = await axiosInstance.get("/api/auth/profile/");
        const p = res.data;

        reset({
          full_name: p.full_name || "",
          username: p.username || "",
          phone: p.phone || "",
          city: p.city || "",
          state: p.state || "",
          occupation: p.occupation || "citizen",
          bio: p.bio || "",
          applicant_name: p.full_name || "",
        });

        if (p.avatar_url) setAvatarPreview(p.avatar_url);

        try {
          const applicationStatus = await axiosInstance.get("/api/government/my-application/");
          setGovernmentApplicationStatus(applicationStatus.data.status || "not_submitted");
        } catch {
          setGovernmentApplicationStatus("unknown");
        }
      } catch {
        setServerError("Couldn't load your current profile.");
      } finally {
        setLoadingInitial(false);
      }
    };

    loadProfile();
  }, [isEdit, reset]);

  useEffect(() => {
    if (stepIndex > steps.length - 1) setStepIndex(steps.length - 1);
  }, [stepIndex, steps.length]);

  const step = steps[stepIndex];
  const isLastStep = stepIndex === steps.length - 1;

  const extractError = (err) => {
    const data = err.response?.data;
    if (!data) return "Something went wrong. Please try again.";
    if (data.detail) return data.detail;
    if (data.message) return data.message;
    const firstKey = Object.keys(data)[0];
    const value = data[firstKey];
    return Array.isArray(value) ? value[0] : String(value || "Something went wrong.");
  };

  const handleAvatarChange = (event) => {
    const file = event.target.files?.[0];
    if (!file) return;
    setAvatarFile(file);
    setAvatarPreview(URL.createObjectURL(file));
  };

  const finalSubmit = async (data) => {
    setSubmitting(true);
    setServerError("");

    try {
      const profilePayload = {
        full_name: data.full_name,
        username: data.username,
        phone: data.phone,
        city: data.city,
        state: data.state,
        occupation: data.occupation,
        bio: data.bio || "",
      };

      if (isEdit) {
        await axiosInstance.patch("/api/auth/profile/", profilePayload);
      } else {
        try {
          await axiosInstance.post("/api/auth/profile/", profilePayload);
        } catch (profileError) {
          if (
            profileError.response?.status === 400 &&
            profileError.response?.data?.message === "Profile already exists."
          ) {
            await axiosInstance.patch("/api/auth/profile/", profilePayload);
          } else {
            throw profileError;
          }
        }
      }

      if (avatarFile) {
        const formData = new FormData();
        formData.append("image", avatarFile);
        await axiosInstance.post("/api/auth/profile/avatar/", formData, {
          headers: { "Content-Type": "multipart/form-data" },
        });
      }

      if (isGovernmentApplicant && !["pending", "approved"].includes(governmentApplicationStatus)) {
        const application = new FormData();
        governmentFields.forEach(({ name, apiName }) => {
          application.append(apiName || name, data[name] || "");
        });
        application.append("reason", data.reason);
        application.append("supporting_document", data.supporting_document[0]);

        await axiosInstance.post("/api/government/apply/", application, {
          headers: { "Content-Type": "multipart/form-data" },
        });
        setGovernmentApplicationStatus("pending");
      }

      await dispatch(loggedUser());
      navigate("/dashboard/profile", {
        state: {
          notice: isGovernmentApplicant
            ? (governmentApplicationStatus === "approved"
                ? "Your profile has been saved. Your government affiliation is already verified."
                : governmentApplicationStatus === "pending"
                  ? "Your profile has been saved. Your government verification request is already pending review."
                  : "Your profile has been saved and your government verification request has been submitted. Government access will remain pending until the Super Admin reviews it.")
            : "Your profile has been saved.",
        },
      });
    } catch (err) {
      setServerError(extractError(err));
    } finally {
      setSubmitting(false);
    }
  };

  const goNext = async () => {
    setServerError("");

    if (step.kind === "field" && step.required) {
      const valid = await trigger(step.field);
      if (!valid) return;
    }

    if (step.kind === "government" && !["pending", "approved"].includes(governmentApplicationStatus)) {
      const valid = await trigger(governmentRequiredFields);
      if (!valid) return;
    }

    if (isLastStep) {
      handleSubmit(finalSubmit)();
      return;
    }

    setStepIndex((index) => index + 1);
  };

  const goBack = () => {
    if (stepIndex > 0) {
      setStepIndex((index) => index - 1);
      setServerError("");
      return;
    }
    navigate(isEdit ? "/dashboard/profile" : "/dashboard");
  };

  if (loadingInitial) {
    return (
      <div className="fixed inset-0 z-[100] bg-background flex items-center justify-center">
        <p className="text-sm text-text-secondary">Loading your profile...</p>
      </div>
    );
  }

  if (!step) return null;

  const governmentDocumentRegistration = register("supporting_document", {
    validate: {
      required: (files) =>
        !files?.length ? "Upload your signed department authorisation document." : true,
      maxSize: (files) =>
        !files?.[0] || files[0].size <= 5 * 1024 * 1024
          ? true
          : "The document must be 5 MB or smaller.",
      fileType: (files) =>
        !files?.[0] ||
        ["application/pdf", "image/jpeg", "image/png"].includes(files[0].type)
          ? true
          : "Only PDF, JPG or PNG documents are accepted.",
    },
  });

  return (
    <div className="fixed inset-0 z-[100] bg-background flex items-center justify-center px-4 py-8 overflow-y-auto">
      <div className={`w-full ${step.kind === "government" ? "max-w-3xl" : "max-w-sm"} my-auto`}>
        <div className="flex items-center justify-between mb-6 px-1">
          <div className="flex items-center gap-2">
            <span className="w-2.5 h-2.5 rounded-full bg-accent" />
            <span className="text-sm font-semibold text-text-primary">ResolveNet</span>
          </div>
          {isEdit && (
            <button
              type="button"
              onClick={() => navigate("/dashboard/profile")}
              className="text-text-muted hover:text-text-primary transition-colors"
              aria-label="Cancel editing"
            >
              <X className="w-5 h-5" />
            </button>
          )}
        </div>

        <div className="bg-surface border border-border rounded-2xl p-6 sm:p-8">
          {step.kind === "intro" && (
            <div className="text-center">
              <h1 className="text-lg font-semibold text-accent leading-snug">
                Better Solutions for a Greener Tomorrow
              </h1>
              <p className="text-sm text-text-secondary mt-3 leading-relaxed">
                Join ResolveNet and be part of a community that shares ideas,
                solves real problems and builds a sustainable future together.
              </p>
            </div>
          )}

          {step.kind === "field" && (
            <div>
              <h1 className="text-lg font-semibold text-text-primary">{step.title}</h1>
              <p className="text-sm text-text-secondary mt-1 mb-5">{step.subtitle}</p>
              <label className={labelClass}>
                {step.title.replace("?", "")}
                {step.required && <span className="text-error"> *</span>}
              </label>
              <input
                type="text"
                placeholder={step.placeholder}
                className={inputClass}
                {...register(step.field, {
                  required: step.required ? "This field is required." : false,
                })}
              />
              {errors[step.field] && (
                <p className="text-xs text-error mt-1">{errors[step.field].message}</p>
              )}
            </div>
          )}

          {step.kind === "occupation" && (
            <div>
              <h1 className="text-lg font-semibold text-text-primary">{step.title}</h1>
              <p className="text-sm text-text-secondary mt-1 mb-5">{step.subtitle}</p>
              <label className={labelClass}>Occupation</label>
              <select className={inputClass} {...register("occupation", { required: true })}>
                {occupationOptions.map((option) => (
                  <option key={option.value} value={option.value}>{option.label}</option>
                ))}
              </select>
              <p className="text-xs text-text-muted mt-3">
                Selecting Government Official will open a separate detailed verification form.
                Your account will not receive government privileges unless the application is approved.
              </p>
            </div>
          )}

          {step.kind === "government" && (
            <div>
              <div className="mb-6">
                <p className="text-xs font-medium uppercase tracking-wide text-accent">Government affiliation verification</p>
                <h1 className="text-xl font-semibold text-text-primary mt-2">Government Official Details</h1>
                <p className="text-sm text-text-secondary mt-2 leading-6">
                  Complete every required field accurately. These details help the ResolveNet Super Admin assess whether you are authorised to represent the department. Selecting this occupation does not make your account a verified official.
                </p>
              </div>

              {["pending", "approved"].includes(governmentApplicationStatus) ? (
                <div className="rounded-xl border border-border bg-card p-5">
                  <h2 className="font-semibold text-text-primary">
                    {governmentApplicationStatus === "approved" ? "Government affiliation verified" : "Verification request pending"}
                  </h2>
                  <p className="text-sm text-text-secondary mt-2">
                    {governmentApplicationStatus === "approved"
                      ? "Your government affiliation has already been approved. You do not need to submit another application."
                      : "Your application is already in the Super Admin review queue. You do not need to submit the form again."}
                  </p>
                </div>
              ) : (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  {governmentFields.map((field) => (
                    <div key={field.name} className={field.name === "office_address" || field.name === "jurisdiction" ? "sm:col-span-2" : ""}>
                      <label className={labelClass}>{field.label}{field.rules.required && <span className="text-error"> *</span>}</label>
                      <input
                        type={field.type || "text"}
                        placeholder={field.placeholder}
                        className={inputClass}
                        {...register(field.name, field.rules)}
                      />
                      {errors[field.name] && <p className="text-xs text-error mt-1">{errors[field.name].message}</p>}
                    </div>
                  ))}
                  <div className="sm:col-span-2">
                    <label className={labelClass}>Official responsibilities and reason for requesting access <span className="text-error">*</span></label>
                    <textarea
                      rows={5}
                      maxLength={2000}
                      placeholder="Describe your current responsibilities, the public services you handle, your area of authority, and why you need to receive and manage complaints on ResolveNet. Minimum 30 characters."
                      className={inputClass + " resize-y"}
                      {...register("reason", {
                        required: "Explain your responsibilities and reason for access.",
                        minLength: { value: 30, message: "Please provide at least 30 characters." },
                        maxLength: { value: 2000, message: "Keep this within 2000 characters." },
                      })}
                    />
                    {errors.reason && <p className="text-xs text-error mt-1">{errors.reason.message}</p>}
                  </div>
                  <div className="sm:col-span-2">
                    <label className={labelClass}>Signed authorisation document from your department head <span className="text-error">*</span></label>
                    <input
                      type="file"
                      accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png"
                      className={inputClass + " file:mr-3 file:rounded-md file:border-0 file:bg-secondary file:px-3 file:py-2 file:text-sm"}
                      {...governmentDocumentRegistration}
                    />
                    <p className="text-xs text-text-muted mt-2">
                      PDF, JPG or PNG only; maximum 5 MB. Upload an official appointment, authorisation or permission letter that supports your current role. The file is stored privately and only the Super Admin can review it.
                    </p>
                    {errors.supporting_document && <p className="text-xs text-error mt-1">{errors.supporting_document.message}</p>}
                  </div>
                </div>
              )}
            </div>
          )}

          {step.kind === "textarea" && (
            <div>
              <h1 className="text-lg font-semibold text-text-primary">{step.title}</h1>
              <p className="text-sm text-text-secondary mt-1 mb-5">{step.subtitle}</p>
              <textarea
                rows={4}
                placeholder={step.placeholder}
                className={inputClass + " resize-none"}
                {...register(step.field)}
              />
            </div>
          )}

          {step.kind === "avatar" && (
            <div className="text-center">
              <h1 className="text-lg font-semibold text-text-primary">{step.title}</h1>
              <p className="text-sm text-text-secondary mt-1 mb-6">{step.subtitle}</p>
              <label htmlFor="avatar-upload" className="relative inline-block cursor-pointer">
                <div className="w-24 h-24 rounded-full bg-card border border-border flex items-center justify-center overflow-hidden mx-auto">
                  {avatarPreview ? (
                    <img src={avatarPreview} alt="Avatar preview" className="w-full h-full object-cover" />
                  ) : (
                    <User className="w-10 h-10 text-text-muted" strokeWidth={1.5} />
                  )}
                </div>
                <span className="absolute bottom-0 right-0 w-7 h-7 bg-primary rounded-full flex items-center justify-center border-2 border-surface">
                  <Camera className="w-3.5 h-3.5 text-white" />
                </span>
              </label>
              <input
                id="avatar-upload"
                type="file"
                accept="image/*"
                className="hidden"
                onChange={handleAvatarChange}
              />
            </div>
          )}

          {serverError && <p className="text-sm text-error mt-4">{serverError}</p>}

          <div className="flex items-center gap-3 mt-7">
            <button
              type="button"
              onClick={goBack}
              disabled={submitting}
              className="inline-flex items-center justify-center gap-2 border border-border text-text-secondary rounded-full px-4 py-3 text-sm disabled:opacity-50"
            >
              <ArrowLeft className="w-4 h-4" />
              Back
            </button>
            <button
              type="button"
              onClick={goNext}
              disabled={submitting}
              className="flex-1 bg-primary hover:bg-primary-light text-white rounded-full py-3 flex items-center justify-center gap-2 transition-colors disabled:opacity-60"
            >
              {submitting ? (
                <span className="text-sm font-medium">Saving...</span>
              ) : isLastStep ? (
                <span className="text-sm font-medium">{isEdit ? "Save Changes" : "Finish"}</span>
              ) : (
                <>
                  <span className="text-sm font-medium">Continue</span>
                  <ArrowRight className="w-4 h-4" />
                </>
              )}
            </button>
          </div>

          <div className="flex items-center justify-center gap-1.5 mt-5">
            {steps.map((item, index) => (
              <span
                key={item.key}
                aria-label={item.key}
                className={`h-1.5 rounded-full transition-all ${index === stepIndex ? "w-5 bg-primary" : "w-1.5 bg-border"}`}
              />
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};

export default ProfileSetupWizard;
