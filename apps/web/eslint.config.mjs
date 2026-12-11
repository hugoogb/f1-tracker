import { defineConfig, globalIgnores } from 'eslint/config'
import nextVitals from 'eslint-config-next/core-web-vitals'
import nextTs from 'eslint-config-next/typescript'
import noComments from './eslint-rules/no-comments.mjs'
import noSmallInputText from './eslint-rules/no-small-input-text.mjs'

const eslintConfig = defineConfig([
  ...nextVitals,
  ...nextTs,
  {
    files: ['**/*.{js,jsx,ts,tsx,mjs,cjs}'],
    plugins: {
      local: { rules: { 'no-comments': noComments, 'no-small-input-text': noSmallInputText } },
    },
    rules: { 'local/no-comments': 'error', 'local/no-small-input-text': 'error' },
  },
  globalIgnores(['.next/**', 'out/**', 'build/**', 'next-env.d.ts']),
])

export default eslintConfig
