import { lazy, Suspense, useEffect, useState } from "react";
import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { auth, request, type Me } from "./api";
import Layout from "./components/Layout";
import Login from "./pages/Login";
import { AppProvider } from "./state";

const Customers = lazy(() => import("./pages/Customers"));
const Data = lazy(() => import("./pages/Data"));
const Forecast = lazy(() => import("./pages/Forecast"));
const Insights = lazy(() => import("./pages/Insights"));
const Overview = lazy(() => import("./pages/Overview"));
const Products = lazy(() => import("./pages/Products"));
const Sales = lazy(() => import("./pages/Sales"));
const Team = lazy(() => import("./pages/Team"));

function Protected() {
  const location = useLocation();
  const [me, setMe] = useState<Me | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    if (!auth.token) return;
    request<Me>("/api/auth/me").then(setMe).catch(() => setFailed(true));
  }, [location.key]);
  if (!auth.token || failed) return <Navigate to="/login" replace />;
  if (!me) return <div className="center muted">Loading…</div>;
  return (
    <AppProvider me={me}>
      <Suspense fallback={<div className="center muted">Loading…</div>}>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<Overview />} />
          <Route path="sales" element={<Sales />} />
          <Route path="products" element={<Products />} />
          <Route path="customers" element={<Customers />} />
          <Route path="forecast" element={<Forecast />} />
          <Route path="insights" element={<Insights />} />
        </Route>
        <Route element={<Layout showFilters={false} />}>
          <Route path="data" element={<Data />} />
          {me.role === "admin" && <Route path="team" element={<Team />} />}
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
      </Suspense>
    </AppProvider>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Login mode="register" />} />
        <Route path="/*" element={<Protected />} />
      </Routes>
    </BrowserRouter>
  );
}
