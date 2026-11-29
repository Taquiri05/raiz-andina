module.exports = {
  testMatch: ["<rootDir>/tests/**/*.test.js", "<rootDir>/tests/**/*.test.jsx"],
  testEnvironment: "node",
  setupFiles: ["<rootDir>/tests/support/web-encoding.cjs"],
  setupFilesAfterEnv: ["@testing-library/jest-dom"],
  transform: {
    "^.+\\.jsx?$": ["babel-jest", {
      babelrc: false,
      configFile: false,
      presets: [
        ["@babel/preset-env", { targets: { node: "current" } }],
        ["@babel/preset-react", { runtime: "automatic" }],
      ],
      plugins: [require.resolve("./tests/support/babel-vite-env.cjs")],
    }],
  },
  moduleNameMapper: {
    "\\.(css|less|sass|scss)$": "<rootDir>/tests/support/styleMock.cjs",
    "\\.(avif|gif|ico|jpe?g|png|svg|webp|woff2?)$": "<rootDir>/tests/support/fileMock.cjs",
    "^@/(.*)$": "<rootDir>/src/$1",
  },
  collectCoverageFrom: ["src/**/*.{js,jsx}"],
  coverageDirectory: "<rootDir>/coverage",
  coverageReporters: ["text", "lcov", "json-summary"],
};
