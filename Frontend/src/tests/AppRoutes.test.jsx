/**
 * AppRoutes.test.jsx - Engine 4 (Testing)
 *
 * What this file checks: the route map in Frontend/src/App.jsx (rule AC-01 in my traceability file).
 * - Not logged in: any private address goes to the login page; /login and /register stay open.
 * - Logged in: the home address "/" sends each role to its own area (SELLER to /seller,
 *   DEALER to /dealer, ADMIN to /admin); an unknown role shows an error text.
 * - A role that opens another role's address is sent back home and then to its own area.
 * - The payment address is open to SELLER and DEALER, not to ADMIN.
 * - An unknown address goes to "/" and then follows the same rules.
 * The real App.jsx, ProtectedRoute and utils are used. The login state, the navigation bar and
 * all ten pages are replaced by simple fake text, so no server is needed.
 * This does not test what is inside the pages.
 */

// render draws the app; screen finds text.
import { render, screen } from "@testing-library/react";
// The real app with its route map.
import App from "../App";
// The fake login state (replaced below).
import { useAuth } from "../context/AuthContext";

// Fake login state: AuthProvider just shows its children; useAuth is a Jest fake.
const mockUseAuth = jest.fn();
// Jest cannot read import.meta in api.js, so use fake functions instead (no real server calls).
jest.mock("../services/api", () => ({
  getToken: jest.fn(),
  setToken: jest.fn(),
  clearSession: jest.fn(),
  fileUrl: jest.fn(() => ""),
  list: jest.fn(() => []),
  api: jest.fn(() => Promise.resolve([])),
  get: jest.fn(() => Promise.resolve([])),
  post: jest.fn(() => Promise.resolve({})),
  put: jest.fn(() => Promise.resolve({})),
  upload: jest.fn(() => Promise.resolve({})),
}));
// Replace the AuthContext file with the fakes.
jest.mock("../context/AuthContext", () => ({
  // The provider adds nothing; it returns the screens inside it.
  AuthProvider: ({ children }) => children,
  // useAuth asks the Jest fake what to answer.
  useAuth: () => mockUseAuth(),
}));
// The navigation bar is not part of this test, so it draws nothing.
jest.mock("../components/Navbar", () => ({ __esModule: true, default: () => null }));
// Each page below is replaced by one line of text that names the page.
jest.mock("../pages/Login", () => ({ __esModule: true, default: () => require("react").createElement("p", null, "PAGE Login") }));
jest.mock("../pages/Register", () => ({ __esModule: true, default: () => require("react").createElement("p", null, "PAGE Register") }));
jest.mock("../pages/SellerDashboard", () => ({ __esModule: true, default: () => require("react").createElement("p", null, "PAGE SellerDashboard") }));
jest.mock("../pages/CreateListing", () => ({ __esModule: true, default: () => require("react").createElement("p", null, "PAGE CreateListing") }));
jest.mock("../pages/DealerResults", () => ({ __esModule: true, default: () => require("react").createElement("p", null, "PAGE DealerResults") }));
jest.mock("../pages/MyRequests", () => ({ __esModule: true, default: () => require("react").createElement("p", null, "PAGE MyRequests") }));
jest.mock("../pages/Payment", () => ({ __esModule: true, default: () => require("react").createElement("p", null, "PAGE Payment") }));
jest.mock("../pages/DealerDashboard", () => ({ __esModule: true, default: () => require("react").createElement("p", null, "PAGE DealerDashboard") }));
jest.mock("../pages/DealerProfile", () => ({ __esModule: true, default: () => require("react").createElement("p", null, "PAGE DealerProfile") }));
jest.mock("../pages/AdminDashboard", () => ({ __esModule: true, default: () => require("react").createElement("p", null, "PAGE AdminDashboard") }));

// Open the app at an address, as a given user (null means not logged in).
function openAt(path, user, loading = false) {
  // Tell the fake login state who is logged in.
  mockUseAuth.mockReturnValue({ user, loading });
  // The app uses the real browser address, so set it before drawing.
  window.history.pushState({}, "", path);
  // Draw the app.
  render(<App />);
}

// The three kinds of user.
const SELLER = { role: "SELLER" };
// A dealer user.
const DEALER = { role: "DEALER" };
// An administrator user.
const ADMIN = { role: "ADMIN" };

// Before each test, forget earlier fake answers.
beforeEach(() => mockUseAuth.mockReset());

