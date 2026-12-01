import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import Navbar from "./components/Navbar";
import CreateRfqPage from "./pages/CreateRfqPage";
import RfqDetailPage from "./pages/RfqDetailPage";
import RfqListPage from "./pages/RfqListPage";

export default function App() {
  return (
    <BrowserRouter>
      <div className="min-h-screen bg-slate-50">
        <Navbar />
        <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
          <Routes>
            <Route path="/" element={<RfqListPage />} />
            <Route path="/create" element={<CreateRfqPage />} />
            <Route path="/rfq/:id" element={<RfqDetailPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </main>
      </div>
    </BrowserRouter>
  );
}
