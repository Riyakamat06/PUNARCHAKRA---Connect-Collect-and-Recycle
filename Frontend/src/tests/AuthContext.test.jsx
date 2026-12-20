/**
 * AuthContext.test.jsx - Engine 4 (Testing)
 *
 * What this file checks: Frontend/src/context/AuthContext.jsx (rule AC-02 in my traceability file).
 * - With no saved token, the app finishes loading and nobody is logged in.
 * - With a saved token, the current user and dealer are restored.
 * - A 401 answer (token expired) clears the session; another error does not.
 * - login() calls the login service, then loads the current user, and returns it.
 * - logout() clears the session and the user.
 * - The "auth-expired" browser event clears the user.
 * The server calls (authService) and the token storage (api.js) are replaced by fakes,
 * so no backend is needed. This does not test the real server.
 */

// act and waitFor help with things that change after a short wait.
import { render, screen, waitFor, fireEvent, act } from "@testing-library/react";
// The component and hook under test.
import { AuthProvider, useAuth } from "../context/AuthContext";
// The fake token helpers (replaced below).
import { getToken, clearSession } from "../services/api";
// The fake server calls (replaced below).
import * as auth from "../services/authService";

// Replace api.js (it uses import.meta which Jest cannot read) with two fake functions.
jest.mock("../services/api", () => ({ getToken: jest.fn(), clearSession: jest.fn() }));
// Replace authService.js with three fake functions.
jest.mock("../services/authService", () => ({ getCurrentUser: jest.fn(), login: jest.fn(), logout: jest.fn() }));

// A small screen that shows what the login state holds, with two buttons to act.
function Probe() {
  // Read the login state from the provider.
  const { user, dealer, loading, login, logout } = useAuth();
  // Draw the values as text so the tests can read them.
  return (
    <div>
      {/* Shows true or false. */}
      <p data-testid="loading">{String(loading)}</p>
      {/* Shows the role of the logged-in user, or "none". */}
      <p data-testid="user">{user ? user.role : "none"}</p>
      {/* Shows the dealer name, or "none". */}
      <p data-testid="dealer">{dealer ? dealer.name : "none"}</p>
      {/* Button that logs in with fixed test values. */}
      <button onClick={() => login("a@b.com", "pw")}>do-login</button>
      {/* Button that logs out. */}
      <button onClick={logout}>do-logout</button>
    </div>
  );
}

// Draw the Probe inside the real AuthProvider.
const renderProbe = () => render(<AuthProvider><Probe /></AuthProvider>);

// Before each test, forget earlier fake answers.
beforeEach(() => jest.resetAllMocks());

// Test 1: no token.
test("finishes loading with nobody logged in when there is no token", async () => {
  // No token is saved.
  getToken.mockReturnValue(null);
  // Draw the screen.
  renderProbe();
  // Loading is false straight away because there is nothing to restore.
  expect(screen.getByTestId("loading")).toHaveTextContent("false");
  // Nobody is logged in.
  expect(screen.getByTestId("user")).toHaveTextContent("none");
  // The server was never asked.
  expect(auth.getCurrentUser).not.toHaveBeenCalled();
});

// Test 2: token and a good answer.
test("restores the user and dealer when a token is saved", async () => {
  // A token is saved.
  getToken.mockReturnValue("abc");
  // The fake server says: a dealer user with a dealer profile.
  auth.getCurrentUser.mockResolvedValue({ user: { role: "DEALER" }, dealer: { name: "Metal Mart" } });
  // Draw the screen.
  renderProbe();
  // Wait until the user appears.
  await waitFor(() => expect(screen.getByTestId("user")).toHaveTextContent("DEALER"));
  // The dealer profile is also restored.
  expect(screen.getByTestId("dealer")).toHaveTextContent("Metal Mart");
  // Loading is finished.
  expect(screen.getByTestId("loading")).toHaveTextContent("false");
});

// Test 3: expired token.
test("clears the session when the server answers 401", async () => {
  // A token is saved.
  getToken.mockReturnValue("old");
  // The fake server refuses with status 401.
  auth.getCurrentUser.mockRejectedValue(Object.assign(new Error("expired"), { status: 401 }));
  // Draw the screen.
  renderProbe();
  // Wait until loading is finished.
  await waitFor(() => expect(screen.getByTestId("loading")).toHaveTextContent("false"));
  // The saved session was cleared.
  expect(clearSession).toHaveBeenCalled();
  // Nobody is logged in.
  expect(screen.getByTestId("user")).toHaveTextContent("none");
});

