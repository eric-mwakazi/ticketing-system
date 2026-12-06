import { Navigate, Route, Routes } from "react-router-dom";
import { GuestOnly, RequireAdmin, RequireAuth } from "./auth/routes";
import { AppShell } from "./components/AppShell";
import { AlertsPage } from "./pages/AlertsPage";
import { LoginPage } from "./pages/LoginPage";
import { NewTicketPage } from "./pages/NewTicketPage";
import { PeoplePage } from "./pages/PeoplePage";
import { PendingPage } from "./pages/PendingPage";
import { RolesPage } from "./pages/RolesPage";
import { SignupPage } from "./pages/SignupPage";
import { TeamsPage } from "./pages/TeamsPage";
import { TicketPage } from "./pages/TicketPage";
import { TicketsPage } from "./pages/TicketsPage";

export function App() {
  return (
    <Routes>
      <Route
        path="/login"
        element={
          <GuestOnly>
            <LoginPage />
          </GuestOnly>
        }
      />
      <Route
        path="/signup"
        element={
          <GuestOnly>
            <SignupPage />
          </GuestOnly>
        }
      />
      <Route
        element={
          <RequireAuth>
            <AppShell />
          </RequireAuth>
        }
      >
        <Route path="/" element={<TicketsPage />} />
        <Route path="/tickets/new" element={<NewTicketPage />} />
        <Route path="/tickets/:id" element={<TicketPage />} />
        <Route
          path="/admin/pending"
          element={
            <RequireAdmin>
              <PendingPage />
            </RequireAdmin>
          }
        />
        <Route
          path="/admin/people"
          element={
            <RequireAdmin>
              <PeoplePage />
            </RequireAdmin>
          }
        />
        <Route
          path="/admin/teams"
          element={
            <RequireAdmin>
              <TeamsPage />
            </RequireAdmin>
          }
        />
        <Route
          path="/admin/alerts"
          element={
            <RequireAdmin>
              <AlertsPage />
            </RequireAdmin>
          }
        />
        <Route
          path="/admin/roles"
          element={
            <RequireAdmin>
              <RolesPage />
            </RequireAdmin>
          }
        />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
