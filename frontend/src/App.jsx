import { Routes, Route, Navigate } from "react-router-dom";
import { AuthProvider } from "./context/AuthContext";
import ProtectedRoute from "./routes/ProtectedRoute";
import Login from "./pages/auth/Login";
import Register from "./pages/auth/Register";
import SellerHome from "./pages/seller/SellerHome";
import DealerHome from "./pages/dealer/DealerHome";
import AdminHome from "./pages/admin/AdminHome";

export default function App() {
  return (
    <AuthProvider>
      <Routes>
        <Route path="/" element={<Navigate to="/login" replace />} />
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
        <Route path="/seller" element={<ProtectedRoute role="seller"><SellerHome /></ProtectedRoute>} />
        <Route path="/dealer" element={<ProtectedRoute role="dealer"><DealerHome /></ProtectedRoute>} />
        <Route path="/admin" element={<ProtectedRoute role="admin"><AdminHome /></ProtectedRoute>} />
        <Route path="*" element={<Navigate to="/login" replace />} />
      </Routes>
    </AuthProvider>
  );
}
