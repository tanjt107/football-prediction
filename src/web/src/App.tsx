import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { Layout } from './components/Layout';
import { AppProvider } from './context/AppContext';
import { RatingsPage } from './pages/RatingsPage';
import { ResultsPage } from './pages/ResultsPage';
import { SchedulePage } from './pages/SchedulePage';
import { SimulationsPage } from './pages/SimulationsPage';

export default function App() {
  return (
    <AppProvider>
      <BrowserRouter>
        <Layout>
          <Routes>
            <Route path="/" element={<SchedulePage />} />
            <Route path="/results" element={<ResultsPage />} />
            <Route path="/ratings" element={<RatingsPage />} />
            <Route path="/simulations" element={<SimulationsPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Layout>
      </BrowserRouter>
    </AppProvider>
  );
}
