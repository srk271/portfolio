import { Route, Routes } from "react-router";
import { AppLayout } from "@/components/layout/AppLayout";
import { AuthGate } from "@/components/layout/AuthGate";
import AutomationPage from "@/pages/AutomationPage";
import CompaniesPage from "@/pages/CompaniesPage";
import CompanyDetailPage from "@/pages/CompanyDetailPage";
import ContactDetailPage from "@/pages/ContactDetailPage";
import InternshipDetailPage from "@/pages/InternshipDetailPage";
import InternshipsPage from "@/pages/InternshipsPage";
import LoginPage from "@/pages/LoginPage";
import NotFoundPage from "@/pages/NotFoundPage";
import OutreachPage from "@/pages/OutreachPage";
import OverviewPage from "@/pages/OverviewPage";
import PeoplePage from "@/pages/PeoplePage";
import ResearchJobPage from "@/pages/ResearchJobPage";
import ResearchPage from "@/pages/ResearchPage";
import SettingsPage from "@/pages/SettingsPage";

/** Route table (ARCHITECTURE.md §5.1). */
export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route
        element={
          <AuthGate>
            <AppLayout />
          </AuthGate>
        }
      >
        <Route index element={<OverviewPage />} />
        <Route path="research" element={<ResearchPage />} />
        <Route path="research/jobs/:id" element={<ResearchJobPage />} />
        <Route path="companies" element={<CompaniesPage />} />
        <Route path="companies/:id" element={<CompanyDetailPage />} />
        <Route path="people" element={<PeoplePage />} />
        <Route path="people/:id" element={<ContactDetailPage />} />
        <Route path="internships" element={<InternshipsPage />} />
        <Route path="internships/:id" element={<InternshipDetailPage />} />
        <Route path="outreach" element={<OutreachPage />} />
        <Route path="automation" element={<AutomationPage />} />
        <Route path="settings" element={<SettingsPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}
