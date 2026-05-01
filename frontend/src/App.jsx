import { Routes, Route } from "react-router-dom";
import Layout from "./components/Layout";
import Dashboard from "./pages/Dashboard";
import VoiceLab from "./pages/VoiceLab";
import Generate from "./pages/Generate";

export default function App() {
  return (
    <Layout>
      <Routes>
        <Route path="/" element={<Dashboard />} />
        <Route path="/voices" element={<VoiceLab />} />
        <Route path="/generate" element={<Generate />} />
      </Routes>
    </Layout>
  );
}
