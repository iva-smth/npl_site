// src/App.tsx
import { BrowserRouter, Routes, Route } from 'react-router-dom';
import { Layout } from './components/layout/Layout';
import { ScrollToTop } from './components/ScrollToTop';
import { HomePage } from './pages/public/HomePage';
import { LoginPage } from './pages/admin/LoginPage';
import { AdminDashboard } from './pages/admin/Dashboard';
import { DirectionsPage } from './pages/public/DirectionsPage';
import { DirectionPage } from './pages/public/DirectionPage';
import { GroupDetailPage } from './pages/public/GroupDetailPage';
import { EquipmentPage } from './pages/public/EquipmentPage';
import { EquipmentDetailPage } from './pages/public/EquipmentDetailPage';
import { PublicationsPage } from './pages/public/PublicationsPage';
import { TeamPage } from './pages/public/TeamPage';
import { EmployeeDetailPage } from './pages/public/EmployeeDetailPage';
import { PublicationDetailPage } from './pages/public/PublicationDetailPage';
import { ContactsPage } from './pages/public/ContactsPage';
import './App.css'

function App() {
  return (
    <BrowserRouter>
      <ScrollToTop />
      <Routes>
        <Route path="/" element={<Layout />}>
          <Route index element={<HomePage />} />
          <Route path="contacts" element={<ContactsPage />} />
          
          <Route path="directions" element={<DirectionsPage />} />
          <Route path="directions/:slug" element={<DirectionPage />} />
          
          <Route path="groups/:slug" element={<GroupDetailPage />} />
          
          <Route path="equipment" element={<EquipmentPage />} />
          <Route path="equipment/:slug" element={<EquipmentDetailPage />} />
          
          <Route path="publications" element={<PublicationsPage />} />
          <Route path="publications/:slug" element={<PublicationDetailPage />} />
          
          <Route path="team" element={<TeamPage />} />
          <Route path="team/:id" element={<EmployeeDetailPage />} />
        </Route>
        
        <Route path="/admin/login" element={<LoginPage />} />
        <Route path="/admin/dashboard" element={<AdminDashboard />} />
      </Routes>
    </BrowserRouter>
  );
}
export default App;