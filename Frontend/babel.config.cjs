// Babel turns modern JavaScript and JSX into code that Jest can run.
// This is a .cjs file because package.json has "type": "module".
module.exports = {
  presets: [
    // Convert import/export and new syntax for the Node version running the tests.
    ["@babel/preset-env", { targets: { node: "current" } }],
    // Convert JSX; "automatic" means we do not write "import React" in every file.
    ["@babel/preset-react", { runtime: "automatic" }],
  ],
};
