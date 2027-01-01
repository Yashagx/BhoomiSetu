import { DocumentLibrary } from "./pages/DocumentLibrary";
import { EvidenceViewer } from "./pages/EvidenceViewer";
import { BrahmaPage } from "./pages/BrahmaPage";
import { CaseIndex } from "./pages/CaseIndex";
import { CaseForm } from "./pages/CaseForm";
import { CaseWorkspace } from "./pages/CaseWorkspace";
import { CaseIntelligencePage } from "./pages/CaseIntelligencePage";
import { DiscrepanciesPage } from "./pages/DiscrepanciesPage";
import { DocumentIntelligencePage } from "./pages/DocumentIntelligencePage";
import { CloudIntelligencePage } from "./pages/CloudIntelligencePage";
import { EvaluationPage } from "./pages/EvaluationPage";
import { ExperimentsPage } from "./pages/ExperimentsPage";
import { LandingPage } from "./pages/LandingPage";
import { LoginPage } from "./pages/LoginPage";
import { EntityExplorerPage } from "./pages/EntityExplorerPage";
import { EntityProfilePage } from "./pages/EntityProfilePage";
import { KnowledgeGraphPage } from "./pages/KnowledgeGraphPage";
import { OCRViewerPage } from "./pages/OCRViewerPage";
import { ReportsPage } from "./pages/ReportsPage";
import { ResearchAnnotationsPage } from "./pages/ResearchAnnotationsPage";
import { TimelinePage } from "./pages/TimelinePage";
import { VerificationPage } from "./pages/VerificationPage";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { UnavailableFeature } from "./components/UnavailableFeature";
import { useSystemData } from "./hooks/useSystemData";
import { AppLayout } from "./layouts/AppLayout";
import { DashboardPage } from "./pages/DashboardPage";
import { AnnotationReviewPage } from "./pages/AnnotationReviewPage";
import { DatasetExplorerPage } from "./pages/DatasetExplorerPage";
import { DatasetIntegrityPage } from "./pages/DatasetIntegrityPage";
import { SettingsPage } from "./pages/SettingsPage";
import { SystemStatusPage } from "./pages/SystemStatusPage";

export function AppRoutes() {
  const system = useSystemData();

  return (
    <AppLayout system={system}>
      <Routes>
        <Route path="/" element={<DashboardPage system={system} />} />
        <Route path="/research/dataset" element={<DatasetExplorerPage />} />
        <Route path="/research/annotations" element={<AnnotationReviewPage />} />
        <Route path="/research/ground-truth" element={<ResearchAnnotationsPage />} />
        <Route path="/research/integrity" element={<DatasetIntegrityPage />} />
        <Route path="/system/status" element={<SystemStatusPage system={system} />} />
        <Route path="/system/settings" element={<SettingsPage system={system} />} />

        <Route path="/cases" element={<CaseIndex />} />
        <Route path="/documents" element={<DocumentLibrary />} />
        <Route path="/cases/:id/review" element={<EvidenceViewer />} />
        <Route path="/cases/:id/documents/:docId/ocr" element={<OCRViewerPage />} />
        <Route path="/cases/:id/documents/:docId/intelligence" element={<DocumentIntelligencePage />} />
        <Route path="/cases/:id/intelligence" element={<CaseIntelligencePage />} />
        <Route path="/cases/:id/entities/:entityId" element={<EntityProfilePage />} />
        <Route path="/cases/new" element={<CaseForm />} />
        <Route path="/cases/:id" element={<CaseWorkspace />} />
        <Route path="/investigation" element={<BrahmaPage />} />
        <Route path="/entities" element={<EntityExplorerPage />} />
        <Route path="/graph" element={<KnowledgeGraphPage />} />
        <Route path="/discrepancies" element={<DiscrepanciesPage />} />
        <Route path="/timeline" element={<TimelinePage />} />
        <Route
          path="/intelligence/news"
          element={
            <UnavailableFeature
              title="News Intelligence"
              phase="Planned Capability"
              summary="Retrieve relevant official notices and secondary reporting with full URL and source-class provenance."
              plannedCapabilities={[
                "PIB, e-Gazette, state portal, and GDELT discovery",
                "Official primary vs. secondary source classification",
                "Duplicate and stale-item filtering",
              ]}
            />
          }
        />
        <Route
          path="/intelligence/geospatial"
          element={
            <UnavailableFeature
              title="Geospatial Intelligence"
              phase="Planned Capability"
              summary="CRS-aware parcel mapping, proximity calculations, and spatial context using Leaflet and GeoPandas."
              plannedCapabilities={[
                "Coordinate reference system validation and accuracy tags",
                "Road, river, settlement, and corridor proximity checks",
                "Clear labelling of fictional demonstration coordinates",
              ]}
            />
          }
        />
        <Route path="/landing" element={<LandingPage />} />
        <Route path="/login" element={<LoginPage />} />
        <Route path="/intelligence/cloud" element={<CloudIntelligencePage />} />
        <Route path="/intelligence/verification" element={<VerificationPage />} />
        <Route path="/outputs/reports" element={<ReportsPage />} />
        <Route path="/outputs/evaluation" element={<EvaluationPage />} />
        <Route path="/research/experiments" element={<ExperimentsPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AppLayout>
  );
}

export default function App() {
  return (
    <BrowserRouter future={{v7_startTransition:true,v7_relativeSplatPath:true}}>
      <AppRoutes />
    </BrowserRouter>
  );
}