// Test 4: another error.
test("keeps the saved session when the error is not 401", async () => {
  // A token is saved.
  getToken.mockReturnValue("abc");
  // The fake server fails with status 500.
  auth.getCurrentUser.mockRejectedValue(Object.assign(new Error("server down"), { status: 500 }));
  // Draw the screen.
  renderProbe();
  // Wait until loading is finished.
  await waitFor(() => expect(screen.getByTestId("loading")).toHaveTextContent("false"));
  // The session is not cleared for a 500 error.
  expect(clearSession).not.toHaveBeenCalled();
  // No user was restored.
  expect(screen.getByTestId("user")).toHaveTextContent("none");
});

// Test 5: login.
test("login calls the login service, then loads the current user", async () => {
  // No token at the start.
  getToken.mockReturnValue(null);
  // The fake login works.
  auth.login.mockResolvedValue({ role: "SELLER" });
  // After login the fake server knows a seller.
  auth.getCurrentUser.mockResolvedValue({ user: { role: "SELLER" } });
  // Draw the screen.
  renderProbe();
  // Press the login button.
  fireEvent.click(screen.getByText("do-login"));
  // Wait until the seller appears.
  await waitFor(() => expect(screen.getByTestId("user")).toHaveTextContent("SELLER"));
  // The login service got the email and password.
  expect(auth.login).toHaveBeenCalledWith("a@b.com", "pw");
  // The dealer stays empty for a seller.
  expect(screen.getByTestId("dealer")).toHaveTextContent("none");
});

// Test 6: second login replaces the first.
test("a second login replaces the first user", async () => {
  // No token at the start.
  getToken.mockReturnValue(null);
  // Login always works.
  auth.login.mockResolvedValue({});
  // First answer is a seller, second answer is an admin.
  auth.getCurrentUser
    .mockResolvedValueOnce({ user: { role: "SELLER" } })
    .mockResolvedValueOnce({ user: { role: "ADMIN" } });
  // Draw the screen.
  renderProbe();
  // First login.
  fireEvent.click(screen.getByText("do-login"));
  // Wait for the seller.
  await waitFor(() => expect(screen.getByTestId("user")).toHaveTextContent("SELLER"));
  // Second login.
  fireEvent.click(screen.getByText("do-login"));
  // Wait for the admin; only one user is held at a time.
  await waitFor(() => expect(screen.getByTestId("user")).toHaveTextContent("ADMIN"));
});

// Test 7: logout.
test("logout clears the session and the user", async () => {
  // A token is saved and the server knows a seller.
  getToken.mockReturnValue("abc");
  // The fake server answer.
  auth.getCurrentUser.mockResolvedValue({ user: { role: "SELLER" } });
  // Draw the screen.
  renderProbe();
  // Wait until the seller is restored.
  await waitFor(() => expect(screen.getByTestId("user")).toHaveTextContent("SELLER"));
  // Press logout.
  fireEvent.click(screen.getByText("do-logout"));
  // The logout service was called.
  expect(auth.logout).toHaveBeenCalled();
  // The saved session was cleared.
  expect(clearSession).toHaveBeenCalled();
  // Nobody is logged in now.
  expect(screen.getByTestId("user")).toHaveTextContent("none");
});

// Test 8: the expired event.
test("the auth-expired event logs the user out", async () => {
  // A token is saved and the server knows a dealer.
  getToken.mockReturnValue("abc");
  // The fake server answer.
  auth.getCurrentUser.mockResolvedValue({ user: { role: "DEALER" } });
  // Draw the screen.
  renderProbe();
  // Wait until the dealer is restored.
  await waitFor(() => expect(screen.getByTestId("user")).toHaveTextContent("DEALER"));
  // Send the browser event that api.js sends when a token expires.
  act(() => { window.dispatchEvent(new Event("auth-expired")); });
  // Nobody is logged in now.
  expect(screen.getByTestId("user")).toHaveTextContent("none");
});
