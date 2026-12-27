import js from '@eslint/js'
import globals from 'globals'
export default [
  js.configs.recommended,
  { files: ['app/**/*.js', 'tests-next/**/*.js'], languageOptions: { globals: globals.node } },
  { files: ['public/**/*.js'], languageOptions: { globals: globals.browser } },
  {
    rules: {
      'no-eval': 'error',
      'no-implied-eval': 'error',
      'no-new-func': 'error',
      'no-unused-vars': 'error',
      eqeqeq: 'error',
      'no-shadow': 'error',
      'max-lines-per-function': ['error', { max: 80, skipBlankLines: true }],
      'no-restricted-properties': ['error', { property: 'innerHTML' }, { property: 'outerHTML' }],
    },
  },
]
