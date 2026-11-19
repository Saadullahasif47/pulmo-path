// ESLint flat config: Expo's rules, Prettier owns formatting, and the Engineering Constitution
// (rule 4) bans `any` and `@ts-ignore`-style comments in TypeScript.
const { defineConfig } = require('eslint/config');
const expoConfig = require('eslint-config-expo/flat');
const prettierConfig = require('eslint-config-prettier');

module.exports = defineConfig([
  expoConfig,
  prettierConfig,
  {
    files: ['**/*.ts', '**/*.tsx'],
    rules: {
      '@typescript-eslint/no-explicit-any': 'error',
      '@typescript-eslint/ban-ts-comment': 'error',
    },
  },
  {
    ignores: ['dist/*', '.expo/*'],
  },
]);
