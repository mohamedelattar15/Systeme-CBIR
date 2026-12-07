import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { ScanLine } from "lucide-react";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Navigate, NavLink, Route, Routes } from "react-router-dom";
import { SearchPage } from "./features/search/SearchPage";
import { EvaluationPage } from "./features/evaluation/EvaluationPage";
import { ExperimentsPage } from "./features/experiments/ExperimentsPage";
import { AboutPage } from "./features/about/AboutPage";
import "./styles.css";

const client = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: 300_000 } } });

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={client}>
      <BrowserRouter>
        <a className="skip-link" href="#main-content">Aller au contenu</a>
        <header className="site-header">
          <div className="shell topbar">
            <NavLink className="brand" to="/"><ScanLine size={22} aria-hidden="true" /> Formes</NavLink>
            <nav aria-label="Navigation principale">
              <NavLink to="/" end>Recherche</NavLink>
              <NavLink to="/evaluation">Évaluation</NavLink>
              <NavLink to="/experiments">Expériences</NavLink>
              <NavLink to="/about">À propos</NavLink>
            </nav>
          </div>
        </header>
        <main className="shell" id="main-content" tabIndex={-1}>
          <Routes>
            <Route path="/" element={<SearchPage />} />
            <Route path="/evaluation" element={<EvaluationPage />} />
            <Route path="/experiments" element={<ExperimentsPage />} />
            <Route path="/about" element={<AboutPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </main>
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
);
