/**
 * AppRoutes.test.jsx  -  Engine 4 (Testing and Validation)  -  routing tests for App.jsx.
 *
 * WHAT THIS FILE CHECKS
 *   The route map of the real App:
 *     /login and /register        open for everyone
 *     /seller, /dealer, /admin    only for the matching role
 *     "/" and any unknown address go to the login page
 *
 * HOW THE TEST IS BUILT
 *   The five real pages are replaced by small stand-ins that print one label, so
 *   these tests do not depend on how the pages look (they are still being built).
 *   AuthProvider is replaced by a pass-through, and useAuth by a fake, so each test
 *   chooses who is logged in.
 *
 * WHERE THE EXPECTED RESULTS COME FROM
 *   From the access rule of the project: each role may use only its own screens.
 *
 * HOW TO RUN   From the frontend folder:   npm test
 */

// Import the tools to draw components and read the screen.
// The router needs TextEncoder, which the test browser lacks (see testPolyfills.js).
import "./testPolyfills";
import { render, screen } from "@testing-library/react";
// Import the fake browser history.
import { MemoryRouter } from "react-router-dom";
// Import the real App (its routes are under test).
import App from "../App";
// Import useAuth, which will be replaced by a fake below.
import { useAuth } from "../context/AuthContext";

// Replace AuthContext: the provider just shows its children, useAuth is a fake.
jest.mock("../context/AuthContext", () => ({
  // The provider does nothing except show what is inside it.
  AuthProvider: ({ children }) => children,
  // useAuth is a fake function; each test says who is logged in.
  useAuth: jest.fn(),
}));

// Replace the login page by a stand-in.
jest.mock("../pages/auth/Login", () => ({
  // Tell Babel this is a normal module with a default export.
  __esModule: true,
  // The stand-in prints one label.
  default: () => require("react").createElement("div", null, "LOGIN PAGE"),
}));
// Replace the register page by a stand-in.
jest.mock("../pages/auth/Register", () => ({
  // Tell Babel this is a normal module with a default export.
  __esModule: true,
  // The stand-in prints one label.
  default: () => require("react").createElement("div", null, "REGISTER PAGE"),
}));
// Replace the seller home page by a stand-in.
jest.mock("../pages/seller/SellerHome", () => ({
  // Tell Babel this is a normal module with a default export.
  __esModule: true,
  // The stand-in prints one label.
  default: () => require("react").createElement("div", null, "SELLER HOME"),
}));
// Replace the dealer home page by a stand-in.
jest.mock("../pages/dealer/DealerHome", () => ({
  // Tell Babel this is a normal module with a default export.
  __esModule: true,
  // The stand-in prints one label.
  default: () => require("react").createElement("div", null, "DEALER HOME"),
}));
// Replace the admin home page by a stand-in.
jest.mock("../pages/admin/AdminHome", () => ({
  // Tell Babel this is a normal module with a default export.
  __esModule: true,
  // The stand-in prints one label.
  default: () => require("react").createElement("div", null, "ADMIN HOME"),
}));

// The label each role's home page prints.
const HOME_LABEL = { seller: "SELLER HOME", dealer: "DEALER HOME", admin: "ADMIN HOME" };

// Draw the App at `path`, with `user` logged in (null means nobody).
function renderApp(path, user) {
  // Tell the fake useAuth who is logged in.
  useAuth.mockReturnValue({ user });
  // Draw the real App on a fake browser history that starts at `path`.
  render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>
  );
}

// Run each test with a clean fake.
beforeEach(() => {
  // Forget what the fake useAuth returned in the earlier test.
  useAuth.mockReset();
});

// Test: addresses that need no login.
test.each([
  // The start address goes to the login page.
  ["/", "LOGIN PAGE"],
  // The login address shows the login page.
  ["/login", "LOGIN PAGE"],
  // The register address shows the register page.
  ["/register", "REGISTER PAGE"],
  // An address that does not exist goes to the login page.
  ["/nonsense", "LOGIN PAGE"],
])("nobody logged in: %s shows %s", (path, label) => {
  // Draw the App with nobody logged in.
  renderApp(path, null);
  // The expected page is shown.
  expect(screen.getByText(label)).toBeInTheDocument();
});

// Test: a visitor who is not logged in cannot open any role area.
test.each(["/seller", "/dealer", "/admin"])("nobody logged in: %s goes to login", (path) => {
  // Draw the App with nobody logged in.
  renderApp(path, null);
  // The login page is shown.
  expect(screen.getByText("LOGIN PAGE")).toBeInTheDocument();
  // No home page is shown.
  expect(screen.queryByText(/HOME$/)).not.toBeInTheDocument();
});

// Build all 9 pairs of (logged-in role, address of a role area).
const ROLES = ["seller", "dealer", "admin"];
// Every role against every area.
const PAIRS = ROLES.flatMap((userRole) => ROLES.map((areaRole) => [userRole, areaRole]));

// Test: each role against each area. Only the matching pair may enter.
test.each(PAIRS)("a %s user opens /%s", (userRole, areaRole) => {
  // Draw the App at the area address, with this user logged in.
  renderApp(`/${areaRole}`, { role: userRole });
  // Only the same role may see the home page.
  if (userRole === areaRole) {
    // The role's own home page is shown.
    expect(screen.getByText(HOME_LABEL[areaRole])).toBeInTheDocument();
  } else {
    // Everyone else is sent to the login page.
    expect(screen.getByText("LOGIN PAGE")).toBeInTheDocument();
    // And the home page of that area is not shown.
    expect(screen.queryByText(HOME_LABEL[areaRole])).not.toBeInTheDocument();
  }
});