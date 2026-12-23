import { useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  type Case,
  base,
  label,
  types,
  priorities,
  send,
  useGuard,
} from "../services/cases";

const fields = {
  state: "State",
  district: "District",
  taluk_or_tehsil: "Taluk or tehsil",
  village: "Village",
  country: "Country",
};
const steps = [
  "Investigation details",
  "Location and parcels",
  "Review and create",
];
export function CaseForm({
  existing: c,
  cancel,
  saved,
}: {
  existing?: Case;
  cancel?: () => void;
  saved?: () => void;
}) {
  const go = useNavigate();
  const [step, next] = useState(0);
  const [values, set] = useState({
    title: c?.title ?? "",
    description: c?.description ?? "",
    priority: c?.priority ?? "MEDIUM",
    investigation_type: c?.investigation_type ?? types[0],
    country: c?.country ?? "India",
    state: c?.state ?? "",
    district: c?.district ?? "",
    taluk_or_tehsil: c?.taluk_or_tehsil ?? "",
    village: c?.village ?? "",
  });
  const [parcels, refs] = useState([""]);
  const [dirty, mark] = useState(false);
  const [error, fail] = useState("");
  const [busy, wait] = useState(false);
  const key = useRef(crypto.randomUUID());
  useGuard(dirty);
  function bind(k: keyof typeof values) {
    return {
      value: values[k],
      onChange: (e: { target: { value: string } }) => {
        mark(true);
        set({ ...values, [k]: e.target.value });
      },
    };
  }
  const identifiers = parcels.map((v) => v.trim()).filter(Boolean);
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (busy) return;
    fail("");
    if (values.title.trim().length < 3 || !values.country.trim()) {
      fail("Enter a title of at least three characters and a country.");
      return;
    }
    if (!c && step < 2) {
      next(step + 1);
      return;
    }
    wait(true);
    try {
      if (c) {
        await send(
          base + "/" + c.id,
          { ...values, expected_version: c.version },
          "PATCH",
        );
        saved?.();
      } else {
        const created = await send<Case>(base, {
          ...values,
          idempotency_key: key.current,
          parcels: identifiers.map((parcel_reference) => ({
            parcel_reference,
            state: values.state,
            district: values.district,
            country: values.country,
          })),
        });
        go("/cases/" + created.id, { replace: true });
      }
    } catch (ex) {
      fail((ex as Error).message);
      wait(false);
    }
  }
  return (
    <section className="cases max-w-3xl mx-auto">
      <div className="spread">
        <h1>{c ? "Edit investigation" : "New Investigation"}</h1>
        {c ? (
          <button
            className="btn"
            onClick={() => {
              if (!dirty || confirm("Discard unsaved changes?")) cancel?.();
            }}
          >
            Cancel
          </button>
        ) : (
          <Link to="/cases">Cancel</Link>
        )}
      </div>
      {!c && (
        <ol className="grid grid-cols-3 gap-2">
          {steps.map((s, i) => (
            <li
              key={s}
              aria-current={i === step ? "step" : undefined}
              className={
                "border-t-4 pt-2 text-xs sm:text-sm " +
                (i <= step
                  ? "border-teal-700 text-teal-800 font-semibold"
                  : "border-slate-200")
              }
            >
              {i + 1}. {s}
            </li>
          ))}
        </ol>
      )}
      <form className="panel space-y-5" onSubmit={submit}>
        {(c || step === 0) && (
          <>
            <label>
              Investigation title
              <input
                required
                minLength={3}
                maxLength={256}
                {...bind("title")}
              />
            </label>
            <label>
              Purpose
              <textarea rows={3} {...bind("description")} />
            </label>
            <div className="grid sm:grid-cols-2 gap-4">
              <label>
                Investigation type
                <select {...bind("investigation_type")}>
                  {types.map((v) => (
                    <option value={v} key={v}>
                      {label(v)}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Priority
                <select {...bind("priority")}>
                  {priorities.map((v) => (
                    <option value={v} key={v}>
                      {label(v)}
                    </option>
                  ))}
                </select>
              </label>
            </div>
          </>
        )}
        {(c || step === 1) && (
          <>
            <h2>Jurisdiction</h2>
            <div className="grid sm:grid-cols-2 gap-4">
              {(Object.keys(fields) as (keyof typeof fields)[]).map((k) => (
                <label key={k}>
                  {fields[k]}
                  <input
                    required={k === "country"}
                    maxLength={["state", "country"].includes(k) ? 64 : 128}
                    {...bind(k)}
                  />
                </label>
              ))}
            </div>
            {!c && (
              <>
                {parcels.map((p, i) => (
                  <label key={i}>
                    Parcel reference {i + 1}
                    <input
                      value={p}
                      maxLength={128}
                      placeholder="Survey, patta or other reference"
                      onChange={(e) => {
                        mark(true);
                        refs(
                          parcels.map((v, j) => (i === j ? e.target.value : v)),
                        );
                      }}
                    />
                  </label>
                ))}
                <button
                  type="button"
                  className="btn"
                  onClick={() => refs([...parcels, ""])}
                >
                  + Add another parcel
                </button>
              </>
            )}
          </>
        )}
        {!c && step === 2 && (
          <>
            <h2>{values.title}</h2>
            <p>{values.description}</p>
            <dl className="facts">
              {Object.entries({ ...values, parcels: identifiers.join(", ") })
                .slice(2)
                .map(([k, v]) => (
                  <div key={k}>
                    <dt>{label(k)}</dt>
                    <dd>
                      {["priority", "investigation_type"].includes(k)
                        ? label(v)
                        : v || "—"}
                    </dd>
                  </div>
                ))}
            </dl>
            <p>
              Creating a draft saves these details locally. You can add evidence
              in Documents.
            </p>
          </>
        )}
        {error && (
          <p className="problem" role="alert">
            {error}{" "}
            {c && (
              <button
                type="button"
                className="btn"
                onClick={() => {
                  if (
                    confirm("Discard your changes and load the latest record?")
                  )
                    saved?.();
                }}
              >
                Reload latest
              </button>
            )}
          </p>
        )}
        <div className="flex justify-end gap-3 border-t pt-4">
          {!c && step > 0 && (
            <button
              type="button"
              disabled={busy}
              className="btn"
              onClick={() => next(step - 1)}
            >
              Back
            </button>
          )}
          <button className="btn primary" disabled={busy}>
            {busy
              ? "Saving…"
              : c
                ? "Save changes"
                : step === 2
                  ? "Create investigation"
                  : "Continue"}
          </button>
        </div>
      </form>
    </section>
  );
}
