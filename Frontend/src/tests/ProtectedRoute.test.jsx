/**
 * ProtectedRoute.test.jsx  -  Engine 4 (Testing and Validation)  -  access control tests.
 *
 * WHAT THIS FILE CHECKS
 *   ProtectedRoute keeps each role in its own area:
 *     - nobody logged in            -> sent to the login page
 *     - logged in with the wrong role -> sent to the login page
 *     - logged in with the right role -> the page is shown
 *   The three roles are seller, dealer and admin (administrator).
 *
 * HOW THE TEST IS BUILT
 *   useAuth (who is logged in) is replaced by a fake, so we can try every user.
 *   A tiny test router has two pages: "/login" (shows LOGIN PAGE) and
 *   "/area" (a ProtectedRoute that shows SECRET AREA).
 *
 * WHERE THE EXPECTED RESULTS COME FROM
 *   From the access rule of the project: each role may use only its own screens.
 *
 * HOW TO RUN   From the frontend folder:   npm test
 */

// Import the pieces of React Testing Library used to draw the page and look at it.
// The router needs TextEncoder, which the test browser lacks (see testPolyfills.js).
import "./testPolyfills";
import { render, screen } from "@testing-library/react";
// Import the router parts: a fake browser history and the route list.
import { MemoryRouter, Routes, Route } from "react-router-dom";
// Import the component under test.
import ProtectedRoute from "../routes/ProtectedRoute";
// Import useAuth, which will be replaced by a fake below.
import { useAuth } from "../context/AuthContext";

// Replace the AuthContext module: only useAuth exists, and it is a fake function.
jest.mock("../context/AuthContext", () => ({ useAuth: jest.fn() }));

// The three roles of the system.
const ROLES = ["seller", "dealer", "admin"];

// Draw a ProtectedRoute for `routeRole`, with `user` as the logged-in person.
function renderArea(user, routeRole) {
  // Tell the fake useAuth who is logged in (null means nobody).
  useAuth.mockReturnValue({ user });
  // Draw the test router, starting at the protected page "/area".
  render(
    // The fake browser history starts at "/area".
    <MemoryRouter initialEntries={["/area"]}>
      {/* The list of pages: a login page and one protected page. */}
      <Routes>
        {/* The login page: only shows a label. */}
        <Route path="/login" element={<div>LOGIN PAGE</div>} />
        {/* The protected page: only people with routeRole may see SECRET AREA. */}
        <Route
          path="/area"
          element={
            <ProtectedRoute role={routeRole}>
              <div>SECRET AREA</div>
            </ProtectedRoute>
          }
        />
      </Routes>
    </MemoryRouter>
  );
}

// Run each test with a clean fake.
beforeEach(() => {
  // Forget what the fake useAuth returned in the earlier test.
  useAuth.mockReset();
});

// Test: nobody is logged in, for each of the three protected areas.
test.each(ROLES)("nobody logged in: the %s area sends the visitor to login", (role) => {
  // Draw the page with no user.
  renderArea(null, role);
  // The login page is shown.
  expect(screen.getByText("LOGIN PAGE")).toBeInTheDocument();
  // The protected content is NOT shown.
  expect(screen.queryByText("SECRET AREA")).not.toBeInTheDocument();
});

// Build all 9 pairs of (user role, area role).
const PAIRS = ROLES.flatMap((userRole) => ROLES.map((areaRole) => [userRole, areaRole]));

// Test: every user role against every area. Only the matching pair may enter.
test.each(PAIRS)("a %s user on the %s area", (userRole, areaRole) => {
  // Draw the page with this user.
  renderArea({ role: userRole }, areaRole);
  // Only the same role is allowed in.
  if (userRole === areaRole) {
    // The secret area is shown.
    expect(screen.getByText("SECRET AREA")).toBeInTheDocument();
    // The login page is not shown.
    expect(screen.queryByText("LOGIN PAGE")).not.toBeInTheDocument();
  } else {
    // The visitor is sent to the login page.
    expect(screen.getByText("LOGIN PAGE")).toBeInTheDocument();
    // The secret area is not shown.
    expect(screen.queryByText("SECRET AREA")).not.toBeInTheDocument();
  }
});

// Test: a user object that has no role at all must not get in.
test("a logged-in user without a role is sent to login", () => {
  // Draw the page with a user that has a name but no role.
  renderArea({ name: "No Role" }, "seller");
  // The login page is shown.
  expect(screen.getByText("LOGIN PAGE")).toBeInTheDocument();
  // The secret area is not shown.
  expect(screen.queryByText("SECRET AREA")).not.toBeInTheDocument();
});

// Test: role names must match exactly, including small and capital letters.
test("role names are case sensitive: 'Seller' is not 'seller'", () => {
  // Draw the seller area with a user whose role is written 'Seller'.
  renderArea({ role: "Seller" }, "seller");
  // The login page is shown.
  expect(screen.getByText("LOGIN PAGE")).toBeInTheDocument();
  // The secret area is not shown.
  expect(screen.queryByText("SECRET AREA")).not.toBeInTheDocument();
});