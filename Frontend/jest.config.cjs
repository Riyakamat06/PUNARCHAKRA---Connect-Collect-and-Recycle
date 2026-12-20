// Jest settings for the PickWise Frontend.
// This is a .cjs file because package.json has "type": "module".
module.exports = {
  // Run tests in a fake browser (jsdom) so React screens can be drawn.
  testEnvironment: "jsdom",
  // Run this file once before every test file (it adds the jest-dom checks).
  setupFilesAfterEnv: ["<rootDir>/src/setupTests.js"],
  // Only files inside src/tests that end with .test.js or .test.jsx are tests.
  testMatch: ["<rootDir>/src/tests/**/*.test.{js,jsx}"],
  // Jest cannot read css files, so any css import becomes an empty object.
  moduleNameMapper: { "\\.css$": "identity-obj-proxy" },
};
