import { useEffect, useState, type FormEvent } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { api, downloadFile, errorMessage, type ModelRecord } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { useBreadcrumb } from "../components/Breadcrumb";
import { Field } from "../components/Field";
import { Modal } from "../components/Modal";
import { StatusBadge, TierBadge } from "../components/StatusBadge";
import { useToast } from "../components/Toast";
import { formatDate } from "../lib/format";
import { useDirectory } from "../lib/useDirectory";
import { usePageTitle } from "../lib/usePageTitle";

interface Summary {
  model_id: string;
  latest_psi: number | null;
  psi_threshold: number | null;
  psi_breached: boolean;
  open_findings: number;
}

const EMPTY_FORM = { name: "", purpose: "", methodology: "", data_lineage: "" };

/** Model inventory: search, filter and sort are passed to the API and run
 * as database queries (GET /api/models?q=&status=&tier=&sort=&order=). */
export function ModelListPage() {
  usePageTitle("Model inventory");
  useBreadcrumb([{ label: "Dashboard", to: "/dashboard" }, { label: "Models" }]);
  const { user } = useAuth();
  const { nameOf } = useDirectory();
  const toast = useToast();
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();

  const q = params.get("q") ?? "";
  const status = params.get("status") ?? "";
  const tier = params.get("tier") ?? "";
  const sort = params.get("sort") ?? "updated:desc";

  const [query, setQuery] = useState(q);
  const [models, setModels] = useState<ModelRecord[] | null>(null);
  const [summary, setSummary] = useState<Map<string, Summary>>(new Map());
  const [loadError, setLoadError] = useState<string | null>(null);
  const [showRegister, setShowRegister] = useState(false);
  const [form, setForm] = useState(EMPTY_FORM);
  const [formErrors, setFormErrors] = useState<Partial<typeof EMPTY_FORM>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const canRegister = !!user?.roles.includes("model_owner");

  const setParam = (key: string, value: string) => {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    setParams(next, { replace: true });
  };

  // Keep the box in sync when the top-bar search changes ?q=.
  useEffect(() => setQuery(q), [q]);

  // Debounce typing so each keystroke doesn't fire a request.
  useEffect(() => {
    const t = window.setTimeout(() => {
      if (query !== q) setParam("q", query.trim());
    }, 300);
    return () => window.clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [query]);

  const load = () => {
    const [sortKey, order] = sort.split(":");
    setLoadError(null);
    api
      .get<ModelRecord[]>("/models", {
        params: { q: q || undefined, status: status || undefined, tier: tier || undefined, sort: sortKey, order, limit: 200 },
      })
      .then((res) => setModels(res.data))
      .catch((e) => setLoadError(errorMessage(e, "Couldn't load models.")));
  };

  useEffect(load, [q, status, tier, sort]);
  useEffect(() => {
    api
      .get<Summary[]>("/models/summary")
      .then((res) => setSummary(new Map(res.data.map((s) => [s.model_id, s]))))
      .catch(() => undefined);
  }, []);

  const register = async (e: FormEvent) => {
    e.preventDefault();
    const errs: Partial<typeof EMPTY_FORM> = {};
    if (form.name.trim().length < 3) errs.name = "Model name needs at least 3 characters.";
    if (!form.purpose.trim()) errs.purpose = "Purpose is required.";
    if (!form.methodology.trim()) errs.methodology = "Methodology is required.";
    setFormErrors(errs);
    if (Object.keys(errs).length) return;
    setBusy(true);
    setFormError(null);
    try {
      const res = await api.post<ModelRecord>("/models", form);
      setShowRegister(false);
      setForm(EMPTY_FORM);
      toast(`${res.data.name} registered and submitted for validation.`);
      navigate(`/models/${res.data.id}`);
    } catch (err) {
      setFormError(errorMessage(err, "Couldn't register the model."));
    } finally {
      setBusy(false);
    }
  };

  const exportXlsx = async () => {
    try {
      await downloadFile("/reports/portfolio-summary", "modelguard-portfolio-summary.xlsx");
      toast("Portfolio summary downloaded.");
    } catch (err) {
      toast(errorMessage(err, "Export failed."));
    }
  };

  return (
    <>
      <div className="page-title">
        <div>
          <h1>Model inventory</h1>
          <p className="muted subtitle">All registered models, their risk tier and validation status.</p>
        </div>
        <div className="actions center-y">
          <button className="btn btn-outline" onClick={exportXlsx}>
            Export (XLSX)
          </button>
          <button
            className="btn btn-primary"
            onClick={() => setShowRegister(true)}
            disabled={!canRegister}
            aria-describedby={canRegister ? undefined : "reg-hint"}
          >
            + Register model
          </button>
        </div>
      </div>
      {!canRegister && (
        <p className="note-banner" id="reg-hint">
          Only a <strong>Model Owner</strong> can register models.
        </p>
      )}
      <div className="filters" role="search" aria-label="Filter the model inventory">
        <label htmlFor="f-q" className="sr-only">Search by name, purpose or owner</label>
        <input id="f-q" type="search" placeholder="Search by name, purpose or owner" value={query} onChange={(e) => setQuery(e.target.value)} />
        <label htmlFor="f-status" className="sr-only">Filter by status</label>
        <select id="f-status" value={status} onChange={(e) => setParam("status", e.target.value)}>
          <option value="">All statuses</option>
          <option value="submitted">Submitted</option>
          <option value="under_review">Under review</option>
          <option value="challenge">Challenge</option>
          <option value="sign_off">Signed off</option>
        </select>
        <label htmlFor="f-tier" className="sr-only">Filter by tier</label>
        <select id="f-tier" value={tier} onChange={(e) => setParam("tier", e.target.value)}>
          <option value="">All tiers</option>
          <option value="tier_1">Tier 1</option>
          <option value="tier_2">Tier 2</option>
          <option value="tier_3">Tier 3</option>
        </select>
        <label htmlFor="f-sort" className="sr-only">Sort by</label>
        <select id="f-sort" className="sort-select" value={sort} onChange={(e) => setParam("sort", e.target.value)}>
          <option value="updated:desc">Recently updated</option>
          <option value="name:asc">Name A to Z</option>
          <option value="name:desc">Name Z to A</option>
          <option value="tier:asc">Tier (1 first)</option>
          <option value="status:asc">Status</option>
          <option value="created:asc">Oldest first</option>
        </select>
        <button className="link-btn" onClick={() => { setQuery(""); setParams({}, { replace: true }); }}>
          Clear filters
        </button>
      </div>
      {loadError && <div className="alert alert-danger show" role="alert">{loadError}</div>}
      <div className="table-wrap" tabIndex={0} role="region" aria-label="Models table">
        <table>
          <caption className="sr-only">Registered models</caption>
          <thead>
            <tr>
              <th scope="col">Model</th>
              <th scope="col">Owner</th>
              <th scope="col">Tier</th>
              <th scope="col">Status</th>
              <th scope="col">Latest PSI</th>
              <th scope="col">Open findings</th>
              <th scope="col">Updated</th>
            </tr>
          </thead>
          <tbody>
            {models?.map((m) => {
              const s = summary.get(m.id);
              return (
                <tr key={m.id} onClick={() => navigate(`/models/${m.id}`)}>
                  <td>
                    <a className="name" href={`/models/${m.id}`} onClick={(e) => { e.preventDefault(); navigate(`/models/${m.id}`); }}>
                      {m.name}
                    </a>
                    <span className="id">{m.id.slice(0, 8)}</span>
                  </td>
                  <td>{nameOf(m.owner_id)}</td>
                  <td><TierBadge tier={m.tier} /></td>
                  <td><StatusBadge status={m.status} /></td>
                  <td
                    className={`num${s?.psi_breached ? " bad" : ""}`}
                    title={s?.psi_threshold != null ? `Alert threshold ${s.psi_threshold}` : undefined}
                  >
                    {s?.latest_psi != null ? s.latest_psi.toFixed(3) : "-"}
                    {s?.psi_breached && <span className="sr-only"> (above threshold)</span>}
                  </td>
                  <td className="num">{s?.open_findings ?? 0}</td>
                  <td className="num">{formatDate(m.updated_at)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
        {models === null && !loadError && <p className="loading" role="status">Loading models...</p>}
        {models?.length === 0 && <div className="empty show">No models match these filters.</div>}
        <div className="table-foot">
          <span>{models ? `${models.length} model${models.length === 1 ? "" : "s"}` : ""}</span>
          <span>Click a row to open the model</span>
        </div>
      </div>

      <Modal open={showRegister} title="Register a model" onClose={() => setShowRegister(false)} onSubmit={register} submitLabel="Register and submit" busy={busy}>
        <p className="muted lead-sm">
          The model starts in <strong>Submitted</strong>. The MRM Committee confirms its tier during validation.
        </p>
        {formError && <div className="alert alert-danger show" role="alert">{formError}</div>}
        <Field label="Model name *" error={formErrors.name}>
          {(p) => <input {...p} maxLength={255} placeholder="e.g. SME credit scorecard" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />}
        </Field>
        <Field label="Business purpose *" error={formErrors.purpose}>
          {(p) => <input {...p} maxLength={2000} placeholder="What decision does this model support?" value={form.purpose} onChange={(e) => setForm({ ...form, purpose: e.target.value })} />}
        </Field>
        <Field label="Methodology *" error={formErrors.methodology}>
          {(p) => <input {...p} maxLength={2000} placeholder="e.g. Logistic regression scorecard" value={form.methodology} onChange={(e) => setForm({ ...form, methodology: e.target.value })} />}
        </Field>
        <Field label="Data lineage">
          {(p) => <input {...p} maxLength={2000} placeholder="Source systems and time period" value={form.data_lineage} onChange={(e) => setForm({ ...form, data_lineage: e.target.value })} />}
        </Field>
      </Modal>
    </>
  );
}