// Test group 1: nobody logged in.
describe("when nobody is logged in", () => {
  // Private addresses and the home address must lead to the login page.
  test.each(["/", "/seller", "/seller/new", "/seller/listings/3/dealers", "/seller/requests",
    "/requests/5/payment", "/dealer", "/dealer/profile", "/admin", "/nowhere"])("%s goes to the login page", (path) => {
    // Open the address with no user.
    openAt(path, null);
    // The login page is shown.
    expect(screen.getByText("PAGE Login")).toBeInTheDocument();
  });
  // The register page is public.
  test("/register stays open", () => {
    // Open the register address with no user.
    openAt("/register", null);
    // The register page is shown.
    expect(screen.getByText("PAGE Register")).toBeInTheDocument();
  });
});

// Test group 2: waiting for the login state.
test("shows Loading... while the login state is loading", () => {
  // Open a private address while loading.
  openAt("/seller", null, true);
  // The waiting text is shown.
  expect(screen.getByText("Loading...")).toBeInTheDocument();
});

// Test group 3: the home address sends each role to its own area.
test.each([
  // Seller lands on the seller dashboard.
  ["SELLER", SELLER, "PAGE SellerDashboard"],
  // Dealer lands on the dealer dashboard.
  ["DEALER", DEALER, "PAGE DealerDashboard"],
  // Admin lands on the admin dashboard.
  ["ADMIN", ADMIN, "PAGE AdminDashboard"],
])("%s opening / lands on its own dashboard", (name, user, expected) => {
  // Open the home address as this user.
  openAt("/", user);
  // The expected dashboard is shown.
  expect(screen.getByText(expected)).toBeInTheDocument();
});

// Test group 4: unknown role.
test("a user with an unknown role sees an error text on /", () => {
  // A role the app does not know.
  openAt("/", { role: "GUEST" });
  // The error text names the role.
  expect(screen.getByText("Unknown role: GUEST")).toBeInTheDocument();
});

// Test group 5: each role on its own addresses.
test.each([
  // Seller on its four addresses.
  ["SELLER", SELLER, "/seller", "PAGE SellerDashboard"],
  // Seller creating a listing.
  ["SELLER", SELLER, "/seller/new", "PAGE CreateListing"],
  // Seller looking at dealer results.
  ["SELLER", SELLER, "/seller/listings/3/dealers", "PAGE DealerResults"],
  // Seller looking at requests.
  ["SELLER", SELLER, "/seller/requests", "PAGE MyRequests"],
  // Dealer on its two addresses.
  ["DEALER", DEALER, "/dealer", "PAGE DealerDashboard"],
  // Dealer profile.
  ["DEALER", DEALER, "/dealer/profile", "PAGE DealerProfile"],
  // Admin on its address.
  ["ADMIN", ADMIN, "/admin", "PAGE AdminDashboard"],
  // Payment is open to a seller.
  ["SELLER", SELLER, "/requests/5/payment", "PAGE Payment"],
  // Payment is open to a dealer.
  ["DEALER", DEALER, "/requests/5/payment", "PAGE Payment"],
])("%s can open %s", (name, user, path, expected) => {
  // Open the address as this user.
  openAt(path, user);
  // The expected page is shown.
  expect(screen.getByText(expected)).toBeInTheDocument();
});

// Test group 6: a role on someone else's address is sent to its own area.
test.each([
  // Seller on the admin address.
  ["SELLER", SELLER, "/admin", "PAGE SellerDashboard"],
  // Seller on the dealer address.
  ["SELLER", SELLER, "/dealer", "PAGE SellerDashboard"],
  // Dealer on a seller address.
  ["DEALER", DEALER, "/seller", "PAGE DealerDashboard"],
  // Dealer on the admin address.
  ["DEALER", DEALER, "/admin", "PAGE DealerDashboard"],
  // Admin on a dealer address.
  ["ADMIN", ADMIN, "/dealer/profile", "PAGE AdminDashboard"],
  // Admin on a seller address.
  ["ADMIN", ADMIN, "/seller/new", "PAGE AdminDashboard"],
  // Admin on the payment address (payment is for SELLER and DEALER only).
  ["ADMIN", ADMIN, "/requests/5/payment", "PAGE AdminDashboard"],
  // An unknown address for a logged-in seller goes home, then to its area.
  ["SELLER", SELLER, "/nowhere", "PAGE SellerDashboard"],
])("%s opening %s is sent to its own area", (name, user, path, expected) => {
  // Open the address as this user.
  openAt(path, user);
  // The user's own dashboard is shown.
  expect(screen.getByText(expected)).toBeInTheDocument();
  // The page that belongs to the other role is not shown.
  expect(screen.queryByText("PAGE Payment")).not.toBeInTheDocument();
});
