import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { AuthProvider, useAuth } from "./context/AuthContext";
import Navbar from "./components/Navbar";
import ProtectedRoute from "./components/ProtectedRoute";
import Loading from "./components/Loading";
import { ROLE_HOME } from "./utils";

import Login from "./pages/Login";
import Register from "./pages/Register";
import SellerDashboard from "./pages/SellerDashboard";
import CreateListing from "./pages/CreateListing";
import DealerResults from "./pages/DealerResults";
import MyRequests from "./pages/MyRequests";
import Payment from "./pages/Payment";
import DealerDashboard from "./pages/DealerDashboard";
import DealerProfile from "./pages/DealerProfile";
import AdminDashboard from "./pages/AdminDashboard";
import Orders from "./pages/Orders";
import Profile from "./pages/Profile";

function Home() {
  const { user, loading } = useAuth();
  if (loading) return <Loading />;
  if (!user) return <Navigate to="/login" replace />;
  const to = ROLE_HOME[user.role];
  return to ? <Navigate to={to} replace /> : <p className="error">Unknown role: {user.role}</p>;
}

const Guard = ({ roles, children }) => <ProtectedRoute roles={roles}>{children}</ProtectedRoute>;

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Navbar />
        <main className="container">
          <Routes>
            <Route path="/" element={<Home />} />
            <Route path="/login" element={<Login />} />
            <Route path="/register" element={<Register />} />

            <Route path="/seller" element={<Guard roles={["SELLER"]}><SellerDashboard /></Guard>} />
            <Route path="/seller/new" element={<Guard roles={["SELLER"]}><CreateListing /></Guard>} />
            <Route path="/seller/listings/:id/dealers" element={<Guard roles={["SELLER"]}><DealerResults /></Guard>} />
            <Route path="/seller/requests" element={<Guard roles={["SELLER"]}><MyRequests /></Guard>} />
            <Route path="/requests/:id/payment" element={<Guard roles={["SELLER", "DEALER"]}><Payment /></Guard>} />

            <Route path="/dealer" element={<Guard roles={["DEALER"]}><DealerDashboard /></Guard>} />
            <Route path="/dealer/profile" element={<Guard roles={["DEALER"]}><DealerProfile /></Guard>} />

            <Route path="/orders" element={<Guard roles={["SELLER", "DEALER"]}><Orders /></Guard>} />
            <Route path="/profile" element={<Guard roles={["SELLER", "DEALER", "ADMIN"]}><Profile /></Guard>} />

            <Route path="/admin" element={<Guard roles={["ADMIN"]}><AdminDashboard /></Guard>} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </main>
        <footer className="footer">© PickWise – Connect and collect</footer>
      </AuthProvider>
    </BrowserRouter>
  );
}