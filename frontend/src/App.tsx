import { useState } from "react";
import { Activity, BookOpen, Braces, CircleHelp, Code2, Gauge, Info, Layers, Network, Route, ShieldCheck, Sliders } from "lucide-react";
import ApiExplorer from "./ApiExplorer";
import Knowledge from "./Knowledge";
import Planner from "./Planner";
import Quiz from "./Quiz";
import BookLink from "./BookLink";
import Scaling from "./Scaling";
import Topology from "./Topology";
import Traces from "./Traces";

const workspacePages = ["Deployment Planner", "Cluster Topology", "Scaling Simulator", "Traces & Metrics"];
const knowledgePages = ["About this Project", "From the Book", "Code Explained", "Tools & Frameworks", "Term Glossary", "API Explorer"];
const pageIcons: Record<string, typeof Info> = {
  "Deployment Planner": Route,
  "Cluster Topology": Network,
  "Scaling Simulator": Sliders,
  "Traces & Metrics": Activity,
  "About this Project": Info,
  "Code Explained": Code2,
  "Tools & Frameworks": Layers,
  "Term Glossary": BookOpen,
  "API Explorer": Braces,
  "Check My Understanding": CircleHelp,
};

export default function App() {
  const [page, setPage] = useState("Deployment Planner");
  const [module, setModule] = useState("policy");

  const nav = (label: string, sub = false) => {
    const Icon = pageIcons[label] ?? Info;
    return (
      <button key={label} className={`nav-item ${page === label ? "active" : ""} ${sub ? "sub" : ""}`}
        aria-current={page === label ? "page" : undefined} onClick={() => setPage(label)}>
        <Icon size={17} /><span>{label}</span>{page === label && <span className="nav-indicator" />}
      </button>
    );
  };

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand"><div className="brand-icon"><ShieldCheck size={23} /></div><div>AGENT<span>ENGINEERING LABS</span></div></div>
        <div className="project-switch"><span className="project-icon">43</span><div>Kubernetes deployment<small>Volume 05 / Project 43</small></div></div>
        <nav aria-label="Main navigation">
          <span className="nav-label">WORKSPACE</span>
          {workspacePages.map((label) => nav(label))}
          <span className="nav-label knowledge-label"><BookOpen size={13} /> KNOWLEDGE BASE</span>
          {knowledgePages.map((label) => nav(label, true))}
        </nav>
        <div className="sidebar-bottom">
          {nav("Check My Understanding")}
          <div className="environment"><span className="connection-dot online" />
            <div>Fixture cluster<small>Manifests only; no live Kubernetes</small></div>
          </div>
        </div>
      </aside>
      <div className="main-shell">
        <header className="topbar">
          <div>Projects / <span>P43</span> / <strong>{page}</strong></div>
          <span className="top-label"><Gauge size={14} /> Deny by default</span>
        </header>
        <main>
          {page === "Deployment Planner" && <Planner />}
          {page === "Cluster Topology" && <Topology />}
          {page === "Scaling Simulator" && <Scaling />}
          {page === "Traces & Metrics" && <Traces />}
          {["About this Project", "Term Glossary", "Tools & Frameworks", "Code Explained"].includes(page) && (
            <Knowledge page={page} module={module} setModule={setModule} />
          )}
          {page === "API Explorer" && <ApiExplorer />}
          {page === "From the Book" && <BookLink />}
        {page === "Check My Understanding" && <Quiz />}
        </main>
      </div>
    </div>
  );
}
