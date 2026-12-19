import React, { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";

const base = (import.meta.env.VITE_API_BASE || "").replace(/\/$/, "");
const qs = (obj) =>
  new URLSearchParams(
    Object.entries(obj).filter(([, v]) => v !== "" && v != null),
  ).toString();
async function request(path, method = "GET", body) {
  const headers = {};
  const token = sessionStorage.getItem("cian-token");
  if (token) headers.Authorization = "Bearer " + token;
  if (body && !(body instanceof FormData))
    headers["Content-Type"] = "application/json";
  const res = await fetch(base + path, {
    method,
    headers,
    body: body
      ? body instanceof FormData
        ? body
        : JSON.stringify(body)
      : undefined,
  });
  if (!res.ok) {
    let detail;
    try {
      detail = (await res.json()).detail;
    } catch {}
    throw Error(
      typeof detail === "string"
        ? detail
        : Array.isArray(detail)
          ? detail.map((x) => x.msg).join("; ")
          : "Request failed (" + res.status + ")",
    );
  }
  return res;
}
const api = async (...args) => (await request(...args)).json();
async function download(path, name, open = false) {
  const blob = await (await request(path)).blob();
  const url = URL.createObjectURL(blob);
  if (open) {
    window.open(url, "_blank", "noopener");
    setTimeout(() => URL.revokeObjectURL(url), 60000);
  } else {
    const a = document.createElement("a");
    a.href = url;
    a.download = name;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
}
const format = (s) => String(s || "").replaceAll("_", " ");
const domainLabel = (s) => (s === "family" ? "Family law" : "Criminal law");
const go = (page, id = "") => (location.hash = page + (id ? "/" + id : ""));
const route = () => location.hash.slice(1).split("/");
function useLoad(path) {
  const [data, setData] = useState(null),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  const refresh = () => {
    if (!path) return;
    setBusy(true);
    setError("");
    api(path)
      .then(setData)
      .catch((e) => setError(e.message))
      .finally(() => setBusy(false));
  };
  useEffect(() => {
    let live = true;
    setData(null);
    setError("");
    if (path) {
      setBusy(true);
      api(path)
        .then((d) => live && setData(d))
        .catch((e) => live && setError(e.message))
        .finally(() => live && setBusy(false));
    }
    return () => {
      live = false;
    };
  }, [path]);
  return { data, error, busy, refresh };
}
function useAction() {
  const [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [notice, setNotice] = useState("");
  async function run(fn, msg = "") {
    if (busy) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await fn();
      setNotice(msg);
    } catch (e) {
      setError(e.message || "Could not connect to the backend");
    } finally {
      setBusy(false);
    }
  }
  return { busy, error, notice, run };
}
function Message({ state }) {
  return (
    <>
      {state.error && (
        <div role="alert" className="error">
          {state.error}
        </div>
      )}
      {state.notice && (
        <div role="status" className="notice">
          {state.notice}
        </div>
      )}
      {state.busy && (
        <div role="status" className="loading">
          Working…
        </div>
      )}
    </>
  );
}
function Button({ children, secondary = false, ...props }) {
  return (
    <button className={secondary ? "btn secondary" : "btn"} {...props}>
      {children}
    </button>
  );
}
function Domain({ value, onChange }) {
  return (
    <select
      aria-label="Legal domain"
      value={value}
      onChange={(e) => onChange(e.target.value)}
    >
      <option value="criminal">Criminal law</option>
      <option value="family">Family law</option>
    </select>
  );
}
function Field({ label, children }) {
  return (
    <label className="field">
      <span>{label}</span>
      {children}
    </label>
  );
}
function Header({ title, description, action }) {
  return (
    <div className="pagehead">
      <div>
        <h1>{title}</h1>
        {description && <p>{description}</p>}
      </div>
      {action}
    </div>
  );
}
function Empty({ children }) {
  return <p className="empty">{children}</p>;
}
function Source({ s, onSave, select, checked, onSelect }) {
  const a = useAction();
  return (
    <article className="source">
      <div className="micro">
        {s.court || format(s.kind)} {s.year && " · " + s.year}{" "}
        {s.page && " · PDF p. " + s.page}
      </div>
      <h3>{s.title}</h3>
      {s.citation && <p className="muted">{s.citation}</p>}
      {s.text && (
        <details>
          <summary>
            Read retrieved passage {s.chunk_id && " · #" + s.chunk_id}
          </summary>
          <p className="preserve">{s.text}</p>
        </details>
      )}
      <div className="actions">
        {!s.catalogue_only && (
          <button
            className="link"
            onClick={() =>
              a.run(() =>
                download(
                  "/api/documents/" + (s.document_id || s.id) + "/pdf",
                  "judgment.pdf",
                ),
              )
            }
          >
            Download PDF ↓
          </button>
        )}
        {/^https?:\/\//i.test(s.source_url || "") && (
          <a
            className="link"
            href={s.source_url}
            target="_blank"
            rel="noreferrer"
          >
            Original source →
          </a>
        )}
        {onSave && (
          <button
            className="link"
            type="button"
            onClick={() => onSave(s.document_id || s.id)}
          >
            Save to case +
          </button>
        )}
        {select && (
          <label className="check">
            <input type="checkbox" checked={checked} onChange={onSelect} /> Cite
            passage
          </label>
        )}
      </div>
      <Message state={a} />
      {s.catalogue_only && (
        <small>Metadata only — not indexed for research.</small>
      )}
    </article>
  );
}
function Home() {
  useEffect(() => {
    const el = document.querySelector(".home-intro");
    if (
      !el ||
      !("IntersectionObserver" in window) ||
      window.matchMedia("(prefers-reduced-motion: reduce)").matches
    )
      return;
    el.classList.add("await-reveal");
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((x) => x.isIntersecting)) {
          el.classList.add("revealed");
          observer.disconnect();
        }
      },
      { threshold: 0.12 },
    );
    observer.observe(el);
    return () => observer.disconnect();
  }, []);
  return (
    <div className="landing">
      <header className="homebar">
        <a className="wordmark" href="#">
          cian<span>legal.</span>
          <sup>ai</sup>
        </a>
        <nav>
          <a href="#research">Research</a>
          <a href="#trials">Mock trials</a>
        </nav>
        <a className="outline" href="#dashboard">
          Open workspace →
        </a>
      </header>
      <main>
        <section className="hero">
          <div className="hero-copy">
            <div className="micro reveal">Indian legal research & advocacy</div>
            <h1 className="reveal delay1">
              The art of
              <br />
              legal <i>reasoning.</i>
            </h1>
            <p className="reveal delay2">
              Find the authorities. Build your argument. Put it to the test in a
              simulated courtroom.
            </p>
            <a className="btn reveal delay3" href="#research">
              Begin research <span>→</span>
            </a>
          </div>
          <div
            className="hero-image"
            role="img"
            aria-label="Sunlit walnut and plaster library interior"
          />
        </section>
        <section className="home-intro">
          <div className="micro">The workspace</div>
          <h2>
            From the written record
            <br />
            to the spoken argument.
          </h2>
          <div className="home-links">
            <a href="#research">
              <div>
                <h3>Legal research</h3>
                <p>Explore Indian judgments and evidence-linked findings.</p>
              </div>
              <span>→</span>
            </a>
            <a href="#trials">
              <div>
                <h3>Mock courtroom</h3>
                <p>Practice before a simulated judge and opposing counsel.</p>
              </div>
              <span>→</span>
            </a>
            <a href="#cases">
              <div>
                <h3>Case files</h3>
                <p>Keep research, exhibits and notes in one place.</p>
              </div>
              <span>→</span>
            </a>
          </div>
        </section>
      </main>
      <footer className="homefoot">
        <span>cianlegal.ai</span>
        <span>Research and training aid. Not legal advice.</span>
      </footer>
    </div>
  );
}
const tabs = [
  ["dashboard", "Overview"],
  ["research", "Legal research"],
  ["library", "Legal library"],
  ["cases", "Case files"],
  ["trials", "Mock courtroom"],
  ["analytics", "Practice analytics"],
  ["settings", "Settings"],
];
function Shell({ page, children }) {
  const health = useLoad("/api/health");
  const [menu, setMenu] = useState(false);
  useEffect(() => setMenu(false), [page]);
  return (
    <div className="shell">
      <aside className={"sidebar " + (menu ? "open" : "")}>
        <a className="wordmark" href="#">
          cian<span>legal.</span>
          <sup>ai</sup>
        </a>
        <div className="side-label">Workspace</div>
        <nav>
          {tabs.map(([key, name]) => (
            <a
              key={key}
              className={page === key ? "active" : ""}
              href={"#" + key}
            >
              {name}
              <span>{page === key ? "→" : ""}</span>
            </a>
          ))}
        </nav>
        <div className="side-end">
          <span className={"dot " + (health.data ? "online" : "")} />
          {health.data
            ? "Backend connected"
            : health.busy
              ? "Connecting…"
              : "Backend unavailable"}
          <a href="#">← Home</a>
        </div>
      </aside>
      <div className="main">
        <div className="topbar">
          <button className="mobile link" onClick={() => setMenu(!menu)}>
            Menu
          </button>
          <span>Cian Legal / {tabs.find((t) => t[0] === page)?.[1]}</span>
          <span className="right">Indian law</span>
        </div>
        <main key={page} className="content enter">
          {children}
        </main>
        <footer>
          Educational and research aid · Verify original authorities and current
          law.
        </footer>
      </div>
    </div>
  );
}
function Dashboard() {
  const h = useLoad("/api/health"),
    w = useLoad("/api/workspaces"),
    r = useLoad("/api/history"),
    t = useLoad("/api/trial/history");
  return (
    <>
      <Header
        title="Your workspace"
        description="Research, prepare and practice."
        action={<Button onClick={() => go("research")}>New research →</Button>}
      />
      <div className="stats">
        {[
          ["Indexed documents", h.data?.indexed_documents],
          ["Case files", w.data?.length],
          ["Saved research", r.data?.length],
          ["Practice sessions", t.data?.length],
        ].map(([k, v]) => (
          <div key={k}>
            <span>{k}</span>
            <strong>{v ?? "—"}</strong>
          </div>
        ))}
      </div>
      {[h, w, r, t].map((x, i) => (
        <Message key={i} state={x} />
      ))}
      <div className="split">
        <section>
          <h2>Recent research</h2>
          {r.data?.length ? (
            r.data.slice(0, 5).map((x) => (
              <button
                key={x.id}
                className="rowlink"
                onClick={() => go("research", x.id)}
              >
                <span>
                  {x.question}
                  <small>{domainLabel(x.domain)}</small>
                </span>
                →
              </button>
            ))
          ) : (
            <Empty>No research yet.</Empty>
          )}
        </section>
        <section>
          <h2>Case files</h2>
          {w.data?.length ? (
            w.data.slice(0, 5).map((x) => (
              <button
                key={x.id}
                className="rowlink"
                onClick={() => go("cases", x.id)}
              >
                <span>
                  {x.title}
                  <small>{domainLabel(x.domain)}</small>
                </span>
                →
              </button>
            ))
          ) : (
            <Empty>
              Create a case file to connect your research to mock trials.
            </Empty>
          )}
          <Button secondary onClick={() => go("cases")}>
            View case files
          </Button>
        </section>
      </div>
    </>
  );
}
function Research({ id }) {
  const history = useLoad("/api/history"),
    work = useLoad("/api/workspaces"),
    a = useAction();
  const [question, setQuestion] = useState(() => {
      const q = sessionStorage.getItem("cian-question") || "";
      sessionStorage.removeItem("cian-question");
      return q;
    }),
    [domain, setDomain] = useState("criminal"),
    [workspace, setWorkspace] = useState(""),
    [result, setResult] = useState(null),
    [passages, setPassages] = useState(null),
    [feedback, setFeedback] = useState(""),
    [memory, setMemory] = useState(null);
  useEffect(() => {
    if (id && history.data) {
      const x = history.data.find((r) => r.id === id);
      if (x) {
        setQuestion(x.question);
        setDomain(x.domain);
        setWorkspace("");
        setResult(x.response);
        setPassages(null);
      }
    }
  }, [id, history.data]);
  const submit = (e, search = false) => {
    e.preventDefault();
    a.run(async () => {
      if (search) {
        setPassages(await api("/api/search?" + qs({ q: question, domain })));
        setResult(null);
      } else {
        const d = await api("/api/research", "POST", {
          question,
          domain,
          workspace_id: workspace || null,
        });
        setResult(d);
        setPassages(null);
        history.refresh();
      }
    });
  };
  const save = (doc) =>
    a.run(async () => {
      if (!workspace)
        throw Error("Select a case file above before saving sources.");
      await api("/api/workspaces/" + workspace + "/bookmarks", "POST", {
        document_id: doc,
      });
    }, "Source saved to case.");
  return (
    <>
      <Header
        title="Legal research"
        description="Search indexed authorities, or generate a source-linked brief."
      />
      <form className="searchform" onSubmit={submit}>
        <div className="formrow">
          <Domain
            value={domain}
            onChange={(v) => {
              setDomain(v);
              setWorkspace("");
              setResult(null);
              setPassages(null);
            }}
          />
          <select
            aria-label="Case file"
            value={workspace}
            onChange={(e) => setWorkspace(e.target.value)}
          >
            <option value="">No case file</option>
            {work.data
              ?.filter((x) => x.domain === domain)
              .map((x) => (
                <option key={x.id} value={x.id}>
                  {x.title}
                </option>
              ))}
          </select>
        </div>
        <Field label="Research question">
          <textarea
            required
            minLength={3}
            maxLength={6000}
            rows={4}
            placeholder="What legal question are you investigating?"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
          />
        </Field>
        <div className="actions">
          <Button disabled={a.busy}>Generate research brief →</Button>
          <Button
            secondary
            type="button"
            disabled={a.busy || question.trim().length < 2}
            onClick={(e) => submit(e, true)}
          >
            Search passages only
          </Button>
        </div>
      </form>
      <Message state={a} />
      <Message state={work} />
      {passages && (
        <section>
          <h2>Retrieved passages</h2>
          {passages.length ? (
            passages.map((s) => <Source key={s.chunk_id} s={s} onSave={save} />)
          ) : (
            <Empty>No matching passages.</Empty>
          )}
        </section>
      )}
      {result && (
        <div className="split research-result">
          <section>
            <h2>Research brief</h2>
            <p className="muted">
              {result.message || format(result.status)} · Memory:{" "}
              {format(result.memory_status)}
            </p>
            {result.findings?.map((f, i) => (
              <article key={i} className="finding">
                <small>
                  {format(f.stance)} · Sources {f.chunk_ids.join(", ")}
                </small>
                <p>{f.text}</p>
              </article>
            ))}
            {!result.findings?.length && (
              <Empty>No supported findings were returned.</Empty>
            )}
            <p>{result.limitations}</p>
            <small>{result.notice}</small>
            {result.research_id && (
              <div className="actions">
                <button
                  className="link"
                  onClick={() =>
                    a.run(() =>
                      download(
                        "/api/research/" + result.research_id + "/export",
                        "research.md",
                      ),
                    )
                  }
                >
                  Export Markdown ↓
                </button>
                <button
                  className="link"
                  onClick={() =>
                    a.run(() =>
                      download(
                        "/api/research/" + result.research_id + "/pdf",
                        "research.pdf",
                      ),
                    )
                  }
                >
                  Export PDF ↓
                </button>
                {workspace && (
                  <button
                    className="link"
                    onClick={() =>
                      a.run(
                        () =>
                          api(
                            "/api/workspaces/" + workspace + "/research",
                            "POST",
                            { research_id: result.research_id },
                          ),
                        "Research linked.",
                      )
                    }
                  >
                    Link to case +
                  </button>
                )}
              </div>
            )}
            <form
              onSubmit={(e) => {
                e.preventDefault();
                a.run(async () => {
                  await api("/api/feedback", "POST", {
                    domain,
                    research_id: result.research_id || null,
                    correction: feedback,
                  });
                  setFeedback("");
                }, "Feedback saved.");
              }}
            >
              <Field label="Suggest a correction">
                <textarea
                  value={feedback}
                  onChange={(e) => setFeedback(e.target.value)}
                  required
                  minLength={3}
                  maxLength={3000}
                />
              </Field>
              <Button secondary disabled={a.busy}>
                Submit feedback
              </Button>
            </form>
          </section>
          <section>
            <h2>Source passages</h2>
            {result.sources?.map((s) => (
              <Source key={s.chunk_id} s={s} onSave={save} />
            ))}
          </section>
        </div>
      )}
      <details className="section">
        <summary>Hindsight memory tools</summary>
        <div className="actions">
          <Button
            secondary
            disabled={a.busy || question.length < 2}
            onClick={() =>
              a.run(async () =>
                setMemory(
                  await api("/api/memory?" + qs({ q: question, domain })),
                ),
              )
            }
          >
            Recall memory
          </Button>
          <Button
            secondary
            disabled={a.busy || question.length < 3}
            onClick={() =>
              a.run(async () =>
                setMemory(
                  await api("/api/memory/reflect", "POST", {
                    question,
                    domain,
                  }),
                ),
              )
            }
          >
            Reflect
          </Button>
        </div>
        {memory && <pre>{JSON.stringify(memory, null, 2)}</pre>}
      </details>
      <section className="section">
        <h2>Research history</h2>
        <Message state={history} />
        {history.data?.map((x) => (
          <button
            className="rowlink"
            key={x.id}
            onClick={() => go("research", x.id)}
          >
            <span>
              {x.question}
              <small>{domainLabel(x.domain)}</small>
            </span>
            →
          </button>
        ))}
      </section>
    </>
  );
}
function Library() {
  const [kind, setKind] = useState("cases"),
    [domain, setDomain] = useState("criminal"),
    [q, setQ] = useState(""),
    [filter, setFilter] = useState(""),
    [offset, setOffset] = useState(0),
    [ws, setWs] = useState(""),
    [upload, setUpload] = useState(false);
  const list = useLoad(
      "/api/" +
        kind +
        "?" +
        qs({
          q: filter,
          domain: kind === "catalogue" ? null : domain,
          limit: 25,
          offset,
        }),
    ),
    work = useLoad("/api/workspaces"),
    a = useAction();
  return (
    <>
      <Header
        title="Legal library"
        description="Browse indexed judgments, statutes and catalogue metadata."
        action={
          <Button secondary onClick={() => setUpload(!upload)}>
            Import PDF +
          </Button>
        }
      />
      {upload && (
        <form
          className="panel"
          onSubmit={(e) => {
            e.preventDefault();
            const form = new FormData(e.currentTarget);
            if (!form.get("year")) form.delete("year");
            if (!form.get("source_url")) form.delete("source_url");
            a.run(async () => {
              await api("/api/upload", "POST", form);
              list.refresh();
              setUpload(false);
            }, "Document imported.");
          }}
        >
          <div className="formrow">
            <Field label="Title">
              <input name="title" required maxLength={300} />
            </Field>
            <Field label="Domain">
              <select name="domain">
                <option value="criminal">Criminal law</option>
                <option value="family">Family law</option>
              </select>
            </Field>
            <Field label="Type">
              <select name="kind">
                <option value="judgment">Judgment</option>
                <option value="statute">Statute</option>
              </select>
            </Field>
          </div>
          <div className="formrow">
            <Field label="Court">
              <input name="court" />
            </Field>
            <Field label="Year">
              <input name="year" type="number" />
            </Field>
            <Field label="Citation">
              <input name="citation" />
            </Field>
          </div>
          <Field label="Original source URL">
            <input name="source_url" type="url" />
          </Field>
          <Field label="PDF">
            <input
              name="file"
              type="file"
              accept=".pdf,application/pdf"
              required
            />
          </Field>
          <Button disabled={a.busy}>Import document</Button>
        </form>
      )}
      <div className="tabstrip">
        {[
          ["cases", "Judgments"],
          ["statutes", "Statutes"],
          ["catalogue", "Catalogue"],
        ].map(([k, label]) => (
          <button
            key={k}
            className={kind === k ? "selected" : ""}
            onClick={() => {
              setKind(k);
              setOffset(0);
            }}
          >
            {label}
          </button>
        ))}
      </div>
      <form
        className="formrow"
        onSubmit={(e) => {
          e.preventDefault();
          setOffset(0);
          setFilter(q);
        }}
      >
        {kind !== "catalogue" && (
          <Domain
            value={domain}
            onChange={(v) => {
              setDomain(v);
              setOffset(0);
              setWs("");
            }}
          />
        )}
        <input
          aria-label="Search titles and citations"
          placeholder="Search by name or citation"
          value={q}
          maxLength={300}
          onChange={(e) => setQ(e.target.value)}
        />
        <Button>Search</Button>
      </form>
      {kind !== "catalogue" && (
        <select
          aria-label="Save into case file"
          value={ws}
          onChange={(e) => setWs(e.target.value)}
        >
          <option value="">Select case file to save documents</option>
          {work.data
            ?.filter((x) => x.domain === domain)
            .map((x) => (
              <option key={x.id} value={x.id}>
                {x.title}
              </option>
            ))}
        </select>
      )}
      <Message state={list} />
      <Message state={a} />
      {list.data?.map((s) => (
        <Source
          key={s.id}
          s={s}
          onSave={
            ws && kind !== "catalogue"
              ? (doc) =>
                  a.run(
                    () =>
                      api("/api/workspaces/" + ws + "/bookmarks", "POST", {
                        document_id: doc,
                      }),
                    "Saved to case.",
                  )
              : null
          }
        />
      ))}
      {list.data?.length === 0 && (
        <Empty>No matching records in this collection.</Empty>
      )}
      <div className="actions">
        <Button
          secondary
          disabled={!offset}
          onClick={() => setOffset(Math.max(0, offset - 25))}
        >
          Previous
        </Button>
        <span>
          {offset + 1}–{offset + (list.data?.length || 0)}
        </span>
        <Button
          secondary
          disabled={(list.data?.length || 0) < 25}
          onClick={() => setOffset(offset + 25)}
        >
          Next
        </Button>
      </div>
    </>
  );
}
function Cases({ id }) {
  const list = useLoad("/api/workspaces"),
    detail = useLoad(id ? "/api/workspaces/" + id : null),
    a = useAction();
  const [creating, setCreating] = useState(false),
    [title, setTitle] = useState(""),
    [domain, setDomain] = useState("criminal"),
    [facts, setFacts] = useState(""),
    [note, setNote] = useState(""),
    [arg, setArg] = useState(""),
    [exhibit, setExhibit] = useState(null);
  const ws = detail.data;
  const post = (suffix, body, msg) =>
    a.run(async () => {
      await api("/api/workspaces/" + id + suffix, "POST", body);
      detail.refresh();
    }, msg);
  if (id)
    return (
      <>
        <Header
          title={ws?.title || "Case file"}
          description={ws && domainLabel(ws.domain)}
          action={
            <Button secondary onClick={() => go("cases")}>
              ← All cases
            </Button>
          }
        />
        <Message state={detail} />
        <Message state={a} />
        {ws && (
          <>
            <div className="actions">
              <Button onClick={() => go("trials", "workspace-" + id)}>
                Practice this case →
              </Button>
              <Button
                secondary
                onClick={() =>
                  a.run(() =>
                    download(
                      "/api/workspaces/" + id + "/export",
                      "case-file.json",
                    ),
                  )
                }
              >
                Export case ↓
              </Button>
            </div>
            <section className="section">
              <h2>Case facts</h2>
              <p className="preserve">{ws.facts}</p>
            </section>
            <div className="split">
              <section>
                <h2>Research & authorities</h2>
                {ws.research?.map((r) => (
                  <button
                    key={r.id}
                    className="rowlink"
                    onClick={() => go("research", r.id)}
                  >
                    {r.question} →
                  </button>
                ))}
                {ws.bookmarks?.map((b) => (
                  <div key={b.document_id}>
                    <Source s={{ ...b, id: b.document_id }} />
                    <button
                      className="link"
                      onClick={() =>
                        a.run(async () => {
                          await api(
                            "/api/workspaces/" +
                              id +
                              "/bookmarks/" +
                              b.document_id,
                            "DELETE",
                          );
                          detail.refresh();
                        }, "Bookmark removed.")
                      }
                    >
                      Remove bookmark
                    </button>
                  </div>
                ))}
                {!ws.research?.length && !ws.bookmarks?.length && (
                  <Empty>
                    Link research or save authorities from the library.
                  </Empty>
                )}
              </section>
              <section>
                <h2>Notes & exhibits</h2>
                {ws.notes?.map((n) => (
                  <p className="finding preserve" key={n.id}>
                    {n.text}
                  </p>
                ))}
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    a.run(async () => {
                      await api("/api/workspaces/" + id + "/notes", "POST", {
                        text: note,
                      });
                      setNote("");
                      detail.refresh();
                    }, "Note saved.");
                  }}
                >
                  <Field label="Add note">
                    <textarea
                      required
                      maxLength={6000}
                      value={note}
                      onChange={(e) => setNote(e.target.value)}
                    />
                  </Field>
                  <Button secondary disabled={a.busy}>
                    Save note
                  </Button>
                </form>
                {ws.exhibits?.map((x) => (
                  <button
                    key={x.id}
                    className="rowlink"
                    onClick={() =>
                      a.run(async () =>
                        setExhibit(
                          await api(
                            "/api/workspaces/" + id + "/exhibits/" + x.id,
                          ),
                        ),
                      )
                    }
                  >
                    {x.title} →
                  </button>
                ))}
                {exhibit && (
                  <details open>
                    <summary>{exhibit.title}</summary>
                    <p className="preserve">{exhibit.text}</p>
                  </details>
                )}
                <form
                  className="section"
                  onSubmit={(e) => {
                    e.preventDefault();
                    const data = new FormData(e.currentTarget);
                    post("/exhibits", data, "Exhibit imported.");
                  }}
                >
                  <Field label="Exhibit title">
                    <input name="title" required maxLength={200} />
                  </Field>
                  <Field label="PDF exhibit">
                    <input name="file" type="file" accept=".pdf" required />
                  </Field>
                  <Button secondary disabled={a.busy}>
                    Upload exhibit
                  </Button>
                </form>
              </section>
            </div>
            <section className="section">
              <h2>Argument stress test</h2>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  post("/stress-test", { text: arg }, "Stress test saved.");
                }}
              >
                <Field label="Argument to challenge">
                  <textarea
                    value={arg}
                    onChange={(e) => setArg(e.target.value)}
                    maxLength={6000}
                    required
                  />
                </Field>
                <Button disabled={a.busy}>Stress-test argument</Button>
              </form>
              {ws.stress_reports?.map((report) => (
                <div key={report.id} className="panel">
                  <small>{report.report.notice}</small>
                  {report.report.nodes
                    ?.filter((n) => n.type === "claim")
                    .map((n) => (
                      <div className="finding" key={n.id}>
                        <span className="micro">{n.assessment}</span>
                        <h3>{n.text}</h3>
                        <p>{n.challenge}</p>
                        {report.report.edges
                          ?.filter((e) => e.from === n.id)
                          .map((e) => {
                            const src = report.report.nodes.find(
                              (s) => s.id === e.to,
                            )?.source;
                            return src && <Source key={e.to} s={src} />;
                          })}
                      </div>
                    ))}
                  {report.report.research_questions?.map((x, i) => (
                    <button
                      key={i}
                      className="rowlink"
                      onClick={() => {
                        sessionStorage.setItem("cian-question", x);
                        go("research");
                      }}
                    >
                      {x} →
                    </button>
                  ))}
                </div>
              ))}
            </section>
            <section>
              <h2>Practice sessions</h2>
              {ws.trials?.map((t) => (
                <button
                  key={t.id}
                  className="rowlink"
                  onClick={() => go("trials", t.id)}
                >
                  {format(t.mode)} · {t.status} · {t.created_at} →
                </button>
              ))}
            </section>
          </>
        )}
      </>
    );
  return (
    <>
      <Header
        title="Case files"
        description="Organize the material you will take into the courtroom."
        action={
          <Button onClick={() => setCreating(!creating)}>Create case +</Button>
        }
      />
      {creating && (
        <form
          className="panel"
          onSubmit={(e) => {
            e.preventDefault();
            a.run(async () => {
              const r = await api("/api/workspaces", "POST", {
                title,
                domain,
                facts,
              });
              go("cases", r.id);
            });
          }}
        >
          <Field label="Case title">
            <input
              required
              maxLength={200}
              value={title}
              onChange={(e) => setTitle(e.target.value)}
            />
          </Field>
          <Field label="Domain">
            <Domain value={domain} onChange={setDomain} />
          </Field>
          <Field label="Case facts">
            <textarea
              required
              maxLength={12000}
              rows={5}
              value={facts}
              onChange={(e) => setFacts(e.target.value)}
            />
          </Field>
          <Button disabled={a.busy}>Create case file</Button>
        </form>
      )}
      <Message state={a} />
      <Message state={list} />
      {list.data?.map((x) => (
        <button
          className="rowlink"
          key={x.id}
          onClick={() => go("cases", x.id)}
        >
          <span>
            {x.title}
            <small>
              {domainLabel(x.domain)} · {x.created_at}
            </small>
          </span>
          →
        </button>
      ))}
      {list.data?.length === 0 && <Empty>No case files yet.</Empty>}
    </>
  );
}
function Report({ report }) {
  return (
    <section className="panel">
      <h2>Advocacy report</h2>
      <div className="score">
        {report.overall}
        <small>/100 overall</small>
      </div>
      {Object.entries(report.scores || {}).map(([k, v]) => (
        <div className="barrow" key={k}>
          <span>{format(k)}</span>
          <div className="bar">
            <i style={{ width: v + "%" }} />
          </div>
          <strong>{v}</strong>
        </div>
      ))}
      {["strengths", "improvements", "research_questions"].map((k) => (
        <div key={k}>
          <h3>{format(k)}</h3>
          <ul>
            {report[k]?.map((v, i) => (
              <li key={i}>{v}</li>
            ))}
          </ul>
        </div>
      ))}
      {report.historical_judgment && <Source s={report.historical_judgment} />}
      <p>{report.historical_comparison?.text}</p>
      {report.historical_comparison?.sources?.map((s) => (
        <Source s={s} key={s.chunk_id} />
      ))}
      <small>{report.notice}</small>
    </section>
  );
}
function Trials({ id }) {
  const initial = id?.startsWith("workspace-") ? id.slice(10) : "";
  const trialId = id && !initial ? id : null;
  const history = useLoad("/api/trial/history"),
    work = useLoad("/api/workspaces"),
    replays = useLoad("/api/trial/replays"),
    loaded = useLoad(trialId ? "/api/trial/" + trialId : null),
    a = useAction();
  const [mode, setMode] = useState(initial ? "research" : "custom"),
    [workspace, setWorkspace] = useState(initial),
    [replay, setReplay] = useState(""),
    [domain, setDomain] = useState("criminal"),
    [side, setSide] = useState("applicant"),
    [facts, setFacts] = useState(""),
    [witness, setWitness] = useState(""),
    [rounds, setRounds] = useState(5),
    [trial, setTrial] = useState(null),
    [event, setEvent] = useState("argue"),
    [argument, setArgument] = useState(""),
    [query, setQuery] = useState(""),
    [sources, setSources] = useState([]),
    [selected, setSelected] = useState([]),
    [retain, setRetain] = useState(false);
  useEffect(() => {
    setTrial(loaded.data);
    setSources([]);
    setSelected([]);
    setArgument("");
  }, [loaded.data]);
  const start = (e) => {
    e.preventDefault();
    a.run(async () => {
      const data = await api("/api/trial/start", "POST", {
        mode,
        side,
        max_rounds: Number(rounds),
        witness_statement: witness || null,
        ...(mode === "custom"
          ? { domain, facts }
          : mode === "research"
            ? { workspace_id: workspace }
            : { replay_id: replay }),
      });
      go("trials", data.id);
    });
  };
  const current = trial;
  if (trialId)
    return (
      <>
        <Header
          title="Mock courtroom"
          description={
            current &&
            domainLabel(current.domain) +
              " · " +
              format(current.side) +
              " · " +
              format(current.mode)
          }
          action={
            <Button secondary onClick={() => go("trials")}>
              ← Sessions
            </Button>
          }
        />
        <Message state={loaded} />
        <Message state={a} />
        {current && (
          <>
            <div className="hearing-status">
              <span>{format(current.status)}</span>
              <span>
                Round {current.round} of {current.max_rounds}
              </span>
            </div>
            <details>
              <summary>Case facts and research record</summary>
              <p className="preserve">{current.facts}</p>
              {current.research_questions?.map((q, i) => (
                <p key={i}>{q}</p>
              ))}
              <p>
                Linked research passages:{" "}
                {current.resources?.research_chunk_ids?.join(", ") || "None"}
              </p>
              <p>
                Notes: {current.resources?.notes?.length || 0} · Exhibits:{" "}
                {current.resources?.exhibits?.length || 0}
              </p>
            </details>
            <div className="split court">
              <section>
                <h2>Hearing transcript</h2>
                {current.transcript?.map((m) => (
                  <article className={"speech " + m.role} key={m.id}>
                    <div className="micro">
                      {m.role === "user"
                        ? "You · " + format(m.event)
                        : format(m.role)}
                    </div>
                    <p className="preserve">{m.text}</p>
                    {m.sources?.map((s) => (
                      <details key={s.chunk_id}>
                        <summary>
                          {s.title} · p. {s.page}
                        </summary>
                        <Source s={s} />
                      </details>
                    ))}
                  </article>
                ))}
                {current.status === "active" && (
                  <>
                    <form
                      onSubmit={(e) => {
                        e.preventDefault();
                        a.run(async () => {
                          setTrial(
                            await api("/api/trial/" + event, "POST", {
                              trial_id: current.id,
                              text: argument,
                              chunk_ids: selected,
                            }),
                          );
                          setArgument("");
                          setSelected([]);
                        });
                      }}
                    >
                      <select
                        aria-label="Courtroom action"
                        value={event}
                        onChange={(e) => setEvent(e.target.value)}
                      >
                        <option value="argue">Submit argument</option>
                        <option value="objection">Raise objection</option>
                        <option value="witness">
                          Question fictional witness
                        </option>
                      </select>
                      <Field label="Your submission">
                        <textarea
                          required
                          maxLength={6000}
                          rows={5}
                          value={argument}
                          onChange={(e) => setArgument(e.target.value)}
                        />
                      </Field>
                      <Button
                        disabled={a.busy || current.round >= current.max_rounds}
                      >
                        Submit →
                      </Button>
                    </form>
                    <div className="section">
                      <label className="check">
                        <input
                          type="checkbox"
                          checked={retain}
                          onChange={(e) => setRetain(e.target.checked)}
                        />{" "}
                        Retain rubric feedback in Hindsight
                      </label>
                      <Button
                        secondary
                        disabled={
                          a.busy ||
                          !current.transcript?.some((x) => x.role === "user")
                        }
                        onClick={() =>
                          a.run(async () =>
                            setTrial(
                              await api("/api/trial/finish", "POST", {
                                trial_id: current.id,
                                retain_feedback: retain,
                              }),
                            ),
                          )
                        }
                      >
                        Finish & get report
                      </Button>
                    </div>
                  </>
                )}
              </section>
              <section>
                <h2>Evidence desk</h2>
                <form
                  className="formrow"
                  onSubmit={(e) => {
                    e.preventDefault();
                    a.run(async () =>
                      setSources(
                        await api(
                          "/api/trial/" +
                            current.id +
                            "/search?" +
                            qs({ q: query }),
                        ),
                      ),
                    );
                  }}
                >
                  <input
                    aria-label="Find trial evidence"
                    required
                    minLength={2}
                    maxLength={2000}
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                    placeholder="Search authorities"
                  />
                  <Button secondary disabled={a.busy}>
                    Search
                  </Button>
                </form>
                <p className="muted">{selected.length} selected passage(s)</p>
                {sources.map((s) => (
                  <Source
                    key={s.chunk_id}
                    s={s}
                    select
                    checked={selected.includes(s.chunk_id)}
                    onSelect={() =>
                      setSelected((x) =>
                        x.includes(s.chunk_id)
                          ? x.filter((i) => i !== s.chunk_id)
                          : x.length < 12
                            ? [...x, s.chunk_id]
                            : x,
                      )
                    }
                  />
                ))}
              </section>
            </div>
            {current.report && <Report report={current.report} />}
            <small>{current.notice}</small>
          </>
        )}
      </>
    );
  return (
    <>
      <Header
        title="Mock courtroom"
        description="Practice advocacy through a simulated Indian legal hearing."
      />
      <form className="panel" onSubmit={start}>
        <div className="tabstrip">
          {[
            ["custom", "Custom case"],
            ["research", "From case file"],
            ["replay", "Blind replay"],
          ].map(([k, v]) => (
            <button
              type="button"
              className={mode === k ? "selected" : ""}
              key={k}
              onClick={() => setMode(k)}
            >
              {v}
            </button>
          ))}
        </div>
        {mode === "custom" ? (
          <>
            <Field label="Legal domain">
              <Domain value={domain} onChange={setDomain} />
            </Field>
            <Field label="Fictional case facts">
              <textarea
                required
                maxLength={12000}
                rows={6}
                value={facts}
                onChange={(e) => setFacts(e.target.value)}
              />
            </Field>
          </>
        ) : mode === "research" ? (
          <Field label="Case file">
            <select
              required
              value={workspace}
              onChange={(e) => setWorkspace(e.target.value)}
            >
              <option value="">Select case</option>
              {work.data?.map((w) => (
                <option value={w.id} key={w.id}>
                  {w.title}
                </option>
              ))}
            </select>
          </Field>
        ) : (
          <Field label="Historical replay">
            <select
              required
              value={replay}
              onChange={(e) => setReplay(e.target.value)}
            >
              <option value="">Select replay</option>
              {replays.data?.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.title}
                </option>
              ))}
            </select>
            {replays.data?.length === 0 && (
              <small>No curated replays yet.</small>
            )}
          </Field>
        )}
        <div className="formrow">
          <Field label="Your side">
            <select value={side} onChange={(e) => setSide(e.target.value)}>
              <option value="applicant">Applicant</option>
              <option value="respondent">Respondent</option>
            </select>
          </Field>
          <Field label="Maximum rounds">
            <input
              type="number"
              min={1}
              max={15}
              required
              value={rounds}
              onChange={(e) => setRounds(e.target.value)}
            />
          </Field>
        </div>
        <Field label="Fictional witness statement (optional)">
          <textarea
            value={witness}
            maxLength={5000}
            onChange={(e) => setWitness(e.target.value)}
          />
        </Field>
        <Button disabled={a.busy}>Enter courtroom →</Button>
      </form>
      <Message state={a} />
      <Message state={work} />
      <Message state={replays} />
      <section className="section">
        <h2>Previous hearings</h2>
        <Message state={history} />
        {history.data?.map((t) => (
          <button
            key={t.id}
            className="rowlink"
            onClick={() => go("trials", t.id)}
          >
            <span>
              {domainLabel(t.domain)} · {format(t.mode)}
              <small>
                {t.status} · Round {t.round}/{t.max_rounds} · {t.created_at}
              </small>
            </span>
            →
          </button>
        ))}
        {history.data?.length === 0 && <Empty>No hearings yet.</Empty>}
      </section>
    </>
  );
}
function Analytics() {
  const [domain, setDomain] = useState("");
  const d = useLoad("/api/trial/analytics?" + qs({ domain }));
  return (
    <>
      <Header
        title="Practice analytics"
        description="Review the rubric scores from completed simulations."
      />
      <select
        aria-label="Filter analytics"
        value={domain}
        onChange={(e) => setDomain(e.target.value)}
      >
        <option value="">All domains</option>
        <option value="criminal">Criminal law</option>
        <option value="family">Family law</option>
      </select>
      <Message state={d} />
      {d.data?.length ? (
        <>
          <div className="panel">
            <h2>Overall score over time</h2>
            <div className="chart">
              {d.data.map((x, i) => (
                <button
                  key={x.trial_id}
                  title={x.created_at + " · " + x.overall}
                  onClick={() => go("trials", x.trial_id)}
                >
                  <span>{x.overall}</span>
                  <i style={{ height: x.overall + "%" }} />
                  <small>{i + 1}</small>
                </button>
              ))}
            </div>
          </div>
          {d.data
            .slice()
            .reverse()
            .map((x) => (
              <div key={x.trial_id} className="panel">
                <button
                  className="rowlink"
                  onClick={() => go("trials", x.trial_id)}
                >
                  {domainLabel(x.domain)} · {x.created_at} →
                </button>
                {Object.entries(x.scores).map(([k, v]) => (
                  <div className="barrow" key={k}>
                    <span>{format(k)}</span>
                    <div className="bar">
                      <i style={{ width: v + "%" }} />
                    </div>
                    <strong>{v}</strong>
                  </div>
                ))}
              </div>
            ))}
        </>
      ) : (
        d.data && <Empty>Finish a mock trial to see your scores here.</Empty>
      )}
    </>
  );
}
function Settings() {
  const health = useLoad("/api/health");
  const [token, setToken] = useState(
    sessionStorage.getItem("cian-token") || "",
  );
  return (
    <>
      <Header
        title="Settings"
        description="Local backend connection and session access."
      />
      <div className="panel">
        <h2>API connection</h2>
        <p>{base || "Same-origin / Vite proxy → localhost:8000"}</p>
        <Message state={health} />
        {health.data && (
          <p>
            {health.data.indexed_documents} indexed documents · Hindsight{" "}
            {health.data.memory_enabled ? "enabled" : "disabled"}
          </p>
        )}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (token) sessionStorage.setItem("cian-token", token);
            else sessionStorage.removeItem("cian-token");
            location.reload();
          }}
        >
          <Field label="Optional local API token (stored in this browser session)">
            <input
              type="password"
              value={token}
              onChange={(e) => setToken(e.target.value)}
              autoComplete="off"
            />
          </Field>
          <Button>Save & reconnect</Button>
        </form>
        <p className="muted">
          Keep Gemini and Hindsight API keys in the backend .env, never in the
          frontend.
        </p>
      </div>
    </>
  );
}
function App() {
  const [r, setR] = useState(route);
  useEffect(() => {
    const change = () => {
      setR(route());
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", change);
    return () => window.removeEventListener("hashchange", change);
  }, []);
  const [page, id] = r;
  const Component = {
    dashboard: Dashboard,
    research: Research,
    library: Library,
    cases: Cases,
    trials: Trials,
    analytics: Analytics,
    settings: Settings,
  }[page];
  return Component ? (
    <Shell page={page}>
      <Component key={page + ":" + (id || "")} id={id} />
    </Shell>
  ) : (
    <Home />
  );
}
createRoot(document.getElementById("root")).render(<App />);
