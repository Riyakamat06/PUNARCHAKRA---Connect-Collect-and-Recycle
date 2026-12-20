/**
 * ProtectedRoute.test.jsx - Engine 4 (Testing)
 *
 * What this file checks: Frontend/src/components/ProtectedRoute.jsx (requirement FR-01, rule OR-04).
 * - While the login state is loading, the page waits and shows "Loading...".
 * - A person who is not logged in is sent to /login.
 * - A logged-in person with the wrong role is sent to the home page (/).
 * - A logged-in person with an allowed role sees the page.
 * - The role areas follow App.jsx: seller area, dealer area, admin area, and the payment
 *   page which is allowed for SELLER and DEALER only.
 * We replace the real login state (AuthContext) with a fake one so no server is needed.
 * This checks the screen guard only. The server check of roles is not tested here.
 */

// MemoryRouter and Routes make a small fake website inside the test.
import { MemoryRouter, Routes, Route } from "react-router-dom";
// render draws a component; screen finds text on it.
import { render, screen } from "@testing-library/react";
// The component under test.
import ProtectedRoute from "../components/ProtectedRoute";
// The real login state is replaced by a fake useAuth function (see below).
import { useAuth } from "../context/AuthContext";

// Replace the whole AuthContext file with a fake that only has useAuth.
jest.mock("../context/AuthContext", () => ({ useAuth: jest.fn() }));

// Draw "/secret" guarded by the given roles, with a login page and a home page next to it.
function renderAt(roles) {
  // Return what render gives back (not needed, but harmless).
  return render(
    // Start the fake website on the guarded address.
    <MemoryRouter initialEntries={["/secret"]}>
      {/* The list of addresses in the fake website. */}
      <Routes>
        {/* The guarded page. It shows SECRET PAGE only when the guard lets us in. */}
        <Route path="/secret" element={<ProtectedRoute roles={roles}><p>SECRET PAGE</p></ProtectedRoute>} />
        {/* Where a person who is not logged in must land. */}
        <Route path="/login" element={<p>LOGIN PAGE</p>} />
        {/* Where a person with the wrong role must land. */}
        <Route path="/" element={<p>HOME PAGE</p>} />
      </Routes>
    </MemoryRouter>
  );
}

// Before each test, forget what the fake useAuth was told earlier.
beforeEach(() => jest.resetAllMocks());

// Test 1: waiting state.
test("shows Loading... and hides the page while the login state is loading", () => {
  // Tell the fake login state: still loading, nobody known yet.
  useAuth.mockReturnValue({ user: null, loading: true });
  // Draw the guarded page for sellers.
  renderAt(["SELLER"]);
  // The waiting text must be visible.
  expect(screen.getByText("Loading...")).toBeInTheDocument();
  // The secret page must not be visible.
  expect(screen.queryByText("SECRET PAGE")).not.toBeInTheDocument();
});

// Test 2: nobody logged in.
test("sends a person who is not logged in to the login page", () => {
  // Tell the fake login state: finished loading, no user.
  useAuth.mockReturnValue({ user: null, loading: false });
  // Draw the guarded page for sellers.
  renderAt(["SELLER"]);
  // The login page must be shown.
  expect(screen.getByText("LOGIN PAGE")).toBeInTheDocument();
  // The secret page must not be shown.
  expect(screen.queryByText("SECRET PAGE")).not.toBeInTheDocument();
});

// Test 3: no roles given means any logged-in person may enter.
test("lets any logged-in role in when no roles are given", () => {
  // A logged-in dealer.
  useAuth.mockReturnValue({ user: { role: "DEALER" }, loading: false });
  // The guard gets no list of roles.
  renderAt(undefined);
  // The secret page is shown.
  expect(screen.getByText("SECRET PAGE")).toBeInTheDocument();
});

// Test 4: roles must be uppercase like the backend sends them.
test("refuses a role written in lowercase", () => {
  // A user whose role is lowercase "seller" (not the agreed SELLER).
  useAuth.mockReturnValue({ user: { role: "seller" }, loading: false });
  // The area allows SELLER only.
  renderAt(["SELLER"]);
  // The person is sent to the home page.
  expect(screen.getByText("HOME PAGE")).toBeInTheDocument();
  // The secret page is hidden.
  expect(screen.queryByText("SECRET PAGE")).not.toBeInTheDocument();
});

// The table of areas: [area name, roles allowed in App.jsx].
const AREAS = [
  // Seller screens allow only SELLER.
  ["seller area", ["SELLER"]],
  // Dealer screens allow only DEALER.
  ["dealer area", ["DEALER"]],
  // Admin screen allows only ADMIN.
  ["admin area", ["ADMIN"]],
  // The payment page allows SELLER and DEALER.
  ["payment page", ["SELLER", "DEALER"]],
];

// Test 5: every role against every area (3 roles x 4 areas = 12 tests).
describe.each(["SELLER", "DEALER", "ADMIN"])("a logged-in %s", (role) => {
  // One test for each area.
  test.each(AREAS)("and the %s", (areaName, allowed) => {
    // Log in as this role.
    useAuth.mockReturnValue({ user: { role }, loading: false });
    // Draw the guarded page for this area.
    renderAt(allowed);
    // The rule: allowed when the role is in the list.
    if (allowed.includes(role)) {
      // Allowed: the page is shown.
      expect(screen.getByText("SECRET PAGE")).toBeInTheDocument();
    } else {
      // Not allowed: the person is sent home and the page is hidden.
      expect(screen.getByText("HOME PAGE")).toBeInTheDocument();
      // The secret page must not appear.
      expect(screen.queryByText("SECRET PAGE")).not.toBeInTheDocument();
    }
  });
});
