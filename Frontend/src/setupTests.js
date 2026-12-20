// Runs once before every test file.
// This adds checks such as toBeInTheDocument() to Jest.
import "@testing-library/jest-dom";

// Keep a copy of the real console.warn so other warnings still show.
const realWarn = console.warn;
// Before all tests in a file, replace console.warn with a filter.
beforeAll(() => {
  // The new warn function receives the same arguments as console.warn.
  console.warn = (...args) => {
    // Hide only the React Router "future flag" notices; they are not test problems.
    if (String(args[0]).includes("React Router Future Flag Warning")) return;
    // Show every other warning as normal.
    realWarn(...args);
  };
});
// After all tests in a file, put the real console.warn back.
afterAll(() => {
  // Restore the saved function.
  console.warn = realWarn;
});
