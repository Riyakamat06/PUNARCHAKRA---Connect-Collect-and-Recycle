/**
 * AuthContext.test.jsx  -  Engine 4 (Testing and Validation)  -  login state tests.
 *
 * WHAT THIS FILE CHECKS
 *   AuthProvider keeps one "current user" for the whole app:
 *     - at the start nobody is logged in
 *     - login(user) stores the user
 *     - logout() clears the user
 *     - a second login replaces the first user
 *     - all screens under the provider see the same user
 *
 * HOW THE TEST IS BUILT
 *   A small test component (Probe) shows who is logged in and has buttons that call
 *   login and logout. We click the buttons like a real person and read the screen.
 *
 * WHERE THE EXPECTED RESULTS COME FROM
 *   From the login rules of the project (one logged-in user at a time).
 *
 * HOW TO RUN   From the frontend folder:   npm test
 */

// Import the tools to draw components and read the screen.
import { render, screen } from "@testing-library/react";
// Import the tool that clicks buttons like a person.
import userEvent from "@testing-library/user-event";
// Import the provider and the hook under test.
import { AuthProvider, useAuth } from "../context/AuthContext";

// A small component that shows the logged-in role and has login/logout buttons.
function Probe({ label = "probe" }) {
  // Read the current user and the two actions from the context.
  const { user, login, logout } = useAuth();
  // Draw the test screen.
  return (
    // One box per Probe, named by the label.
    <div data-testid={label}>
      {/* Shows the role of the logged-in user, or the word nobody. */}
      <p data-testid={`${label}-who`}>{user ? user.role : "nobody"}</p>
      {/* Shows the name of the logged-in user, or nothing. */}
      <p data-testid={`${label}-name`}>{user && user.name ? user.name : ""}</p>
      {/* Logs in a seller called Asha. */}
      <button onClick={() => login({ role: "seller", name: "Asha" })}>login seller</button>
      {/* Logs in a dealer. */}
      <button onClick={() => login({ role: "dealer", name: "Ravi" })}>login dealer</button>
      {/* Logs out. */}
      <button onClick={logout}>logout</button>
    </div>
  );
}

// Test: the first screen has no logged-in user.
test("at the start nobody is logged in", () => {
  // Draw the Probe inside the provider.
  render(
    <AuthProvider>
      <Probe />
    </AuthProvider>
  );
  // The screen says nobody.
  expect(screen.getByTestId("probe-who")).toHaveTextContent("nobody");
});

// Test: login stores the user exactly as given.
test("login stores the user", async () => {
  // A helper that clicks like a person.
  const ue = userEvent.setup();
  // Draw the Probe inside the provider.
  render(
    <AuthProvider>
      <Probe />
    </AuthProvider>
  );
  // Click the seller login button.
  await ue.click(screen.getByText("login seller"));
  // The role is shown.
  expect(screen.getByTestId("probe-who")).toHaveTextContent("seller");
  // The name is shown too, so the whole user object was stored.
  expect(screen.getByTestId("probe-name")).toHaveTextContent("Asha");
});

// Test: logout removes the user.
test("logout clears the user", async () => {
  // A helper that clicks like a person.
  const ue = userEvent.setup();
  // Draw the Probe inside the provider.
  render(
    <AuthProvider>
      <Probe />
    </AuthProvider>
  );
  // Log in first.
  await ue.click(screen.getByText("login seller"));
  // Then log out.
  await ue.click(screen.getByText("logout"));
  // Nobody is logged in again.
  expect(screen.getByTestId("probe-who")).toHaveTextContent("nobody");
  // The name is gone as well.
  expect(screen.getByTestId("probe-name")).toHaveTextContent("");
});

// Test: logging in as someone else replaces the first user.
test("a second login replaces the first user", async () => {
  // A helper that clicks like a person.
  const ue = userEvent.setup();
  // Draw the Probe inside the provider.
  render(
    <AuthProvider>
      <Probe />
    </AuthProvider>
  );
  // Log in as the seller.
  await ue.click(screen.getByText("login seller"));
  // Log in as the dealer without logging out.
  await ue.click(screen.getByText("login dealer"));
  // Only the dealer is logged in now.
  expect(screen.getByTestId("probe-who")).toHaveTextContent("dealer");
  // The name is the dealer's name, not the seller's.
  expect(screen.getByTestId("probe-name")).toHaveTextContent("Ravi");
});

// Test: logging out when nobody is logged in does nothing bad.
test("logout when nobody is logged in is harmless", async () => {
  // A helper that clicks like a person.
  const ue = userEvent.setup();
  // Draw the Probe inside the provider.
  render(
    <AuthProvider>
      <Probe />
    </AuthProvider>
  );
  // Click logout with nobody logged in.
  await ue.click(screen.getByText("logout"));
  // Still nobody.
  expect(screen.getByTestId("probe-who")).toHaveTextContent("nobody");
});

// Test: every screen under the provider sees the same user.
test("two screens under the same provider share the same user", async () => {
  // A helper that clicks like a person.
  const ue = userEvent.setup();
  // Draw two Probes inside one provider.
  render(
    <AuthProvider>
      <Probe label="first" />
      <Probe label="second" />
    </AuthProvider>
  );
  // Log in using the first Probe's button (the first one found).
  await ue.click(screen.getAllByText("login dealer")[0]);
  // The first screen shows the dealer.
  expect(screen.getByTestId("first-who")).toHaveTextContent("dealer");
  // The second screen shows the same dealer.
  expect(screen.getByTestId("second-who")).toHaveTextContent("dealer");
});