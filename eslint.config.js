import js from "@eslint/js";
import globals from "globals";

export default [
  {
    ignores: [
      "**/.tooling/**",
      "**/.venv/**",
      "**/artifacts/**",
      "**/build/**",
      "**/dist/**",
      "**/logs/**",
      "**/personal-data/**",
      "**/private/**",
      "**/recordings/**",
      "**/secrets/**",
      "**/uploads/**",
    ],
  },
  js.configs.recommended,
  {
    files: ["**/*.{js,mjs}"],
    ignores: ["*.config.js", "tests/{javascript,browser}/**/*.{js,mjs}"],
    languageOptions: { globals: globals.browser },
  },
  {
    files: ["*.config.js", "tests/{javascript,browser}/**/*.{js,mjs}"],
    languageOptions: { globals: globals.nodeBuiltin },
  },
];
