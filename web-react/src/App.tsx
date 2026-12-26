import { lazy, Suspense, useEffect, useState } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { loadLab } from "./lib/data";
import type { LabBundle } from "./lib/types";

const OverviewPage = lazy(() => import("./pages/OverviewPage"));
const MapPage = lazy(() => import("./pages/MapPage"));
const AnalysisPage = lazy(() => import("./pages/AnalysisPage"));
const PolicyPage = lazy(() => import("./pages/PolicyPage"));
const FindingsPage = lazy(() => import("./pages/FindingsPage"));
const MethodologyPage = lazy(() => import("./pages/MethodologyPage"));
const PublicationsPage = lazy(() => import("./pages/PublicationsPage"));
const AboutPage = lazy(() => import("./pages/AboutPage"));

export default function App() {
  const [lab, setLab] = useState<LabBundle | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    loadLab()
      .then(setLab)
      .catch((err: unknown) => setError(err instanceof Error ? err.message : "Failed to load data"));
  }, []);

  if (error) {
    return (
      <div className="mx-auto max-w-3xl p-8">
        <h1 className="font-serif text-3xl">Dataset could not be loaded</h1>
        <p className="mt-3">{error}</p>
      </div>
    );
  }

  if (!lab) {
    return <div className="p-8 text-navy">Loading observed Massachusetts municipal data…</div>;
  }

  return (
    <Layout>
      <Suspense fallback={<div className="p-6">Loading page…</div>}>
        <Routes>
          <Route path="/" element={<OverviewPage lab={lab} />} />
          <Route path="/map" element={<MapPage lab={lab} />} />
          <Route path="/analysis" element={<AnalysisPage lab={lab} />} />
          <Route path="/policy" element={<PolicyPage lab={lab} />} />
          <Route path="/findings" element={<FindingsPage lab={lab} />} />
          <Route path="/methodology" element={<MethodologyPage lab={lab} />} />
          <Route path="/publications" element={<PublicationsPage />} />
          <Route path="/about" element={<AboutPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </Suspense>
    </Layout>
  );
}
